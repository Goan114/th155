"""Qualify the supplied Mamizou replay's ordinary-collision protection window.

Original read-only polling plus original PAT/script gates and sparse native state.
No universal forced-damage immunity or removed resource-loss requirement claim.
"""
import argparse,bisect,csv,hashlib,json,re
from pathlib import Path
from actor_sprites import GameResources
from pat_timing import Reader
from closure import Closure
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text('utf8'))
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['native','original','replay','output']:p.add_argument('--'+n,type=lambda v:Path(v).resolve(),required=True)
 a=p.parse_args();native=read(a.native/'report.json');original=read(a.original/'reference/report.json');plan=read(a.original/'plan.json')
 samples=[json.loads(l)for l in(a.original/'reference/samples.jsonl').read_text('utf8').splitlines()];rows=list(csv.DictReader((a.native/'mamizou.tsv').open(),delimiter='\t'));times=[int(r['count'])for r in rows];assert times==sorted(times)
 casts=[]
 for i,r in enumerate(rows):
  if r['motion']=='4000'and(i==0 or rows[i-1]['motion']!='4000'):casts.append(dict(start=int(r['count']),takes=[],native_damage_states=[]))
  if r['motion']=='4000':casts[-1]['takes'].append(int(r['take']));casts[-1]['native_damage_states'].append(int(r['damage']))
 protected=[];mismatches=[];observed_casts={};outside_damage=0;last_life=None
 for s in samples:
  t=s['teams'][0]
  if last_life is not None and t['life']<last_life and t['motion']!=4000:outside_damage+=1
  last_life=t['life'];count=s['count']
  if t['role']!='master'or t['motion']!=4000:continue
  at=bisect.bisect_right(times,count)-1
  if at<0:continue
  n=rows[at]
  for field,key in [('motion','motion'),('take','take'),('raccoon','stock'),('revive','revive'),('event_getAttack_nonnull','bound')]:
   expected=bool(int(n[key]))if field=='event_getAttack_nonnull'else int(n[key])
   if t[field]!=expected:mismatches.append(dict(count=count,field=field,original=t[field],native=expected))
  cast=next((c for c in reversed(casts)if c['start']<=count),None)
  if cast:observed_casts.setdefault(cast['start'],[]).append(s)
  if t['event_getAttack_nonnull']:protected.append(s)
 resources=GameResources(Path(r'D:\Touhou-project\Game\th155-1.21b'));pat=resources.read('data/actor/mamizou/mamizou.pat');takes=Reader(pat).parse()[4000]
 contact=resources.read('data/actor/script/actor_collision.nut');contact_name,contact_literals,contact_ops=Closure(contact).functions[6]
 key_summary=[dict(take=i,key_count=len(t.keys),hurt_counts=sorted({len(k.boxes[1])for k in t.keys}),flags=[hex(f)for f in sorted({k.flags[0]for k in t.keys})])for i,t in enumerate(takes)]
 native_end=re.findall(r'^REPLAY_END \d+ (\d+) ',(a.native/'stderr.txt').read_text('cp932','replace'),re.M)
 checks=dict(original_collision_flag_contract=contact_name==b'CalcContactTestHit'and [contact_ops[i][0]for i in[81,98,115]]==[65536,32768,8192],native_complete=native['passed'],original_complete=original['passed']and original['returned_browser_or_title'],same_replay=sha(a.replay)==native['replay_sha256']==plan['replay_sha256']==original['initial_files']['replay/phase1.rep'],original_tuple=all(original['initial_files'][n]==pin for n,pin in plan['original_files'].items()),
  actual_five_casts=len(casts)==5 and len(observed_casts)==5,original_natural_protection=bool(protected)and all(s['teams'][0]['hurt']==0 and s['teams'][0]['take']in[3,4,5]for s in protected),
  original_protected_life_constant=all(len({s['teams'][0]['life']for s in values if s['teams'][0]['event_getAttack_nonnull']})==1 for values in observed_casts.values()),original_positive_damage_control=outside_damage>0,
  native_selected_state_matches=not mismatches,native_no_damage_during_spells=all(not any(c['native_damage_states'])for c in casts),
  original_take1_2_collision_invulnerability=all(k.flags[0]&0x1a000==0x1a000 for t in takes[1:3]for k in t.keys),original_take3_5_without_hurt=all(not k.boxes[1]for t in takes[3:6]for k in t.keys),startup_and_recovery_have_hurt=all(any(k.boxes[1]for k in takes[i].keys)for i in [0,6,7]),
  protected_stock_retained=all(len({s['teams'][0]['raccoon']for s in values if s['teams'][0]['event_getAttack_nonnull']})==1 for values in observed_casts.values()),
  read_only_original=original['VM_calls']==original['process_writes']==0 and not original['injection'],worker_restored=read(a.native/'worker-restored.json')['all_private_files_restored']and read(a.original/'worker-restored.json')['all_private_files_restored'],user_file_unchanged=sha(a.replay)==native['replay_sha256'])
 episodes=[]
 for c in casts:
  observed=observed_casts.get(c['start'],[]);armed=[s for s in observed if s['teams'][0]['event_getAttack_nonnull']]
  episodes.append(dict(start=c['start'],native_takes=c['takes'],original_samples=len(observed),protected_samples=len(armed),protected_count_range=[min(s['count']for s in armed),max(s['count']for s in armed)]if armed else None,protected_life=sorted({s['teams'][0]['life']for s in armed}),protected_stock=sorted({s['teams'][0]['raccoon']for s in armed}),hurt_counts=sorted({s['teams'][0]['hurt']for s in armed})))
 report=dict(passed=all(checks.values()),completed=sum([checks['same_replay'],checks['native_complete'],all(checks.values())]),total=3,scope=__doc__,checks=checks,replay_sha256=sha(a.replay),metadata=native['metadata'],track_frames=native['track_frames'],native_terminal_counts=native_end,original_maxcount=original['maxcount'],original_samples=len(samples),protected_samples=len(protected),outside_damage_transitions=outside_damage,selected_state_mismatches=len(mismatches),first_mismatches=mismatches[:10],episodes=episodes,PAT_takes=key_summary,original_PAT_sha256=hashlib.sha256(pat).hexdigest(),original_collision_source_sha256=hashlib.sha256(contact).hexdigest(),
  conclusion='The big transformed phase is protected from ordinary collision attacks: no hurt shapes in takes3-5; startup transition takes1-2 carry the original object/normal/grab rejection flags. Startup take0 and recovery takes6-7 have hurt shapes. This is not a proof against every scripted forced-damage route.',
  removed_requirement_restored=False,production_game_code_changed=False,same_Present=False,pixels=False,original_polling='External stable snapshots2ms apart; asynchronous and incomplete frame sampling.',
  proofs={str(f.relative_to(ROOT)).replace('\\','/'):sha(f)for f in [a.native/'report.json',a.native/'mamizou.tsv',a.original/'plan.json',a.original/'reference/report.json',a.original/'reference/samples.jsonl',a.native/'worker-restored.json',a.original/'worker-restored.json']},verifier_sha256=sha(Path(__file__)))
 a.output.write_bytes((json.dumps(report,indent=2)+'\n').encode());print(json.dumps({k:report[k]for k in ['passed','checks','episodes','protected_samples','selected_state_mismatches']}));return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
