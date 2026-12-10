"""Pair Futo plate creation, oldest eviction, charge breaks and cap10 with retail."""
import argparse,json
from pathlib import Path
from actor_sprites import GameResources
from closure import Closure
from replay_info import read_tracks
from check_native_story_flow import ROOT,sha


def read(p):return json.loads(p.read_text('utf8'))


def conditions(rows):
    ids=lambda r:[p['id']for p in r['plates']];evictions=[];breaks=[]
    for a,b in zip(rows,rows[1:]):
        old,new=ids(a),ids(b)
        if len(old)==len(new)==5 and old!=new and old[1:]==new[:-1]and a['broken']==b['broken']:evictions.append(b['count'])
        if b['broken']>a['broken']:breaks.append(dict(count=b['count'],before=a['broken'],after=b['broken'],removed=len(old)-len(new)))
    first_cap=next((r['count']for r in rows if r['broken']==10 and not r['plates']),None)
    refilled=next((r['count']for r in rows if first_cap is not None and r['count']>first_cap and len(r['plates'])==5),None)
    cleared=next((r['count']for r in rows if refilled is not None and r['count']>refilled and not r['plates']and r['broken']==10),None)
    checks=dict(normal_shot_leaves_plates=any(len(r['plates'])==1 and r['broken']==0 for r in rows)and any(len(r['plates'])==5 for r in rows),
        at_most_five_and_oldest_evicted=bool(evictions)and all(len(r['plates'])<=5 for r in rows),
        charge_breaks_increment_counter=bool(breaks)and all(b['after']-b['before']==b['removed']for b in breaks)and any(r['motion']==2020 for r in rows),
        further_breaks_clamp_at_ten=cleared is not None and any(refilled<r['count']<cleared and r['motion']==2020 for r in rows)and all(0<=r['broken']<=10 for r in rows))
    return checks,dict(eviction_counts=evictions,breaks=breaks,first_cap=first_cap,refill_after_cap=refilled,clear_after_cap=cleared)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['game','assets','producer','gpu','recording','original','output']:p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();native=read(a.producer/'report.json');gpu=read(a.gpu/'report.json');export=read(a.recording/'report.json');original=read(a.original/'report.json');plan=read(a.producer/'plan.json')
    cut=read(a.recording/'plan.json')['recording_save_frame'];states=[s for s in read(a.producer/'states.json')if s['scene']=='battle'and s['frame']<=cut]
    offsets={s['frame']-s['count']for s in states};assert len(offsets)==1;offset=offsets.pop();by_count={s['count']:s for s in states}
    retail=[json.loads(l)for l in(a.original/'samples.jsonl').read_text().splitlines()];pairs=0;diff=[]
    for s in retail:
        if s['count']not in by_count:continue
        n=by_count[s['count']];pairs+=1
        for key in ['state','round']:
            if s[key]!=n[key]:diff.append(dict(count=s['count'],field=key,original=s[key],native=n[key]))
        for side in range(2):
            for key in ['motion','life','regain_life','enable_regain','sp','x','y']:
                value=s['teams'][side][key]
                if key in ['x','y']:value=float(format(value,'.6g'))
                if value!=n['teams'][side][key]:diff.append(dict(count=s['count'],side=side,field=key,original=value,native=n['teams'][side][key]))
        q=s['teams'][1]
        for key,nkey in [('brokenDish','broken'),('dishLevel','level')]:
            if q[key]!=n['futo'][nkey]:diff.append(dict(count=s['count'],field=key,original=q[key],native=n['futo'][nkey]))
        shape=lambda plates:[(p['motion'],p['take'])for p in plates]
        if shape(q['plates'])!=shape(n['futo']['plates']):diff.append(dict(count=s['count'],field='ordered plate motions/takes',original=shape(q['plates']),native=shape(n['futo']['plates'])))
    nr=[dict(count=s['count'],motion=s['teams'][1]['motion'],**s['futo'])for s in states]
    rr=[dict(count=s['count'],motion=s['teams'][1]['motion'],broken=s['teams'][1]['brokenDish'],plates=[dict(id=p['address'],motion=p['motion'],take=p['take'])for p in s['teams'][1]['plates']])for s in retail]
    nk,nw=conditions(nr);ok,ow=conditions(rr);metadata,tracks=read_tracks((a.recording/'recorded.rep').read_bytes());r=GameResources(a.game);sources={}
    for name,prepared in [('futo_init.nut','actor-definition-121.bin'),('futo.nut','actor-definition-122.bin'),('futo_shot.nut','actor-definition-126.bin')]:
        raw=r.read('data/actor/'+name);assert raw==(a.assets/prepared).read_bytes();sources[name]=dict(prepared=prepared,sha256=sha(a.assets/prepared))
    c=Closure(r.read('data/actor/futo_shot.nut'));assert c.functions[16][0]==b'SetDish'and c.functions[24][0]==b'BreakDishCount'
    assert c.functions[16][2][39]==(6,2,4,0,0)and c.functions[16][2][40]==(19,29,4,3,2)
    assert c.functions[24][2][7]==(10,2,3,0,0)and c.functions[24][2][8]==(4,29,3,2,0)
    checks=dict(native_flow=native['passed'],GPU_frozen_exact=gpu['passed']and gpu['checks']['frozen_states_exact']and gpu['checks']['frozen_events_exact'],
        export_frozen_exact=export['passed']and export['checks']['frozen_states_exact']and export['checks']['frozen_events_exact'],
        original_natural_return=original['passed']and original['returned_browser_or_title']and original['replay_file_unchanged'],
        actual_two_tracks=metadata['master_name']==['mamizou','futo']and len(tracks)==2 and len(tracks[0])==len(tracks[1])==cut-offset==original['maxcount'],
        recording_bound=original['initial_files']['replay/phase1.rep']==sha(a.recording/'recorded.rep')==export['recording']['sha256'],
        input_bound=sha(a.producer/'physical.bin')==native['physical_sha256']==gpu['physical_sha256']==export['physical_sha256'],
        plans_bound=all(sha(folder/'plan.json')==report['plan_sha256']for folder,report in [(a.producer,native),(a.gpu,gpu),(a.recording,export)]),
        current_resources=sha(a.assets/'manifest.json')==plan['manifest_sha256']==read(a.gpu/'plan.json')['manifest_sha256'],
        original_EXE_pinned=original['initial_files']['th155.exe']==read(ROOT/'evidence/version.json')['files']['th155.exe']['sha256'],
        P0_never_attacks=all(all(s['teams'][0]['input'][k]==0 for k in ['b0','b1','b2','b3'])for s in states if s['state']==8),
        substantial_pairs=pairs>=len(tracks[0])//6-8,observed_states_match=not diff,
        no_state_replacement=not plan['actor_device_or_outcome_writes']and original['VM_calls']==original['process_writes']==0 and not original['injection'])
    rows=[dict(condition=k,native=nk[k],original=ok[k],paired=not diff)for k in nk];completed=sum(all(row[k]for k in ['native','original','paired'])for row in rows)
    files=[p for folder in [a.producer,a.gpu,a.recording,a.original]for p in folder.rglob('*')if p.is_file()]
    result=dict(passed=all(checks.values())and completed==len(rows),scope=__doc__,completed=completed,total=len(rows),percentage=100*completed/len(rows),checks=checks,rows=rows,
        paired_samples=pairs,mismatches=diff,native_witness=nw,original_witness=ow,sources=sources,manifest_sha256=plan['manifest_sha256'],
        producer=str(a.producer),gpu=str(a.gpu),recording=str(a.recording),original=str(a.original),original_report_sha256=sha(a.original/'report.json'),original_samples_sha256=sha(a.original/'samples.jsonl'),verifier_sha256=sha(Path(__file__)),
        inventory=dict(files=len(files),bytes=sum(p.stat().st_size for p in files),full_resource_copies=0),same_Present=False,pixels=False,whole_character_complete=False,normal_numbers_changed=False,
        limits=['Only the listed plate lifecycle and counter conditions; no claim for all Futo skills, occult expenditure or team interruptions.','Polling is sampled. Actor identifiers are compared only within their own process for eviction; cross-process pairs use ordered motion/take.'])
    a.output.write_bytes((json.dumps(result,indent=2)+'\n').encode());print(json.dumps({k:result[k]for k in ['passed','completed','total','paired_samples','mismatches']}));return 0 if result['passed']else 1


if __name__=='__main__':raise SystemExit(main())
