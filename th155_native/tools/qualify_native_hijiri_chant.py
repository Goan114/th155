"""Qualify four natural Hijiri chant conditions against an unchanged retail replay."""
import argparse,json
from pathlib import Path
from actor_sprites import GameResources
from closure import Closure
from replay_info import read_tracks
from check_native_story_flow import ROOT,sha,write


def read(path):return json.loads(path.read_text('utf8'))


def conditions(rows):
    fight=[s for s in rows if s['state']==8];transitions=[];last=None
    for s in fight:
        q=s['teams'][1];key=(q['motion'],q['chant'])
        if key!=last:transitions.append(dict(count=s['count'],motion=q['motion'],chant=q['chant']));last=key
    first_full=next((s['count']for s in transitions if s['chant']==5),None)
    spent=[s for s in transitions if first_full is not None and s['count']>first_full and s['motion']==3000]
    empty=next((s['count']for s in spent if s['chant']==0),None)
    refill=[s for s in transitions if empty is not None and s['count']>empty and s['motion']==3009]
    initial=[s['chant']for s in transitions if first_full is not None and s['count']<=first_full and s['motion']==3009]
    checks=dict(held_C_chants_to_five=initial==list(range(6)),
        five_skills_each_consume_one=[s['chant']for s in spent]==[4,3,2,1,0],
        exhausted_C_enters_chant=bool(refill)and refill[0]['chant']==0,
        exhausted_stock_refills=[s['chant']for s in refill]==list(range(6)))
    return checks,transitions


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['game','assets','producer','gpu','recording','original','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();native=read(a.producer/'report.json');gpu=read(a.gpu/'report.json');plan=read(a.producer/'plan.json')
    export=read(a.recording/'report.json');original=read(a.original/'report.json');save_frame=read(a.recording/'plan.json')['recording_save_frame']
    states=[s for s in read(a.producer/'states.json')if s['scene']=='battle'and s['frame']<=save_frame]
    offsets={s['frame']-s['count']for s in states};assert len(offsets)==1;offset=offsets.pop();by_count={s['count']:s for s in states}
    retail=[json.loads(l)for l in(a.original/'samples.jsonl').read_text().splitlines()];pairs=0;diff=[]
    for s in retail:
        if s['count']not in by_count:continue
        pairs+=1;n=by_count[s['count']]
        for key in ['state','round']:
            if s[key]!=n[key]:diff.append(dict(count=s['count'],field=key,original=s[key],native=n[key]))
        for side in range(2):
            keys=['motion','life','regain_life','enable_regain','sp','x','y']+(['chant']if side==1 else [])
            for key in keys:
                value=s['teams'][side][key]
                if key in ['x','y']:value=float(format(value,'.6g'))
                if value!=n['teams'][side][key]:diff.append(dict(count=s['count'],side=side,field=key,original=value,native=n['teams'][side][key]))
    nk,nt=conditions(states);ok,ot=conditions(retail);metadata,tracks=read_tracks((a.recording/'recorded.rep').read_bytes())
    r=GameResources(a.game);sources={}
    for name,prepared in [('hijiri_init.nut','actor-definition-109.bin'),('hijiri.nut','actor-definition-110.bin'),('hijiri_base.nut','actor-definition-111.bin')]:
        raw=r.read('data/actor/'+name);assert raw==(a.assets/prepared).read_bytes();sources[name]=dict(prepared=prepared,sha256=sha(a.assets/prepared))
    c=Closure(r.read('data/actor/hijiri_base.nut'));assert c.functions[1][0]==b'Add_ChantCount'and c.functions[2][0]==b'Lost_ChantCount'
    assert c.functions[1][2][2][:2]==(5,2)and c.functions[2][2][2][:2]==(0,2)
    checks=dict(native_flow=native['passed'],GPU_frozen_exact=gpu['passed']and gpu['checks']['frozen_states_exact']and gpu['checks']['frozen_events_exact'],
        unchanged_actual_recording=export['passed']and original['initial_files']['replay/phase1.rep']==sha(a.recording/'recorded.rep')==export['recording']['sha256'],
        two_tracks_correct_actors=metadata['master_name']==['mamizou','hijiri']and len(tracks)==2 and len(tracks[0])==len(tracks[1])==save_frame-offset,
        original_natural_return=original['passed']and original['returned_browser_or_title']and original['maxcount']==len(tracks[0]),
        original_exe_pinned=original['initial_files']['th155.exe']==read(ROOT/'evidence/version.json')['files']['th155.exe']['sha256'],
        inputs_bound=sha(a.producer/'physical.bin')==native['physical_sha256']==gpu['physical_sha256']==export['physical_sha256'],
        current_resources=sha(a.assets/'manifest.json')==plan['manifest_sha256']==read(a.gpu/'plan.json')['manifest_sha256'],
        sample_phase=original['sample_count_phase']==(-offset)%6,paired_states_match=not diff,substantial_pairs=pairs>=len(tracks[0])//6-8,
        no_state_replacement=not plan['actor_device_or_outcome_writes']and original['VM_calls']==original['process_writes']==0 and not original['injection'])
    rows=[dict(condition=k,native=nk[k],original=ok[k],paired=not diff)for k in nk]
    completed=sum(all(row[k]for k in ['native','original','paired'])for row in rows)
    result=dict(passed=all(checks.values())and completed==len(rows),scope=__doc__,checks=checks,rows=rows,completed=completed,total=len(rows),percentage=100*completed/len(rows),
        paired_samples=pairs,mismatches=diff,native_transitions=nt,original_transitions=ot,sources=sources,producer=str(a.producer),gpu=str(a.gpu),recording=str(a.recording),original=str(a.original),
        manifest_sha256=plan['manifest_sha256'],original_report_sha256=sha(a.original/'report.json'),original_samples_sha256=sha(a.original/'samples.jsonl'),verifier_sha256=sha(Path(__file__)),
        same_Present=False,pixels=False,whole_character_complete=False,normal_numbers_changed=False,
        limits=['Four selected stock conditions, not all skills or interruptions.','Original polling is sampled, not every-update. Coordinates compared at native serializer six-significant-digit precision.'])
    files=[p for folder in [a.producer,a.gpu,a.recording,a.original]for p in folder.rglob('*')if p.is_file()]
    result['artifact_inventory']=dict(files=len(files),bytes=sum(p.stat().st_size for p in files),full_resource_copies=0)
    write(a.output,result);print(json.dumps({k:result[k]for k in ['passed','completed','total','paired_samples','mismatches']}));return 0 if result['passed']else 1


if __name__=='__main__':raise SystemExit(main())
