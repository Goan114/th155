"""Diagnostic only. Pair OP task key strings, never callback counts or clock frames.

Run from the pinned x86 v140 environment after build_delivery.cmd. The normal
Squirrel VM, game build and resource bank are never edited. This models the two
observed title layouts with nine intro tasks and is not natural startup proof.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from read_task_layouts import decode


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def identities(draw):
    rows = decode(draw / 'task-layouts.bin')['rows']
    tasks = [r for r in rows if r['async_']]
    keys = lambda r: {v['key'] for v in r['nodes'] if v['key']}
    initial = sorted(keys(tasks[0]))
    fade, = keys(rows[0])
    loader, = keys(tasks[1]) - set(initial) - {fade}
    cursor, = [v['key'] for v in tasks[2]['nodes'] if v['is_cursor']]
    op = dict(line.split('=', 1) for line in (draw / 'script-roles.txt').read_text().splitlines())['op_task_key']
    # The intro tasks register in item order and expire in the same order.
    # The timestamps of their removal are never passed to the diagnostic VM.
    labels = []
    for a, b in zip(tasks[2:], tasks[3:]):
        removed, = keys(a) - keys(b)
        assert not keys(b) - keys(a)
        labels.append(removed)
    assert len(initial) == 2 and len(labels) == 9
    # These two captures allocated the input task below the effect table.
    order = [initial[1], initial[0], fade, loader, cursor, *labels, op]
    assert len(set(order)) == 15 and keys(tasks[2]) == set(order) - {fade, loader}
    assert all(re.fullmatch(r'\((table|instance) : 0x[0-9A-F]{8}\)', k) for k in order)
    return [k[-9:-1] for k in order]


# Only the text representation of task identities changes. These integers are
# never dereferenced. The stock scripts perform all insertions and deletions.
FORMAT = 'scsprintf(_sp(rsl(sizeof(void*)+20)),_SC("(%s : 0x%p)"),GetTypeName(o),(void*)_rawval(o));'
PROBE = r'''
        void *identity=(void*)_rawval(o);
        SQStackInfos info;
        if ((type(o)==OT_TABLE || type(o)==OT_INSTANCE) && SQ_SUCCEEDED(sq_stackinfos(this,1,&info))
            && info.funcname && (!strcmp(info.funcname,"AddTask") || !strcmp(info.funcname,"DeleteTask"))) {
            static void* ids[15];static unsigned mapped[15], n=0;
            static FILE* input=fopen(getenv("UI_DIAG_KEYS"),"r");
            unsigned k=0;
            while(k<n && ids[k]!=identity)++k;
            if(k==n){
                if(!input || n>=15 || fscanf(input,"%x",&mapped[n])!=1)exit(71);
                ids[n++]=identity;
                fprintf(stderr,"TASK_KEY %08X\n",mapped[k]);
            }
            identity=(void*)mapped[k];
        }
        scsprintf(_sp(rsl(sizeof(void*)+20)),_SC("(%s : 0x%p)"),GetTypeName(o),identity);
'''


def build(tmp):
    vm = ROOT / 'reference/SQUIRREL3/squirrel/sqvm.cpp'
    src = vm.read_text()
    assert src.count(FORMAT) == 1
    unit = tmp / 'sqvm.cpp'
    unit.write_text('#include <cstdio>\n#include <cstdlib>\n' + src.replace(FORMAT, PROBE))
    base = ROOT / 'build/delivery'
    objects = (base / 'headless.rsp').read_text().splitlines()
    original, = [s for s in objects if s.endswith('-sqvm.obj"')]
    objects.remove(original)
    session, = base.glob('*-native_input_session.obj')
    response = tmp / 'objects.rsp'
    response.write_text('\n'.join(objects) + '\n')
    exe = tmp / 'op-keys.exe'
    subprocess.run(['cl', '/nologo', '/O2', '/EHsc', '/MT', '/DNDEBUG', '/fp:strict',
                    '/FImath.h', '/Ireference/SQUIRREL3/include', '/Ireference/SQUIRREL3/squirrel',
                    str(unit), '/Fo' + str(tmp / 'sqvm.obj'), '/Fe' + str(exe),
                    '@' + str(response), str(session), 'winmm.lib', '/link', '/NODEFAULTLIB:OLDNAMES'],
                   cwd=ROOT, check=True)
    return exe


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original', required=True, type=Path, nargs='+')
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    assert out.is_relative_to(ROOT / 'artifacts')
    out.mkdir()
    with tempfile.TemporaryDirectory(dir=out) as temp:
        exe = build(Path(temp))
        for reference in args.original:
            source = reference.resolve()
            draw = source / 'reference/rng-title/draw'
            order = identities(draw)
            fixture = out / (source.name + '.keys')
            fixture.write_text('\n'.join(order) + '\n')
            case = out / source.name
            run = subprocess.run([sys.executable, '-X', 'utf8', 'tools/check_native_ui_pixel_sequence.py',
                                  '--original', str(source), '--output', str(case), '--driver', str(exe)],
                                 cwd=ROOT, env={**os.environ, 'UI_DIAG_KEYS': str(fixture)},
                                 stdout=subprocess.DEVNULL, timeout=110)
            report = json.loads((case / 'report.json').read_bytes())
            used = [s.split()[1] for s in (case / 'stderr.txt').read_text(errors='replace').splitlines()
                    if s.startswith('TASK_KEY ')]
            report.update(task_keys_paired=True, natural_startup=False, keys_verified=used == order,
                          task_layout_sha256=sha(draw / 'task-layouts.bin'), probe_sha256=sha(Path(__file__)))
            (case / 'report.json').write_text(json.dumps(report, indent=2) + '\n', 'utf8')
            assert used == order and report['same_present_ready'] and report['natural_task_order']
            run.check_returncode()
            print(source.name, report['clocks_consumed'], 'clock reads, all on matching updates')


if __name__ == '__main__':
    main()
