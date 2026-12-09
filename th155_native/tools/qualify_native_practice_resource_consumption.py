"""Six P0 MP/OP consumption cases via physical practice UI, actions and reset."""
import argparse
import json
from pathlib import Path
import struct
from check_native_story_flow import sha,write
from closure import Closure


def read(p):return json.loads(p.read_text('utf8'))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['assets','producer','gpu','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();pr=read(a.producer/'report.json');gr=read(a.gpu/'report.json')
    plan=read(a.producer/'plan.json');gp=read(a.gpu/'plan.json')
    samples=read(a.producer/'settings-samples.json');events=read(a.producer/'resource-events.json');states=read(a.producer/'states.json')
    expected=[(n,i,c)for n,c,indices in [('mp','shoot',[1,0,6]),('op','shoot_tag',[1,0,5])]for i in indices]
    physical=(a.producer/'physical.bin').read_bytes();frames,pads=struct.unpack_from('<II',physical,8)
    assert physical[:8]==b'TH155INP'and pads==0 and len(physical)==16+frames*256
    rows=[]
    for s in samples:
        start,end=s['trial_start'],s['trial_end'];n,index=s['name'],s['expected']
        es=[v for v in events if start<v['frame']<=end]
        ss=[v for v in states if start<=v['frame']<=end and v['scene']=='battle']
        values=[v[n]for v in es]+[v['teams'][0][n]for v in ss]
        limit={1:0,0:-1,6:1000,5:2000}[index]
        checks=dict(actual_battle_samples=len(ss)>30,menu_limit_applied=s['reset']['limits'][n+'_max'][0]==limit,
            original_apply_restart=s['applied']['apply']>s['before']['apply']and s['reset']['restart']>s['applied']['restart'],
            physical_shot_received=any(v['teams'][0]['input']['b1']>0 for v in ss))
        drops=[];rises=[]
        if n=='mp':
            drops=[x[n]-y[n]for x,y in zip(es,es[1:])if y[n]<x[n]]
            rises=[y[n]-x[n]for x,y in zip(es,es[1:])if y[n]>x[n]]
            if index==1:
                checks['zero_MP_blocks_shot']=bool(values)and set(values)=={0}and all(v['teams'][0]['actor']['motion']==0 for v in ss)
            else:
                checks['real_two_shots_consume_400']=drops==[200,200]and any(v['motion']==2025 for v in es)
                checks['recovered_to_1000']=s['reset']['teams'][0]['mp']==1000
                checks['expected_recovery_steps']=rises==([10]*40 if index==0 else[400])
        else:
            # Original Input_Master requires forward + D during the shot.
            pulse=[physical[16+(start+off-1)*256:16+(start+off)*256]for off in range(611,624)]
            checks['physical_forward_and_tag']=all(v[205]>=128 and v[30]>=128 for v in pulse)
            checks['tag_buffer_observed']=any(v['reserve3']>0 for v in es)
            window=[v for v in es if start+600<=v['frame']<start+1008]
            drops=[x[n]-y[n]for x,y in zip(window,window[1:])if y[n]<x[n]]
            rises=[y[n]-x[n]for x,y in zip(es,es[1:])if y[n]>x[n]and y['frame']>start+1008]
            if index==1:
                checks['insufficient_OP_blocks_shot_change']=not any(v['motion']==3920 for v in es)
                checks['OP_stays_below_1000']=max(values)<1000
            else:
                checks['actual_shot_change']=any(v['motion']==3920 and v['role']=='slave'for v in es)
                checks['original_500_OP_drain']=drops==[4]*125
                checks['recovery_target']=s['reset']['teams'][0]['op']==(1000 if index==0 else 2000)
                checks['expected_recovery_steps']=bool(rises)and(max(rises)<=2 if index==0 else rises==[500])
        rows.append(dict(resource=n,index=index,mode='natural'if index==0 else'zero'if index==1 else'fixed-cap',
            passed=all(checks.values()),checks=checks,start=start,end=end,minimum=min(values),maximum=max(values),
            final=s['reset']['teams'][0][n],consumed=sum(drops),drop_steps=sorted(set(drops)),recovery_steps=sorted(set(rises))))
    inputs=Closure((a.assets/'actor-definition-7.bin').read_bytes()).functions[3]
    change=Closure((a.assets/'actor-definition-63.bin').read_bytes()).functions[90]
    contract=dict(original_input_function=inputs[0]==b'Input_Master',forward_gate=all(v in inputs[1]for v in [b'rsv_x',b'direction',b'rsv_y',b'Team_Change_Shot']),
        original_shot_change=change[0]==b'Team_Change_Shot',leak_500=(500,2,6,0,0)in change[2])
    source_names=['actor-definition-7.bin','actor-definition-53.bin','actor-definition-63.bin']
    manifest=read(a.assets/'manifest.json')
    checks=dict(producer_passed=pr['passed'],GPU_passed=gr['passed'],exact_six_cases=[(s['name'],s['expected'],s['combat'])for s in samples]==expected,
        all_resource_outcomes=len(rows)==6 and all(r['passed']for r in rows),
        frozen_native_states=gr['checks']['frozen_state_trajectory_exact'],frozen_resource_events=gr['checks']['frozen_resource_events_exact'],
        same_physical_inputs=sha(a.producer/'physical.bin')==pr['physical_sha256']==sha(a.gpu/'physical.bin')==gr['physical_sha256'],
        plan_bindings=sha(a.producer/'plan.json')==pr['plan_sha256']and sha(a.gpu/'plan.json')==gr['plan_sha256'],
        original_script_contract=all(contract.values())and all(sha(a.assets/n)==manifest[n]for n in source_names),
        same_assets=sha(a.assets/'manifest.json')==plan['manifest_sha256']==gp['manifest_sha256'],
        fixture_unchanged=pr['checks']['fixture_unchanged']and gr['checks']['fixture_unchanged'],
        returned_title=pr['checks']['returned_title']and gr['checks']['returned_title'],
        diagnostic_command_wrapper_disabled=b'if(false){local a=battle.team[0].master' in(a.producer/'entry.nut').read_bytes(),
        no_resource_tree_copies=plan['full_resource_copy']==gp['full_resource_copy']==False)
    paths=[p for root in [a.producer,a.gpu]for p in root.rglob('*')if p.is_file()]
    result=dict(passed=all(checks.values()),scope=__doc__,checks=checks,completed=sum(r['passed']for r in rows),total=6,percentage=100*sum(r['passed']for r in rows)/6,
        rows=rows,source_contract=contract,source_sha256={n:sha(a.assets/n)for n in source_names},
        producer=str(a.producer),gpu=str(a.gpu),producer_report_sha256=sha(a.producer/'report.json'),GPU_report_sha256=sha(a.gpu/'report.json'),
        driver_sha256={'input':plan['driver_sha256'],'GPU':gp['driver_sha256']},manifest_sha256=plan['manifest_sha256'],
        natural_title_select_pause=True,physical_inputs_only=True,game_implementation_changed=False,
        original_dynamic_or_pixels_compared=False,artifact_files=len(paths),artifact_bytes=sum(p.stat().st_size for p in paths),
        limits=['P0 Reimu/Marisa practice only; not all characters, P1, incoming hits or device configurations.','Original script contracts and identical native input/GPU trajectories; no new stock dynamic or pixel pairing.'],
        verifier_sha256=sha(Path(__file__)))
    write(a.output,result);print(json.dumps({k:result[k]for k in ['passed','checks','completed','total','artifact_files','artifact_bytes']}))
    return 0 if result['passed']else 1


if __name__=='__main__':raise SystemExit(main())
