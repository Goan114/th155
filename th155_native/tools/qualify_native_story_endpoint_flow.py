"""Accept the user's damage-scaled whole-route ending criterion after GPU replay."""
import argparse
import json
import math
from pathlib import Path
import re
from check_native_story_flow import sha,write


def read(p):return json.loads(p.read_text('utf8'))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['producer','gpu','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();g=read(a.producer/'report.json');r=read(a.gpu/'report.json')
    gp=read(a.producer/'plan.json');rp=read(a.gpu/'plan.json');route=g['route']
    source=(a.producer/'stderr.txt').read_text('cp932',errors='replace')
    replay=(a.gpu/'stderr.txt').read_text('cp932',errors='replace')
    bot=[tuple(map(int,m.groups()))for m in re.finditer(r'BOT_STAGE (\d+) '+re.escape(route)+r' (\d+) (\d+) (\d+)',source)]
    phases=[];last=None
    for s in r['states']:
        if 'state'not in s:continue
        key=(s['stage'],s['continues'],s['state'])
        if key!=last:phases.append((s['frame'],*key));last=key
    damage=lambda text:[l.split()[1:]for l in text.splitlines()if l.startswith('ENDPOINT_TEST_DAMAGE ')]
    samples=damage(source);factor=g['damage_test_multiplier']
    player=lambda text:[l.split()[1:]for l in text.splitlines()if l.startswith('ENDPOINT_PLAYER_DAMAGE ')]
    player_percent=gp['damage_test'].get('player_damage_percent',100)
    player_samples=player(source)
    initial=g['initial_story_selection'][0]
    checks=dict(producer_ending=g['endpoint_flow_complete']and g['done']==1,
        complete_GPU_route=r['passed']and r['endpoint_flow_complete']and all(r['complete_route_checks'].values()),
        full_route_start_zero=initial['stage']==rp['initial_stage']==0,
        same_route=route==r['route']==gp['route']==rp['route'],
        matching_phase_transitions=bool(bot)and bot==phases,
        matching_damage_calls=bool(samples)and samples==damage(replay),
        declared_multiplier=gp['damage_test']==rp['damage_test']and factor==gp['damage_test']['multiplier'],
        actual_scaled_arguments=all(math.isclose(float(s[1]),float(s[0])*factor,rel_tol=1e-7,abs_tol=1e-4)for s in samples),
        same_inputs=sha(a.producer/'physical.bin')==g['physical_sha256']==sha(a.gpu/'physical.bin')==rp['physical_sha256'],
        same_profile=gp['fixture_sha256']==rp['fixture_sha256']and gp['initial_profile_provenance']==rp['initial_profile_provenance'],
        same_resources=gp['assets_manifest_sha256']==rp['source_manifest_sha256'],
        plan_bindings=sha(a.producer/'plan.json')==g['plan_sha256']and sha(a.gpu/'plan.json')==r['plan_sha256'],
        fixture_unchanged=g['fixture_unchanged']and r['source_fixture_unchanged'],
        no_missing_GPU_channels=r['window']['frames_with_missing_visuals']==0)
    if player_percent==0:
        checks['incoming_damage_fixture_matches']=bool(player_samples)and player_samples==player(replay)and all(float(s[1])==0 for s in player_samples)
    result=dict(passed=all(checks.values()),scope=__doc__,accepted_criterion='Whole-route clears, original ending and return to title with declared test damage multiplier; user accepted 2026-12-10',
        route=route,difficulty=initial['difficulty'],checks=checks,stage_count=rp['route_stage_count'],frames=g['frames'],
        multiplier=factor,player_damage_percent=player_percent,damage_calls=len(samples),player_damage_calls=len(player_samples),phase_transitions=len(phases),
        producer_report_sha256=sha(a.producer/'report.json'),GPU_report_sha256=sha(a.gpu/'report.json'),physical_sha256=g['physical_sha256'],
        producer=str(a.producer),gpu=str(a.gpu),profile_provenance=gp['initial_profile_provenance'],
        unmodified_combat_accepted=False,natural_unlock_accepted=False,original_pixels_compared=False,
        verifier_sha256=sha(Path(__file__)))
    write(a.output,result);print(json.dumps({k:result[k]for k in ['passed','route','stage_count','multiplier','damage_calls','checks']}))
    return 0 if result['passed']else 1


if __name__=='__main__':raise SystemExit(main())
