"""Twelve natural-menu MP/OP boundary edits on both teams; no original pixel claim."""
import argparse
import copy
import json
from pathlib import Path
from check_native_story_flow import ROOT,sha,write
from check_native_table import decode,data_only


def read(path):return json.loads(path.read_text('utf8'))


def text_keys(value):
    if isinstance(value,dict):return {k.decode()if isinstance(k,bytes)else k:text_keys(v)for k,v in value.items()}
    if isinstance(value,list):return [text_keys(v)for v in value]
    return value


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['assets','producer','gpu','output']:p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--pilot',type=Path,help='Optional inventory pilot included in the file-budget accounting.')
    a=p.parse_args();producer=read(a.producer/'report.json');gpu=read(a.gpu/'report.json')
    plan=read(a.producer/'plan.json');gp=read(a.gpu/'plan.json')
    samples=read(a.producer/'settings-samples.json');states=read(a.producer/'states.json')
    options=read(a.producer/'options.json');assert len(options)==1
    options=options[0];expected=[(side,name,index)for side in range(2)for name,indices in [('mp',[1,0,6]),('op',[1,0,5])]for index in indices]
    rows=[]
    for sample in samples:
        side,name,index=sample['page'],sample['name'],sample['expected']
        before,applied,reset=[sample[k]for k in ['before','applied','reset']]
        wanted=copy.deepcopy(before['config']);wanted[name][side]=index
        limit=options[name][index];cap=options[name][-1]
        points=[s for s in states if before['frame']<s['frame']<=reset['frame']and s['scene']=='battle'and s['config']==wanted]
        values=[s['teams'][side][name]for s in points]
        checks=dict(requested_config_only=applied['config']==reset['config']==wanted,
            original_apply_and_restart=applied['apply']>before['apply']and reset['restart']>applied['restart'],
            returned_to_real_battle=applied['scene']==reset['scene']=='battle',
            selected_teams_retained=all([(t['master'],t['slave'])for t in s['teams']]==[('reimu','marisa'),('marisa','reimu')]for s in [applied,reset]),
            both_team_limits_match_original_option_tables=all(s['limits'][n+'_max']==[options[n][v]for v in wanted[n]]for s in [applied,reset]for n in ['mp','op']),
            several_live_samples=len(points)>2)
        if limit<0:
            checks['natural_recovery_observed']=len(set(values))>1 and values[-1]>values[0]and all(0<=v<=cap for v in values)
        else:
            checks['fixed_resource_apply_and_reset']=applied['teams'][side][name]==reset['teams'][side][name]==limit
            checks['fixed_resource_live_samples']=bool(values)and all(v==limit for v in values)
        rows.append(dict(side=side,resource=name,index=index,limit=limit,mode='natural-recovery'if limit<0 else'fixed-zero'if limit==0 else'fixed-cap',
            passed=all(checks.values()),checks=checks,samples=len(points),observed_min=min(values)if values else None,observed_max=max(values)if values else None,
            applied=applied['teams'][side][name],reset=reset['teams'][side][name]))
    sources=['practice-ui-scene-practice.bin','practice-ui-practice.bin','practice_ui_host.nut','session_host.nut']
    manifest=read(a.assets/'manifest.json')
    saved=text_keys(data_only(decode(a.producer/'assets/system.dat')))
    checks=dict(producer_passed=producer['passed'],GPU_passed=gpu['passed'],
        exact_twelve_requested_choices=[(s['page'],s['name'],s['expected'])for s in samples]==expected,
        all_boundary_rows=len(rows)==12 and all(r['passed']for r in rows),
        frozen_state_trajectory=gpu['checks']['frozen_state_trajectory_exact'],
        frozen_options=read(a.gpu/'options.json')==[options],
        saved_practice_config=saved['practice']==samples[-1]['reset']['config'],
        shared_resource_bank=plan['full_resource_copy']==gp['full_resource_copy']==False and plan['workspace']==gp['workspace'],
        plan_and_input_bindings=sha(a.producer/'plan.json')==producer['plan_sha256']and sha(a.gpu/'plan.json')==gpu['plan_sha256']and sha(a.producer/'physical.bin')==producer['physical_sha256']==sha(a.gpu/'physical.bin')==gpu['physical_sha256'],
        same_resource_version=sha(a.assets/'manifest.json')==plan['manifest_sha256']==gp['manifest_sha256'],
        pinned_original_scripts=all(sha(a.assets/n)==manifest[n]for n in sources),
        both_producer_and_gpu_returned_title=producer['checks']['returned_title']and gpu['checks']['returned_title'])
    artifact_roots=[a.producer,a.gpu]+([a.pilot]if a.pilot else[])
    paths=[p for root in artifact_roots for p in root.rglob('*')if p.is_file()]
    result=dict(passed=all(checks.values()),scope=__doc__,checks=checks,completed=sum(r['passed']for r in rows),total=12,percentage=100*sum(r['passed']for r in rows)/12,
        rows=rows,original_option_arrays={n:options[n]for n in ['mp','op']},sources={n:sha(a.assets/n)for n in sources},
        producer=str(a.producer),gpu=str(a.gpu),producer_report_sha256=sha(a.producer/'report.json'),gpu_report_sha256=sha(a.gpu/'report.json'),
        input_driver_sha256=plan['driver_sha256'],GPU_driver_sha256=gp['driver_sha256'],manifest_sha256=plan['manifest_sha256'],
        natural_title_select_pause=True,only_physical_keys_requested=True,observer_actor_or_config_writes=False,
        game_implementation_changed=False,same_original_Present=False,original_whole_states=False,pixels=False,
        artifact_roots=list(map(str,artifact_roots)),new_artifact_files_including_pilot=len(paths),new_artifact_bytes_including_pilot=sum(p.stat().st_size for p in paths),
        limits=['Default Reimu/Marisa teams only.','No combat resource-spending acceptance; unlimited-under-attack is not inferred from fixed resource values.','Original script option arrays and native frozen trajectory, not a new original dynamic or pixel pairing.','Other practice options, story difficulties/OD/tutorial branches and device combinations remain separate.'],
        verifier_sha256=sha(Path(__file__)),commands=[
            'python -X utf8 tools/check_native_practice_settings.py --assets build/prepared-resources --driver bin/th155-input.exe --fixture profiles/default --case-plan validation/practice-resource-boundaries.json --output artifacts/NEW-practice-resources --frames 14000 --timeout 120',
            'python -X utf8 tools/check_native_practice_settings.py --assets build/prepared-resources --driver bin/th155-native.exe --fixture profiles/default --producer artifacts/NEW-practice-resources --gpu --output artifacts/NEW-practice-resources-gpu --timeout 120',
            'python -X utf8 tools/qualify_native_practice_resource_boundaries.py --assets build/prepared-resources --producer artifacts/NEW-practice-resources --gpu artifacts/NEW-practice-resources-gpu --output artifacts/NEW-practice-resources-result.json'])
    write(a.output,result);print(json.dumps({k:result[k]for k in ['passed','checks','completed','total','new_artifact_files_including_pilot','new_artifact_bytes_including_pilot']}))
    return 0 if result['passed']else 1


if __name__=='__main__':raise SystemExit(main())
