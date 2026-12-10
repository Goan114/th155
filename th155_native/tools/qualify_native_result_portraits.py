"""Check the natural result-message repair and original-derived portrait metadata."""
import argparse,json,struct
from pathlib import Path
from check_native_story_flow import ROOT,sha,write
from actor_sprites import GameResources
from prepare_native_result_portraits import prepare,PATCH_HASHES


def read(p):return json.loads(p.read_text())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['game','assets','before','producer','gpu','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();old=read(a.before/'report.json');run=read(a.producer/'report.json');gpu=read(a.gpu/'report.json')
    manifest=read(a.assets/'manifest.json');files,resources=prepare(GameResources(a.game))
    raw=(a.before/'physical.bin').read_bytes();now=(a.producer/'physical.bin').read_bytes();count,pads=struct.unpack_from('<II',raw,8)
    states=read(a.producer/'states.json');events=read(a.producer/'events.json');old_states=read(a.before/'states.json');old_events=read(a.before/'events.json')
    def loads(folder):return[json.loads(l[14:])for l in(folder/'stderr.txt').read_text('cp932',errors='replace').splitlines()if l.startswith('DUEL_PORTRAIT ')]
    loaded=loads(a.producer);gpu_loaded=loads(a.gpu)
    old_manifest_sha=read(a.before/'plan.json')['manifest_sha256'];archive=ROOT/'sandbox/replay-worker/resource-history'/old_manifest_sha
    original_manifest=read(archive/'manifest.json')
    checks=dict(original_failure_is_missing_Kasen_right_definition=not old['passed']and any('kasen/face_r.pat'in e for e in old['errors']),
        physical_prefix_preserved=pads==1 and raw[16:]==now[16:16+count*320],
        previous_state_samples_preserved=all(v=={k:states[i][k]for k in v}for i,v in enumerate(old_states)),
        previous_events_preserved=old_events==[v for v in events if v['frame']<=count],
        original_derived_definitions_exact=all((a.assets/n).read_bytes()==v and sha(a.assets/n)==PATCH_HASHES[n]==manifest[n]for n,v in files.items()),
        only_definitions_and_alias_map_changed=all(manifest[n]==h for n,h in original_manifest.items()if n!='talk-animation-files.nut'),
        natural_portrait_actually_loaded=loaded==[dict(path='/result-portrait-kasen-face_r.nut',frame=7621)],
        complete_match=any(s['scene']=='battle'and max(s['win'])>=2 for s in states),
        portrait_then_select_then_title=any(s['portraits']and s['scene']=='select'for s in states)and events[-1].get('live_count')==0 and events[-1]['scene']=='title',
        flow_and_fixture=run['passed']and run['checks']['fixture_unchanged'],
        frozen_GPU=gpu['passed']and gpu['checks']['frozen_states_exact']and gpu['checks']['frozen_events_exact']and gpu_loaded==loaded,
        GPU_no_missing_visuals=gpu['window']['frames_with_missing_visuals']==0,
        input_bindings=sha(a.producer/'physical.bin')==run['physical_sha256']==gpu['physical_sha256'],
        current_tuple=sha(a.assets/'manifest.json')==read(a.producer/'plan.json')['manifest_sha256']==read(a.gpu/'plan.json')['manifest_sha256'])
    groups={'original-derived38-definition metadata':['original_derived_definitions_exact','only_definitions_and_alias_map_changed'],
            'failing input/state prefix':['original_failure_is_missing_Kasen_right_definition','physical_prefix_preserved','previous_state_samples_preserved','previous_events_preserved'],
            'natural result portrait and return':['natural_portrait_actually_loaded','complete_match','portrait_then_select_then_title','flow_and_fixture'],
            'window replay and tuple':['frozen_GPU','GPU_no_missing_visuals','input_bindings','current_tuple']}
    completed=sum(all(checks[k]for k in keys)for keys in groups.values())
    result=dict(passed=all(checks.values()),scope=__doc__,checks=checks,completed=completed,total=len(groups),percentage=100*completed/len(groups),coverage_groups=groups,original_definitions=len(resources['sources']),new_definitions=len(resources['definitions']),
        new_definition_bytes=sum(len(v)for n,v in files.items()if n!='talk-animation-files.nut'),new_images=0,
        portrait_loads=loaded,old_prefix_updates=count,old_state_samples=len(old_states),old_event_samples=len(old_events),
        producer=str(a.producer),before=str(a.before),gpu=str(a.gpu),manifest_sha256=sha(a.assets/'manifest.json'),resources=resources,
        verifier_sha256=sha(Path(__file__)),normal_game_numbers_changed=False,gameplay_memory_restored=False,
        original_process_compared=False,same_Present=False,pixels=False,
        limits=['All38 portrait definitions checked from original JSON; the natural result flow here exercises Kasen only.',
                'Original absent name.png resources remain absent; no replacement images were invented.',
                'Earlier short runs returned before loading the result portrait and are not accepted as repair verification.'])
    write(a.output,result);print(json.dumps(dict(passed=result['passed'],checks=checks,definitions=result['original_definitions'],added=result['new_definitions'])))
    return 0 if result['passed']else 1


if __name__=='__main__':raise SystemExit(main())
