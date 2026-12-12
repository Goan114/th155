"""Make small VS input fixtures from the project's neutral shrine replay."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from prepare_idle_battle_replay import block
from replay_info import read_tracks

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--neutral', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    assert out.is_relative_to(ROOT / 'artifacts')
    raw = args.neutral.read_bytes()
    meta, tracks = read_tracks(raw)
    assert meta['mode'] == [0, 0] and meta['background_id'] == 1
    assert meta['master_name'] == ['reimu', 'marisa'] and tracks == [[0] * 1800] * 2
    header = raw[:17 + struct.unpack_from('<I', raw, 9)[0]]
    out.mkdir()
    plan = dict(source=hashlib.sha256(raw).hexdigest(), replays={})

    def save(name, rows):
        data = header + b''.join(block(struct.pack('<%dH' % len(t), *t)) for t in rows)
        assert read_tracks(data) == (meta, rows)
        (out / (name + '.rep')).write_bytes(data)
        plan['replays'][name] = dict(words=len(rows[0]), sha256=hashlib.sha256(data).hexdigest())

    save('timeout', [[0] * 11200 for _ in range(2)])
    # Approach with one player per round, then press A. The scores are
    # observed by the harness, never set by this input generator.
    rows = [[0] * 5400 for _ in range(2)]
    for side, start, stop in [(0, 480, 2000), (1, 2420, 5300)]:
        for tick in range(start, stop, 220):
            rows[side][tick:tick + 70] = [2 if side == 0 else 1] * 70
            for offset in (70, 82, 94, 114, 142):
                first = tick + offset
                rows[side][first:first + 4] = [16] * 4
    save('third', rows)
    (out / 'plan.json').write_text(json.dumps(plan, indent=2) + '\n', encoding='utf8')


if __name__ == '__main__':
    main()
