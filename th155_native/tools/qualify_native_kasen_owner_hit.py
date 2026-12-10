"""Pair a natural Marisa laser hit and Kasen live-occult release with retail."""
import argparse,bisect,json
from pathlib import Path
from actor_sprites import GameResources
from closure import Closure
from replay_info import read_tracks
from check_native_story_flow import ROOT,sha,write


def read(p):return json.loads(p.read_text('utf8'))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['game','assets','producer','gpu','recording','original','output']:p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();native=read(a.producer/'report.json');gpu=read(a.gpu/'report.json');export=read(a.recording/'report.json');original=read(a.original/'report.json');plan=read(a.producer/'plan.json')
    cut=read(a.recording/'plan.json')['recording_save_frame'];states=[s for s in read(a.producer/'states.json')if s['scene']=='battle'and s['frame']<=cut]
    offsets={s['frame']-s['count']for s in states};assert len(offsets)==1;offset=offsets.pop();by_count={s['count']:s for s in states}
    events=[e for e in read(a.producer/'events.json')if e['scene']=='battle'and e['frame']<=cut];frames=[e['frame']for e in events]
    retail=[json.loads(l)for l in(a.original/'samples.jsonl').read_text().splitlines()];diff=[];pairs=object_pairs=0
    for s in retail:
        count=s['count']
        if count in by_count:
            n=by_count[count];pairs+=1
            for key in ['state','round']:
                if s[key]!=n[key]:diff.append(dict(count=count,field=key,original=s[key],native=n[key]))
            for side in range(2):
                for key in ['motion','life','regain_life','enable_regain','sp','x','y']:
                    value=s['teams'][side][key]
                    if key in ['x','y']:value=float(format(value,'.6g'))
                    if value!=n['teams'][side][key]:diff.append(dict(count=count,team=side,field=key,original=value,native=n['teams'][side][key]))
        index=bisect.bisect_right(frames,count+offset)-1
        if index<0:continue
        e=events[index];objects=[o for o in s['objects']if o['motion']==2509];object_pairs+=1
        takes=sorted(o['take']for o in objects);expected=sorted(o['take']for o in e['kasen_shots'])
        if takes!=expected:diff.append(dict(count=count,field='occult live takes',original=takes,native=expected))
        if len(objects)==1 and e['kasen_object']:
            for key in ['motion','take','count','life','cancelCount','hitResult']:
                if objects[0][key]!=e['kasen_object'][key]:diff.append(dict(count=count,field='occult '+key,original=objects[0][key],native=e['kasen_object'][key]))
        for key in ['motion','life']:
            if s['teams'][1][key]!=e['kasen_owner'][key]:diff.append(dict(count=count,field='owner '+key,original=s['teams'][1][key],native=e['kasen_owner'][key]))
    hit=next((s for s in retail if s['objects']and 200<=s['teams'][1]['motion']<300 and s['teams'][1]['life']<9999),None)
    ended=next((s for s in retail if hit and s['count']>hit['count']and not s['objects']),None)
    native_hit=next((e for e in events if e['kasen_object']and e['kasen_owner']['damage']),None)
    native_end=next((e for e in events if native_hit and e['frame']>native_hit['frame']and not e['kasen_object']and not e['kasen_shots']),None)
    metadata,tracks=read_tracks((a.recording/'recorded.rep').read_bytes());r=GameResources(a.game);sources={}
    for name,prepared in [('kasen_shot.nut','actor-definition-198.bin'),('marisa.nut','actor-definition-86.bin'),('marisa_base.nut','actor-definition-88.bin')]:
        raw=r.read('data/actor/'+name);assert raw==(a.assets/prepared).read_bytes();sources[name]=dict(prepared=prepared,sha256=sha(a.assets/prepared))
    c=Closure(r.read('data/actor/kasen_shot.nut'));assert c.functions[104][0]==b'Shot_Okult'and c.functions[114][1][:3]==[b'owner',b'IsDamage',b'ReleaseActor']
    first_cast=min(e['frame']-offset for e in events if e['kasen_owner']['motion']==2500)
    checks=dict(native_flow=native['passed'],frozen_GPU=gpu['passed']and gpu['checks']['frozen_states_exact']and gpu['checks']['frozen_events_exact'],
        frozen_export=export['passed']and export['checks']['frozen_states_exact']and export['checks']['frozen_events_exact'],
        original_natural_return=original['passed']and original['returned_browser_or_title']and original['replay_file_unchanged'],
        two_real_tracks=metadata['master_name']==['marisa','kasen']and metadata['slave_name']==['reimu','reimu']and len(tracks)==2 and len(tracks[0])==len(tracks[1])==cut-offset==original['maxcount'],
        recording_bound=original['initial_files']['replay/phase1.rep']==sha(a.recording/'recorded.rep')==export['recording']['sha256'],
        physical_input_bound=sha(a.producer/'physical.bin')==native['physical_sha256']==gpu['physical_sha256']==export['physical_sha256'],
        plans_bound=all(sha(folder/'plan.json')==report['plan_sha256']for folder,report in [(a.producer,native),(a.gpu,gpu),(a.recording,export)]),
        original_exe_pinned=original['initial_files']['th155.exe']==read(ROOT/'evidence/version.json')['files']['th155.exe']['sha256'],
        resource_tuple=sha(a.assets/'manifest.json')==plan['manifest_sha256']==read(a.gpu/'plan.json')['manifest_sha256'],
        neutral_start_before_actual_occult=all(all(t['life']==9999 and all(t['input'][key]==0 for key in ['b0','b1','b2','b3'])for t in s['teams'])for s in states if s['count']<first_cast),
        original_owner_hit_while_object_live=bool(hit)and all(o['take']==1 and o['cancelCount']==3 and o['hitResult']==0 for o in hit['objects']),
        original_release_next_update=bool(ended)and ended['count']==hit['count']+1,
        native_same_hit_and_release=bool(native_end)and bool(ended)and native_hit['frame']-offset==hit['count']and native_end['frame']-offset==ended['count'],
        neither_target_captured=all(s['teams'][0]['motion']!=301 and s['teams'][1]['motion']!=2501 for s in retail),
        substantial_pairs=pairs>=len(tracks[0])//6-4 and object_pairs>=pairs,paired_states_and_objects=not diff,
        no_state_replacement=not plan['actor_device_or_outcome_writes']and original['VM_calls']==original['process_writes']==0 and not original['injection'])
    files=[p for folder in [a.producer,a.gpu,a.recording,a.original]for p in folder.rglob('*')if p.is_file()]
    passed=all(checks.values());result=dict(passed=passed,scope=__doc__,completed=int(passed),total=1,percentage=100*int(passed),checks=checks,
        state_pairs=pairs,object_pairs=object_pairs,mismatches=diff,owner_hit_count=hit['count']if hit else None,release_count=ended['count']if ended else None,
        sources=sources,manifest_sha256=plan['manifest_sha256'],producer=str(a.producer),gpu=str(a.gpu),recording=str(a.recording),original=str(a.original),
        original_report_sha256=sha(a.original/'report.json'),original_samples_sha256=sha(a.original/'samples.jsonl'),verifier_sha256=sha(Path(__file__)),
        inventory=dict(files=len(files),bytes=sum(p.stat().st_size for p in files),full_resource_copies=0),same_Present=False,pixels=False,whole_character_complete=False,normal_numbers_changed=False,
        limits=['Only the outbound uncaptured projectile owner-hit release; captured-target release and other return branches remain unverified.','Original snapshots are polled; coordinates compare at native six-significant-digit precision.'])
    write(a.output,result);print(json.dumps({k:result[k]for k in ['passed','completed','total','state_pairs','object_pairs','owner_hit_count','release_count','mismatches']}));return 0 if passed else 1


if __name__=='__main__':raise SystemExit(main())
