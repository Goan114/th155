"""Qualify two separately recorded, retail-paired Jyoon occult exit causes."""
import argparse, hashlib, json
from pathlib import Path
from actor_sprites import GameResources
from closure import Closure
from compare_script_state_child import children, poses
from compare_script_state_watch import watched, number


def read(p): return json.loads(p.read_text('utf8'))
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()


def qualify(root, case, fixture, original_suffix):
    base = root / ('jyoon-' + case)
    paths = {k: Path(str(base) + '-' + k) for k in ['control', 'recording', 'native', 'gpu', 'original']}
    paths['original'] = Path(str(base) + '-' + original_suffix)
    p, r, n, g, o = [paths[k] for k in ['control', 'recording', 'native', 'gpu', 'original']]
    q, audit, watch, child = [read(o / f) for f in ['qualification.json', 'full-audit.json', 'full-watch.json', 'full-child.json']]
    for report in [q, audit, watch, child]:
        for f, h in report.get('references', report.get('input_sha256', {})).items():
            assert sha(Path(f)) == h, f
    w, wu, _ = watched(n / 'audit.txt', False)
    c, cu, _ = children(n / 'audit.txt', ['life', 'count'], False)
    pose, pu, _ = poses(n / 'audit.txt', False)
    counts = sorted(k[0] for k in pose if k[1:] == (1, 0))
    active = lambda k: number(w[(k, 1, 0, 'shion_act')])
    life = lambda k: number(c[(k, 1, 0)][2])
    timer = lambda k: number(c[(k, 1, 0)][3])
    cp = lambda k: pose[(k, 1, 0)]
    owner = {int(v[1]): v for line in (n / 'behavior.txt').read_text('ascii').splitlines()
             if (v := line.split())[4:6] == ['1', '0']}
    entry = next(k for k in counts if cp(k)[1] == 5300)
    fire = next(k for k in counts if cp(k)[1:3] == (5300, 1))
    exit_at = next(k for k in counts if cp(k)[1:3] == (5300, 2))
    returned = next(k for k in counts if k > exit_at and cp(k)[1] == 5000 and not active(k))
    final_wait = max(k for k in counts if k > returned and cp(k)[1] == 5000 and cp(k - 1)[1] != 5000)
    last = counts[-1]
    events, states = read(p / 'events.json'), read(p / 'states.json')
    first = next(s for s in states if s['scene'] == 'battle')
    offset = first['frame'] - first['count']
    bridge, mismatches, pairs, hurt = set(), [], 0, []
    for e in events:
        if 'jyoon' not in e: continue
        k = e['frame'] - offset
        if k not in owner: continue
        j, v = e['jyoon'], e['jyoon']['child']
        bridge.add(k)
        if j['owner_damage']: hurt.append(k)
        expected = dict(active=active(k), banned=number(w[(k, 1, 0, 'shion_ban')]),
                        owner_motion=int(owner[k][12]), owner_life=int(owner[k][6]))
        for name, value in expected.items():
            pairs += 1
            if j[name] != value: mismatches.append(dict(count=k, field=name))
        if v:
            for name, value in zip(['motion', 'take', 'key', 'life', 'count'], list(cp(k)[1:4]) + [life(k), timer(k)]):
                pairs += 1
                if v[name] != value: mismatches.append(dict(count=k, field='child.' + name))
    plan, record, live = read(r / 'plan.json'), read(r / 'report.json'), read(p / 'report.json')
    retail_plan, retail = read(o / 'plan.json'), read(o / 'reference/report.json')
    bindings = {str(f): sha(f) for f in [n / 'audit.txt', o / 'retail-replay-state.tsv']}
    checks = dict(complete_original_comparisons=all(x['passed'] for x in [q, audit, watch, child]),
        exact_watch_inputs=watch['input_sha256'] == bindings, all_motion_child=child['descriptor'] == dict(owner_motion=-1, member='shion', fields=['life', 'count']),
        child_pose_complete=child['present_rows'] == child['present_pose_rows'] == q['track_frames'][0],
        full_live_flow=live['passed'] and record['passed'] and not plan['actor_device_or_outcome_writes'],
        frozen_physical_and_observations=all((p / f).read_bytes() == (r / f).read_bytes() for f in ['physical.bin', 'states.json', 'events.json']),
        actual_replay=record['recording']['sha256'] == sha(r / 'recorded.rep') == q['replay_sha256'],
        same_private_fixture=retail_plan['fixture_sha256'] == plan['fixture_sha256'] == fixture['fixture_sha256'] and all(retail['initial_files'][n] == h for n, h in plan['fixture_sha256'].items()),
        all_critical_live_events_paired=not mismatches and not wu and not cu and not pu and all(k in bridge for k in [entry, fire, exit_at, returned, final_wait]),
        no_child_damage=all(life(k) == 100 and cp(k)[1] != 5100 for k in range(entry, last + 1)),
        active_then_return=all(active(k) for k in range(entry, returned)) and all(not active(k) for k in range(returned, last + 1)),
        bounded_recovery=last - final_wait >= 180 and all(cp(k)[1] == 5000 for k in range(final_wait, last + 1)))
    if case == 'timeout':
        checks['isolated_timeout_cause'] = timer(exit_at) == 75 and exit_at - fire == 75 and not hurt and all(int(owner[k][6]) == 9999 for k in counts)
    else:
        checks['isolated_owner_damage_cause'] = bool(hurt) and hurt[0] == exit_at - 1 and timer(exit_at) < 75 and int(owner[hurt[0]][6]) < int(owner[hurt[0] - 1][6]) and cp(hurt[0])[1:3] == (5300, 1)
    refs = [o / f for f in ['qualification.json', 'full-audit.json', 'full-watch.json', 'full-child.json']] + [d / f for d in [p, r] for f in ['report.json', 'plan.json', 'events.json', 'states.json']] + [r / 'recorded.rep']
    result = dict(case=case, passed=all(checks.values()), checks=checks, entry_count=entry, attack_count=fire,
        exit_count=exit_at, exit_timer=timer(exit_at), first_return_count=returned, stable_wait_count=final_wait,
        observed_after_stable_wait=last - final_wait, first_owner_hurt=hurt[0] if hurt else None,
        owner_life=int(owner[last][6]), child_life=life(last), actor_rows=q['actor_rows'], typed_team_values=q['typed_team_values'],
        child_records=child['present_rows'], live_pairs=pairs, mismatches=mismatches[:8], references={str(f): sha(f) for f in refs})
    return result, {f for d in paths.values() for f in d.rglob('*') if f.is_file()}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--artifacts', type=Path, default=Path('artifacts'))
    p.add_argument('--fixture', type=Path, required=True)
    p.add_argument('--original-suffix', default='original-ui')
    p.add_argument('--game', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    fixture = read(a.fixture / 'report.json')
    assert fixture['passed'] and fixture['changed_leaves'] == [dict(path='character.jyoon', before='absent', after=1)]
    assert fixture['fixture_sha256'] == {n: sha(a.fixture / 'profile' / n) for n in ['system.dat', 'score.dat']}
    raw = GameResources(a.game).read('data/actor/shion_option.nut')
    script = Closure(raw)
    assert script.functions[72][1][11:15] == [b'current', b'IsDamage', b'IsScreen', b'SetMotion']
    assert script.functions[72][2][45] == (75, 2, 2, 0, 0)
    items, files = [], set()
    for case in ['timeout', 'owner-hit']:
        result, inventory = qualify(a.artifacts, case, fixture, a.original_suffix)
        items.append(result); files.update(inventory)
    # Include the two rejected polling captures and the reused diagnostic bundle
    # in the stage footprint, without counting any immutable resource bank.
    for directory in [a.artifacts / 'jyoon-occult-instrumentation'] + [a.artifacts / ('jyoon-' + case + '-original') for case in ['timeout', 'owner-hit']]:
        files.update(f for f in directory.rglob('*') if f.is_file())
    result = dict(scope=__doc__, passed=all(i['passed'] for i in items), completed=sum(i['passed'] for i in items), total=2,
        percentage=50 * sum(i['passed'] for i in items), items=items, source_sha256=hashlib.sha256(raw).hexdigest(),
        verifier_sha256=sha(Path(__file__)), game_fix_candidates=0,
        inventory=dict(files=len(files), bytes=sum(f.stat().st_size for f in files), full_resource_copies=0),
        pixels=False, whole_character_complete=False,
        limits=['Only selected ground natural timeout and isolated owner hurt; offscreen, air, all emitted projectiles and role variations remain separate.',
                'Referenced child poses and primitive slots do not prove persistent object identity, destruction or reference counts.'])
    a.output.write_text(json.dumps(result, indent=2) + '\n', 'utf8')
    print(json.dumps({k: result[k] for k in ['passed', 'completed', 'total', 'inventory']}))
    return 0 if result['passed'] else 1


if __name__ == '__main__': raise SystemExit(main())
