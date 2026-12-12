"""Render a paired local match, practice or story session continuously, including the live stage under menus."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import subprocess
import tempfile

import numpy as np
from PIL import Image

from native_replay_workspace import Lease, PRIVATE
from read_present_timeline import decode

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from check_native_frame import render_in_wine


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('original', 'native', 'output'):
        parser.add_argument('--' + name, required=True, type=lambda x: Path(x).resolve())
    parser.add_argument('--windows', action='store_true', help='Use the host D3D11 backend for comparison.')
    args = parser.parse_args()
    out = args.output
    assert out.is_relative_to(ROOT / 'artifacts')
    ref = args.original / 'reference'
    flow = json.loads((args.native / 'report.json').read_bytes())
    story = 'story-difficulty' in flow['cases']
    assert flow['same_present_ready'] and flow['rng']['equal']
    local_vs = 'vs-result' in flow['cases']
    if local_vs:
        assert flow['vs_steps'] and not flow['vs_mismatches']
    assert local_vs or story or (flow['menu_steps'] and flow['escape_step'])
    assert flow['fps_steps'] == flow['frames']
    assert json.loads((args.original / 'worker-restored.json').read_bytes())['private_files_restored']
    assert json.loads((ref / 'capture.json').read_bytes())['capture_complete']
    assets = ROOT / 'build/prepared-resources'
    assert sha(assets / 'manifest.json') == flow['manifest_sha256']
    exe = ROOT / 'bin/th155-native.exe'
    tape = args.native / 'physical.bin'
    entry = args.native / 'entry.nut'
    assert not flow['host_overrides']
    assert sha(tape) == flow['physical_sha256'] and sha(entry) == flow['entry_sha256']
    source = entry.read_bytes()
    # Preserve every cold update, returning the live render packet to the window.
    marker = b' if(uiFrame in uiCases)'
    end = b'return "UI_STEP "+uiFrame;'
    assert source.count(marker) == source.count(end) == 1
    left, body = source.split(marker)
    script = left + b' return packet;' + body.split(end)[1]
    cases = {}
    names = (('story-difficulty', 'story-route', 'story-stage', 'story-spell', 'story-dialogue', 'story-next') if story
             else ('practice-pause', 'practice-page', 'practice-resume'))
    if 'story-live' in flow['cases']:
        names += ('story-intro', 'story-contact', 'story-live')
    if 'story-second' in flow['cases']:
        if 'story-after' in flow['cases']:
            names += ('story-after',)
        names += ('story-intermission', 'story-second')
    if 'story-credits' in flow['cases']:
        assert flow['ending_steps'] and not flow['ending_mismatches']
        names = ('story-ending', 'story-credits')
    if local_vs:
        names = ('vs-result', 'vs-save', 'vs-select')
    for name in names:
        draw = ref / name / 'draw'
        frame = decode(draw / 'present-timeline.bin')['rows'][-1]['present'] + 1
        assert frame == flow['cases'][name]['frame']
        cases[name] = frame
    out.mkdir()
    report = dict(scope=__doc__, backend='windows' if args.windows else 'wine', manifest_sha256=flow['manifest_sha256'], frames=flow['frames'],
                  exe_sha256=sha(exe), physical_sha256=sha(tape), script_sha256=hashlib.sha256(script).hexdigest(),
                  verifier_sha256=sha(Path(__file__)), samples=[])
    with tempfile.TemporaryDirectory(dir=out) as temp:
        work = Path(temp)
        lease = Lease(ROOT / 'sandbox/replay-worker', assets)
        bank = lease.bank
        saved = {n: (bank / n).read_bytes() if (bank / n).exists() else None for n in PRIVATE}
        try:
            for n in ('system.dat', 'score.dat'):
                src = ROOT / 'profiles/default' / n
                if n == 'score.dat' and (args.original / 'checkpoint.sha256').exists():
                    src = ROOT / 'validation/ending/score.dat'
                    assert sha(src) == flow['score_sha256'] == (args.original / 'checkpoint.sha256').read_text()
                (bank / n).write_bytes(src.read_bytes())
            (bank / 'battle_host.nut').write_bytes(script)
            cmd = [str(exe), str(bank), '--offscreen', '--physical-inputs', str(tape),
                   '--frames', str(flow['frames']), '--render-every', '1']
            for name, step in cases.items():
                cmd.extend(['--capture-step', str(step), str(work / (name + '.rgba'))])
            run = (subprocess.run(cmd, capture_output=True, timeout=900) if args.windows
                   else render_in_wine(cmd, work, bank))
            (out / 'stderr.txt').write_bytes(run.stderr)
            run.check_returncode()
        finally:
            for n, raw in saved.items():
                if raw is None:
                    (bank / n).unlink(missing_ok=True)
                else:
                    (bank / n).write_bytes(raw)
            restored = all(((bank / n).read_bytes() if (bank / n).exists() else None) == raw
                           for n, raw in saved.items())
            lease.close()
            assert restored
            report['private_files_restored'] = restored
        stats = json.loads(run.stdout.splitlines()[-1])
        assert stats['rendered_frames'] == flow['frames']
        categories = (b'UI_MENU ', b'UI_VS ', b'UI_DELAY ', b'UI_GAUGE ', b'UI_STORY ', b'UI_ED ', b'UI_SLIDE ', b'UI_STATE ', b'UI_SELECT ', b'UI_CLOCK ', b'CRT_SEED ', b'CRT_RAND ')
        trace = [s for s in run.stderr.splitlines() if s.startswith(categories)]
        assert trace == [s for s in (args.native / 'stderr.txt').read_bytes().splitlines()
                         if s.startswith(categories)]
        report.update(rendered_frames=stats['rendered_frames'], same_state_trace=True,
                      missing=stats['frames_with_missing_visuals'])
        for name, step in cases.items():
            original = ref / name / 'draw/framebuffer.bin'
            native = work / (name + '.rgba')
            x = np.fromfile(original, np.uint8, offset=44).reshape(720, 1280, 4)[:, :, [2, 1, 0, 3]]
            y = np.fromfile(native, np.uint8).reshape(x.shape)
            delta = np.abs(x.astype('i2') - y)
            pixels = int(delta.any(2).sum())
            if pixels:
                Image.fromarray(y[:,:,:3]).resize((640,360)).save(out / (name + '-preview.png'))
            row = dict(name=name, step=step, changed=pixels, max_rgba=delta.max((0, 1)).tolist(),
                       original_sha256=sha(original), native_sha256=sha(native))
            report['samples'].append(row)
            print(row)
            if pixels:
                Image.fromarray(np.minimum(delta[:, :, :3] * 5, 255).astype('u1')).save(out / (name + '.png'))
    report['passed'] = not report['missing'] and all(not r['changed'] for r in report['samples'])
    (out / 'report.json').write_bytes((json.dumps(report, indent=2) + '\n').encode())
    return int(not report['passed'])


if __name__ == '__main__':
    raise SystemExit(main())
