"""Compare sampled, state-paired battle Presents from one cold production replay."""
import argparse
import os
import subprocess
import hashlib
import json
import re
import struct
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

from native_replay_workspace import Lease, PRIVATE
from talk_resources import expression

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from check_native_frame import render_in_wine
from check_native_table import data_only, decode


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def controls(steps):
    keys = next(k for k in data_only(decode(ROOT / 'profiles/default/system.dat'))[b'input'][b'key']
                if all(0 <= k[n] < 256 for n in [b'b0', b'down']))
    trace = bytearray(256 * steps)
    for i, key in [(150, b'b0'), *((450 + i * 21, b'down') for i in range(5)),
                   (555, b'b0'), (706, b'b0')]:
        trace[i * 256 + keys[key]] = 128
    return b'TH155INP' + struct.pack('<II', steps, 0) + trace


def entry(assets, fields, inputs, setup=b''):
    # The original FPS getter is an external input. Do not restore any VM state.
    return (b'::Now<-1000;NativeWindowHost.TimeMS<-function(){return Now;};NativeWindowHost.SleepMS<-function(ms){Now+=ms;};\n'
            + setup + (assets / 'battle_host.nut').read_bytes()
            + ('\nlocal fpsInputs=' + expression(inputs) + ',fields=' + expression(fields) + ';\n').encode()
            + br'''
local advance=AdvanceLocalBattle,step=0;
::AdvanceLocalBattle=function(l,r,f){
 Now+=16;++step;
 if(step in fpsInputs)f=fpsInputs[step];
 local packet=advance(l,r,f);
 if(step in fpsInputs){
  print(format("FLOW_STEP %d %d\n",step,battle.count));
  foreach(row in fields){
   local v=getroottable();
   if(row.path[0]=="@fps")v=GetFPS();
   else if(row.path[0]=="@role"){
    local t=battle.team[row.path[1]];
    v=t.current==t.master;
   }else foreach(k in row.path)v=v[k];
   print(format("FLOW_VALUE %d %s %.17g\n",step,row.label,typeof v=="bool"?(v?1:0):v));
  }
 }
 return packet;
};
''')


def read_reference(ref, replay_hash):
    meta = json.loads((ref / 'metadata.json').read_bytes())
    assert meta['case'] == 'flow' and meta['capture_complete'] and not meta['VM_writes']
    assert meta['replay_sha256'] == replay_hash
    assert sha(ref / 'draw/framebuffer.bin') == meta['framebuffer_sha256']
    before, after = meta['battle_counts']
    assert after == before + 1 and before == int(ref.name)
    words = {k: int(v, 16) for k, v in (line.split() for line in (ref / 'draw/state-after.txt').read_text().splitlines())}
    assert words['battle/count'] == after
    assert words['engine/FPS'] == meta['fps_source']['before'] == meta['fps_source']['after']
    fields = []
    for item in meta['fields']:
        label = item['label']
        if label.endswith('/@master'):
            continue
        if label.endswith('/@current'):
            words[label] = int(words[label] == words[label.replace('@current', '@master')])
        fields.append(dict(label=label, path=item['path'], tag=item['tag']))
    return fields, words


