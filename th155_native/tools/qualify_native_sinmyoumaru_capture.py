"""Qualify one ordinary hammer-hit/latch/body-capture sequence, not protected SpellA."""
import argparse,hashlib,json
from pathlib import Path
from actor_sprites import GameResources
from closure import Closure
from compare_script_state_child import children

def read(p):return json.loads(p.read_text('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['game','assets','producer','recording','gpu','native','original','output']:p.add_argument('--'+name,type=Path,required=True)
 a=p.parse_args();q=read(a.original/'qualification.json');child=read(a.original/'full-child.json');digest=read(a.original/'full-audit.json');live=read(a.producer/'report.json');record=read(a.recording/'report.json');gpu=read(a.gpu/'report.json')
 assert q['passed']and child['passed']and digest['passed']
 for report in [q,child,digest]:
  for name,h in report.get('references',report.get('input_sha256',{})).items():assert sha(Path(name))==h,name
 fields=child['descriptor']['fields'];assert child['descriptor']==dict(owner_motion=4900,member='flag2',fields=['flag2','hitResult','life'])
 native,_,_=children(a.native/'audit.txt',fields,False);active={k:r for k,r in native.items()if k[1:]==(1,0)and r[1]}
 hit=min(k[0]for k,r in active.items()if r[3][1]&1);latch=min(k[0]for k,r in active.items()if r[2]==(0x01000008,1))
 motions={}
 for line in(a.original/'retail-replay-state.tsv').read_text('ascii').splitlines():
  c=line.split()
  if c[:1]==['STATE']:motions[(int(c[2]),int(c[5]),int(c[6]))]=int(c[13])
 capture=min(c for c,s,r in motions if (s,r)==(0,0)and c>=latch and motions[(c,s,r)]==304)
 events=read(a.producer/'events.json');states=read(a.producer/'states.json');first=next(r for r in states if r['scene']=='battle');offset=first['frame']-first['count'];last=max(k[0]for k in native);paired=0;diff=[]
 for event in events:
  c=event['frame']-offset
  if 'sinmyoumaru'not in event or not 0<c<=last:continue
  h=event['sinmyoumaru']['hammer'];row=native[(c,1,0)];paired+=1
  if bool(h)!=bool(row[1])or(h and (int(h['latched'])!=row[2][1]or h['hit']!=row[3][1])):diff.append(c)
 resources=GameResources(a.game);manifest=read(a.assets/'manifest.json');sources={}
 for path in ['data/actor/sinmyoumaru.nut','data/actor/sinmyoumaru_shot.nut','data/actor/script/player_input.nut','data/actor/script/player_check.nut']:
  raw=resources.read(path);h=hashlib.sha256(raw).hexdigest();prepared=[n for n,v in manifest.items()if v==h];assert prepared and(a.assets/prepared[0]).read_bytes()==raw;sources[path]=dict(sha256=h,prepared=prepared)
 hero=Closure(resources.read('data/actor/sinmyoumaru.nut'));owner=hero.functions[404];assert owner[1][:4]==[b'flag2',b'target',b'DamageGrab_Common',b'direction']and owner[2][11:13]==[(304,2,3,0,0),(0,2,4,0,0)]
 assert hero.functions[406][0]==b'Spell_Climax_Hit'
 free=Closure(resources.read('data/actor/script/player_check.nut')).functions[1];assert free[0]==b'IsFree'and free[1]==[b'motion']and free[2][2]==(89,2,2,0,0)
 source_words=dict(owner_immediate_lock=owner[2][:39],original_IsFree=free[2])
 checks=dict(live_recording_GPU_passed=live['passed']and record['passed']and gpu['passed'],identical_frozen_physical_input=sha(a.producer/'physical.bin')==sha(a.recording/'physical.bin')==sha(a.gpu/'physical.bin'),
  actual_resource_gate=any(r['scene']=='battle'and r['teams'][1]['sp']>=r['teams'][1]['sp_max2']and r['teams'][1]['op']==2000 and r['teams'][1]['op_stop']==0 for r in states),
  original_full_actor_team_and_scalar_pair=q['passed']and digest['passed'],exact_child_pair=child['passed']and child['active_primitive_values']>0,
  hit_then_latch_then_immediate_body_lock=latch==hit+1 and capture==latch+1,
  original_target_not_free_between_hit_and_lock=all(motions[(c,0,0)]>89 for c in range(hit,capture+1)),
  original_owner_switches_to_hit_scene=motions[(capture,1,0)]==4901,
  live_child_observer_matches_replay=paired>0 and not diff,
  no_protected_callback_claim=not any(e.get('handler')for e in events),
  recorder_covers_sequence=record['recording']['frames'][0]>capture and record['recording']['sha256']==sha(a.recording/'recorded.rep')==q['replay_sha256'],
  no_actor_or_outcome_writes=read(a.recording/'plan.json')['actor_device_or_outcome_writes']is False)
 refs=[a.original/'qualification.json',a.original/'full-child.json',a.original/'full-audit.json',a.producer/'report.json',a.recording/'report.json',a.gpu/'report.json',a.producer/'events.json',a.producer/'states.json']
 result=dict(passed=all(checks.values()),completed=sum(checks.values()),total=len(checks),scope=__doc__,checks=checks,hit_count=hit,latched_count=latch,captured_count=capture,original_target_motion=[motions[(c,0,0)]for c in range(hit,capture+1)],present_child_rows=child['present_rows'],active_primitive_child_values=child['active_primitive_values'],live_child_pairs=paired,live_differences=diff[:8],actor_rows=q['actor_rows'],typed_team_values=q['typed_team_values'],sources=sources,source_words=source_words,references={str(f):sha(f)for f in refs},resource_manifest_sha256=sha(a.assets/'manifest.json'),verifier_sha256=sha(Path(__file__)),game_repair_candidates=0,SpellA_callback_firing_accepted=False,whole_character_complete=False,pixels=False,limits=['Normal target only: no free update between first hit and immediate owner lock in this actual sequence.','Buffered cancels, target changes and other special routes are not universally excluded. Mamizou SpellA callback remains pending.','Child data cover selected parent motion4900/member flag2 and three primitive slots; absent reference is not a native destruction proof.'])
 a.output.write_bytes((json.dumps(result,indent=2)+'\n').encode());print(json.dumps({k:result[k]for k in ['passed','completed','total','hit_count','latched_count','captured_count','active_primitive_child_values']}));return 0 if result['passed']else 1

if __name__=='__main__':raise SystemExit(main())
