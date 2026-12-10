"""Pair natural Mokou self damage, the1HP floor and SP_E recovery with retail."""
import argparse,json
from pathlib import Path
from actor_sprites import GameResources
from closure import Closure
from replay_info import read_tracks
from check_native_story_flow import ROOT,sha,write


def read(p):return json.loads(p.read_text('utf8'))


def health_rows(rows):
    fight=[s for s in rows if s['state']==8];drops=[]
    for left,right in zip(fight,fight[1:]):
        if left['round']==right['round']and right['teams'][1]['life']<left['teams'][1]['life']:drops.append((left,right))
    floor=next((s for s in fight if s['teams'][1]['life']==1),None)
    recovered=next((s for s in fight if floor and s['count']>floor['count']and s['round']==floor['round']and s['teams'][1]['motion']==3040 and s['teams'][1]['life']==s['teams'][1]['regain_life']>1),None)
    return dict(self_damage_and_recoverable_pool=bool(drops)and all(b['teams'][1]['regain_life']==9999 for _,b in drops),
        low_life_floor=bool(floor)and all(s['teams'][1]['life']>=1 for s in fight),
        SP_E_restores_from_pool_same_round=bool(recovered)),floor,recovered,len(drops)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in['game','assets','producer','gpu','recording','original','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();native=read(a.producer/'report.json');gpu=read(a.gpu/'report.json');plan=read(a.producer/'plan.json');export=read(a.recording/'report.json');original=read(a.original/'report.json')
    save_frame=read(a.recording/'plan.json')['recording_save_frame'];states=[s for s in read(a.producer/'states.json')if s['scene']=='battle'and s['frame']<=save_frame]
    offsets={s['frame']-s['count']for s in states};assert len(offsets)==1;offset=offsets.pop();by_count={s['count']:s for s in states}
    retail=[json.loads(l)for l in(a.original/'samples.jsonl').read_text().splitlines()];pairs=0;diff=[]
    for s in retail:
        if s['count']not in by_count:continue
        pairs+=1;n=by_count[s['count']]
        for key in['state','round']:
            if s[key]!=n[key]:diff.append(dict(count=s['count'],field=key,original=s[key],native=n[key]))
        for i in range(2):
            for key in['motion','life','regain_life','enable_regain','sp','x','y']:
                value=s['teams'][i][key]
                if key in['x','y']:value=float(format(value,'.6g'))
                if value!=n['teams'][i][key]:diff.append(dict(count=s['count'],side=i,field=key,original=value,native=n['teams'][i][key]))
    nk,nfloor,nheal,ndrops=health_rows(states);ok,ofloor,oheal,odrops=health_rows(retail)
    r=GameResources(a.game);raw=r.read('data/actor/script/player_game.nut');c=Closure(raw);assert c.functions[4][0]==b'SetSelfDamage'and c.functions[5][0]==b'LifeRecover'
    assert c.functions[4][2][4][:2]==(8,2)and c.functions[4][2][19][:2]==(1,2)
    actor=r.read('data/actor/mokou.nut');mokou=Closure(actor);assert mokou.functions[350][0]==b'SP_E_Init'and b'LifeRecover'in mokou.functions[353][1]
    metadata,tracks=read_tracks((a.recording/'recorded.rep').read_bytes());pins=read(ROOT/'evidence/version.json')['files']
    checks=dict(native_flow=native['passed'],GPU_flow=gpu['passed']and gpu['checks']['frozen_states_exact']and gpu['checks']['frozen_events_exact'],
        native_guard_only=all(s['teams'][0]['input']['b0']==s['teams'][0]['input']['b1']==s['teams'][0]['input']['b2']==s['teams'][0]['input']['b3']==0 for s in states if s['state']==8),
        source_contracts_pinned=sha(a.game/'th155.exe')==pins['th155.exe']['sha256']and raw==(a.assets/'6f86aabe.bin').read_bytes()and actor==(a.assets/'actor-definition-207.bin').read_bytes(),
        original_natural_playback_return=original['passed']and original['returned_browser_or_title'],
        actual_two_track_recording=metadata['master_name']==['mamizou','mokou']and len(tracks)==2 and len(tracks[0])==len(tracks[1])==save_frame-offset,
        original_recording_bound=original['initial_files']['replay/phase1.rep']==sha(a.recording/'recorded.rep')==export['recording']['sha256'],
        inputs_bound=sha(a.producer/'physical.bin')==native['physical_sha256']==gpu['physical_sha256']==export['physical_sha256'],
        plans_bound=sha(a.producer/'plan.json')==native['plan_sha256']and sha(a.gpu/'plan.json')==gpu['plan_sha256'],
        same_current_resources=sha(a.assets/'manifest.json')==plan['manifest_sha256']==read(a.gpu/'plan.json')['manifest_sha256'],
        before_declared_cut=original['maxcount']==len(tracks[0]),sampling_phase=original['sample_count_phase']==(-offset)%6,
        observed_states_match=not diff,substantial_paired_samples=pairs>=len(tracks[0])//6-8,
        no_game_state_replacement=not plan['actor_device_or_outcome_writes']and original['VM_calls']==original['process_writes']==0 and not original['injection'])
    rows=[dict(condition=k,native=nk[k],original=ok[k],paired=not diff)for k in nk];completed=sum(all(v[k]for k in['native','original','paired'])for v in rows)
    result=dict(passed=all(checks.values())and completed==len(rows),scope=__doc__,checks=checks,completed=completed,total=len(rows),percentage=100*completed/len(rows),rows=rows,
        paired_samples=pairs,mismatches=diff,native_damage_transitions=ndrops,original_damage_transitions=odrops,
        native_floor_count=nfloor['count']if nfloor else None,original_floor_count=ofloor['count']if ofloor else None,
        native_recover_count=nheal['count']if nheal else None,original_recover_count=oheal['count']if oheal else None,
        producer=str(a.producer),original=str(a.original),gpu=str(a.gpu),recording=str(a.recording),
        original_report_sha256=sha(a.original/'report.json'),original_samples_sha256=sha(a.original/'samples.jsonl'),verifier_sha256=sha(Path(__file__)),
        coordinate_precision='Six significant digits as emitted by native serializer; not float-bit equality.',
        normal_game_numbers_changed=False,same_Present=False,pixels=False,whole_character_complete=False,
        limits=['Three selected health conditions only; no claim for all Mokou moves, interruptions or occult combinations.','Polling original snapshots is not an every-update or same-Present capture.'])
    write(a.output,result);print(json.dumps({k:result[k]for k in['passed','completed','total','paired_samples','native_floor_count','original_floor_count','native_recover_count','original_recover_count']}))
    return 0 if result['passed']else 1


if __name__=='__main__':raise SystemExit(main())
