"""Qualify individually named Mamizou hit paths from independent-device natural VS runs."""
import argparse,bisect,json
from pathlib import Path
from check_native_story_flow import ROOT,sha,write


def read(p):return json.loads(p.read_text('utf8'))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['producer','gpu','output']:p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--required',default='A,B,C',help='Exact alien families to qualify; do not infer other families.')
    a=p.parse_args();wanted=set(a.required.split(','));assert wanted and wanted<={'A','B','C'}
    r=read(a.producer/'report.json');g=read(a.gpu/'report.json');plan=read(a.producer/'plan.json');gp=read(a.gpu/'plan.json')
    events=read(a.producer/'events.json');states=read(a.producer/'states.json');battle=[s for s in states if s['scene']=='battle'and s['state']==8]
    drops=[];previous=None
    for e in events:
        if 'stock'not in e:continue
        if previous is not None and e['stock']<previous['stock']:
            after={v['id']for v in e['targets']}
            lost=[v for v in previous['targets']if v['life']<=0 and v['id']not in after]
            drops.append(dict(before=previous,after=e,lost=lost))
        previous=e
    rows=[]
    for kind in sorted(wanted):
        hits=[d for d in drops if any(v['kind']==kind for v in d['lost'])];lifetimes=[]
        for d in hits:
            born=set(d['after']['children'])-set(d['before']['children'])
            for serial in sorted(born):
                retired=next((e['frame']for e in events if e['frame']>d['after']['frame']and 'children'in e and serial not in e['children']),None)
                lifetimes.append(dict(serial=serial,born=d['after']['frame'],retired=retired))
        checks=dict(actual_hits=bool(hits),original_life=any(v['kind']==kind and v['life']==(1 if kind=='A'else 200)for e in events for v in e.get('targets',[])),
            KO_next_update_and_one_per_target=all(d['after']['frame']==d['before']['frame']+1 and d['before']['stock']-d['after']['stock']==len(d['lost'])and not d['before']['handler']and not d['after']['handler']for d in hits),
            fall_created_and_retired=len(lifetimes)==sum(len(d['lost'])for d in hits)and all(v['retired']is not None for v in lifetimes))
        rows.append(dict(kind=kind,passed=all(checks.values()),checks=checks,hits=hits,fall_lifetimes=lifetimes))
    checks=dict(producer_flow=r['passed'],gpu_flow=g['passed'],all_requested_paths=all(v['passed']for v in rows),
        current_tuple=plan['driver_sha256']==sha(ROOT/'bin/th155-input.exe')and gp['driver_sha256']==sha(ROOT/'bin/th155-native.exe')and plan['manifest_sha256']==gp['manifest_sha256']==sha(ROOT/'build/prepared-resources/manifest.json'),
        bound_inputs_and_plans=sha(a.producer/'physical.bin')==r['physical_sha256']==sha(a.gpu/'physical.bin')and sha(a.producer/'plan.json')==r['plan_sha256']and sha(a.gpu/'plan.json')==g['plan_sha256'],
        exact_window_trajectory=g['checks']['frozen_states_exact']and g['checks']['frozen_events_exact'],
        independent_devices=bool(battle)and all([t['device']for t in s['teams']]==[-1,0]for s in battle),
        selected_characters=all([t['master']for t in s['teams']]==['mamizou','marisa']for s in battle),
        no_game_or_device_writes=not plan['actor_device_or_outcome_writes']and not plan['full_resource_copy'],
        title_teardown=events[-1]['scene']=='title'and events[-1]['live_count']==0)
    result=dict(passed=all(checks.values()),scope=__doc__,completed=sum(v['passed']for v in rows),total=len(rows),checks=checks,rows=rows,
        frames=r['frames'],producer=str(a.producer),gpu=str(a.gpu),source_sha256={f'actor-definition-{i}.bin':sha(ROOT/f'build/prepared-resources/actor-definition-{i}.bin')for i in[169,170,171,174]},
        original_full_process_compared=False,same_original_Present=False,pixels=False,
        limits='P0 master Mamizou, P1 Marisa, each named family and observed hit timings only; not a whole-character or original-process acceptance.',verifier_sha256=sha(Path(__file__)))
    write(a.output,result);print(json.dumps(dict(passed=result['passed'],checks=checks,paths=[dict(kind=v['kind'],passed=v['passed'],hits=len(v['hits']))for v in rows])))
    return 0 if result['passed']else 1


if __name__=='__main__':raise SystemExit(main())