def compare(ref, frame, values, fields, expected, out, probe):
    assert set(values) == {f['label'] for f in fields}
    differences = {}
    for field in fields:
        k = field['label']
        tag = expected.get(k + '/@type', field['tag'])
        v = values[k]
        actual = struct.unpack('<I', struct.pack('<f', v))[0] if tag == 0x05000004 else int(v) & 0xffffffff
        if actual != expected[k]:
            differences[k] = [expected[k], actual]
    raw = (ref / 'draw/framebuffer.bin').read_bytes()
    assert struct.unpack_from('<5I', raw) == (1280, 720, 1, 1, 87)
    original = np.frombuffer(raw, np.uint8, offset=44).reshape(720, 1280, 4)[:, :, [2, 1, 0, 3]]
    native = np.fromfile(frame, np.uint8).reshape(original.shape)
    delta = np.abs(original.astype('i2') - native.astype('i2'))

    def metrics(d):
        return dict(rgb=int(d[:, :, :3].any(2).sum()), max_rgb=int(d[:, :, :3].max()),
                    alpha=int(d[:, :, 3].astype(bool).sum()), rgba=int(d.any(2).sum()))

    status = None
    if probe:
        black, white = [np.fromfile(str(frame) + suffix, np.uint8).reshape(original.shape)
                        for suffix in ['.black', '.white']]
        # This mask does not depend on the retail image or on the difference.
        # Exclude transparent edges from the opaque metric, but always keep
        # every pixel in the regional and whole-frame comparisons.
        opaque = (black == white).all(2)
        touched = (black[:, :, :3] != 0).any(2) | (white[:, :, :3] != 255).any(2)
        translucent = touched & ~opaque
        def masked(mask):
            return dict(pixels=int(mask.sum()), rgb=int((mask & delta[:, :, :3].any(2)).sum()),
                        rgba=int((mask & delta.any(2)).sum()))
        status = dict(opaque=masked(opaque), translucent=masked(translucent),
                      opaque_not_reproduced=int((opaque & (native != black).any(2)).sum()),
                      mask_sha256=hashlib.sha256(opaque.tobytes()).hexdigest())
        # Only the small coverage mask survives the temporary GPU readbacks.
        Image.fromarray(opaque).save(out / (ref.name + '-opaque.png'))
    if delta.any():
        Image.fromarray(native).save(out / (ref.name + '.png'))
    return dict(before=int(ref.name), after=expected['battle/count'], fps=expected['engine/FPS'],
                state=expected['battle/state'], round=expected['battle/round'],
                fields=len(values), differences=differences, status=status,
                original_rgba=hashlib.sha256(original.tobytes()).hexdigest(), native_rgba=sha(frame),
                full=metrics(delta), top=metrics(delta[:180]), bottom=metrics(delta[610:]),
                middle=metrics(delta[180:610]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('reference', 'replay', 'output'):
        parser.add_argument('--' + name, type=lambda v: Path(v).resolve(), required=True)
    parser.add_argument('--counts', nargs='+', type=int, required=True)
    parser.add_argument('--step-offset', type=int, default=740, help='From cold input trace. Verified on every readback.')
    parser.add_argument('--probe-status', action='store_true', help='Separate diagnostic overlay mask after each normal capture')
    parser.add_argument('--extra-reference', type=Path, help='Second original run of the identical replay for additional counts')
    parser.add_argument('--windows', action='store_true', help='Render on local Windows D3D11 hardware. Record the reference backend separately.')
    parser.add_argument('--sparse', dest='dense', action='store_false',
                        help='Diagnostic only. Skipped draws invalidate temporal bloom.')
    parser.add_argument('--pair-effects', action='store_true', help='Use recorded startup inputs and paired serial dispatch')
    parser.add_argument('--rng-only', action='store_true', help='Run the diagnostic input binary, without rendering')
    args = parser.parse_args()
    assert not args.rng_only or args.pair_effects
    setup = schedule = b''
    if args.pair_effects:
        from battle_effect_inputs import dispatch_inputs, compare_rng
        assert not args.extra_reference
        args.step_offset, keys, setup, schedule, info = dispatch_inputs(
            args.reference, args.counts, ROOT / 'profiles/default/system.dat')
    assert 0 < len(args.counts) <= 20 and args.counts == sorted(set(args.counts))
    out = args.output
    assert out.is_relative_to(ROOT / 'artifacts')
    replay_hash = sha(args.replay)
    refs, inputs, expected = {}, {}, {}
    fields = None
    for n in args.counts:
        ref = args.reference / str(n)
        if not ref.exists() and args.extra_reference:
            ref = args.extra_reference / str(n)
        schema, words = read_reference(ref, replay_hash)
        assert fields is None or fields == schema
        fields = schema
        step = n + 1 + args.step_offset
        refs[step], inputs[step], expected[step] = ref, words['engine/FPS'], words
    out.mkdir()
    work = ROOT / 'sandbox/replay-worker'
    assets = ROOT / 'build/prepared-resources'
    bank = work / 'assets'
    exe = ROOT / 'bin/th155-native.exe'
    tape = out / 'physical.bin'
    tape.write_bytes(keys if args.pair_effects else controls(max(inputs)))
    script = entry(assets, fields, inputs, setup) + schedule
    (out / 'entry.nut').write_bytes(script)
    report = dict(replay_sha256=replay_hash, manifest_sha256=sha(assets / 'manifest.json'),
                  native_sha256=sha(exe), physical_sha256=sha(tape), entry_sha256=sha(out / 'entry.nut'),
                  dense=args.dense, samples=[])
    report['backend'] = 'no rendering' if args.rng_only else ('Windows D3D11' if args.windows else 'Wine/Mesa')
    origin = args.reference.parent / 'plan.json'
    reference = json.loads(origin.read_bytes()) if origin.is_file() else {}
    report['reference_backend'] = reference.get('backend', 'Wine/Mesa' if any('podman' in str(v).lower() for v in reference.get('command', [])) else 'unknown')
    if args.pair_effects:
        report['effect_inputs'] = info
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        tmp = Path(tmp)
        command = [str(exe), str(bank), '--offscreen', '--physical-inputs', str(tape),
                   '--frames', str(max(inputs)), '--render-every', '1' if args.dense else '1000000']
        if args.probe_status:
            command.append('--probe-status')
        for step in refs:
            command.extend(['--capture-step', str(step), str(tmp / f'{step}.rgba')])
        lease = Lease(work, assets)
        saved = {}
        try:
            for name in PRIVATE | {'replay/phase1.rep'}:
                saved[name] = (bank / name).read_bytes() if (bank / name).exists() else None
            for name in ['system.dat', 'score.dat']:
                (bank / name).write_bytes((ROOT / 'profiles/default' / name).read_bytes())
            (bank / 'replay/phase1.rep').write_bytes(args.replay.read_bytes())
            (bank / 'battle_host.nut').write_bytes(script)
            if args.rng_only:
                driver = ROOT / 'build/native/ui-rng-trace/input-trace.exe'
                path = tmp / 'trace.bin'
                result = subprocess.run([driver, bank, tape], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                        env=dict(os.environ, TH155_EFFECT_TRACE_OUTPUT=str(path)), timeout=180)
                (out / 'stderr.txt').write_bytes(result.stderr)
                result.check_returncode()
                rng = compare_rng(args.reference, args.counts, path)
                info.update(driver_sha256=sha(driver), rng=rng, pixels_tested=False)
                (out / 'rng.json').write_text(json.dumps(info, indent=2) + '\n')
                print(rng)
                return int(not rng['equal'])
            result = (subprocess.run(command, capture_output=True, timeout=900) if args.windows
                      else render_in_wine(command, tmp, bank))
            (out / 'stderr.txt').write_bytes(result.stderr)
            result.check_returncode()
            stats = json.loads(result.stdout.splitlines()[-1])
            assert stats['updates'] == max(inputs)
            assert stats['rendered_frames'] == (max(inputs) if args.dense else len(inputs))
            report['renderer'] = {k: stats[k] for k in ('updates', 'rendered_frames', 'frames_with_missing_visuals')}
        finally:
            for name, data in saved.items():
                if data is None:
                    (bank / name).unlink(missing_ok=True)
                else:
                    (bank / name).write_bytes(data)
            assert all(((bank / n).read_bytes() if (bank / n).exists() else None) == b for n, b in saved.items())
            report['private_files_restored'] = True
            lease.close()
        trace = result.stderr.decode('cp932', errors='replace')
        observed = re.findall(r'FLOW_STEP (\d+) (\d+)', trace)
        assert observed == [(str(s), str(expected[s]['battle/count'])) for s in refs], trace[-300:]
        for s, ref in refs.items():
            values = {k: float(v) for k, v in re.findall(rf'FLOW_VALUE {s} (\S+) (\S+)', trace)}
            row = compare(ref, tmp / f'{s}.rgba', values, fields, expected[s], out, args.probe_status)
            report['samples'].append(row)
            if args.probe_status:
                print('opaque', row['status']['opaque'], 'probe mismatch', row['status']['opaque_not_reproduced'])
            print(ref.name, row['differences'], *(row[k]['rgb'] for k in ['full', 'top', 'bottom', 'middle']))
    (out / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    return int(not args.dense or report['renderer']['frames_with_missing_visuals'] or any(
        r['differences'] or r['full']['rgba'] or (r['status'] and r['status']['opaque_not_reproduced'])
        for r in report['samples']))


if __name__ == '__main__':
    raise SystemExit(main())
