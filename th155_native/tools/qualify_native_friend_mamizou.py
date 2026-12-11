"""Qualify the supplied Mamizou/Tenshi CPU replay and sampled original fields.

External original polling is not same-Present or all-frame/all-field acceptance.
No natural callback firing is inferred from a protected whiff.
"""
import argparse,bisect,csv,hashlib,json,struct
from pathlib import Path
from native_team_resource_trace import DETAIL_FIELDS
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text('utf8'))
def floatword(v):return struct.pack('<f',float(v))

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['native','original','output']:p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();n=read(a.native/'report.json');o=read(a.original/'reference/report.json');plan=read(a.original/'plan.json')
 samples=[json.loads(x)for x in(a.original/'reference/samples.jsonl').read_text().splitlines()]
 actors={};teams={};diff=[];counts=dict(actor_rows=0,team_values=0,mamizou_states=0,armed_samples=0)
 for line in(a.native/'behavior.txt').read_text().splitlines():
  r=line.split();key=tuple(map(int,[r[1],r[4],r[5]]));assert key not in actors
  actors[key]=dict(life=int(r[6]),x=float(r[7]),y=float(r[8]),motion=int(r[12]),take=int(r[13]))
 for line in(a.native/'teams.txt').read_text().splitlines():
  r=line.split();key=(int(r[1]),int(r[4]));assert key not in teams
  teams[key]={name:(value[0],bool(int(value[2:]))if value[0]=='b'else float(value[2:])if value[0]=='f'else int(value[2:]))for name,value in zip(DETAIL_FIELDS,r[5:])}
 mami=list(csv.DictReader((a.native/'mamizou.tsv').open(),delimiter='\t'));times=[int(r['count'])for r in mami];assert times==sorted(times)
 def mismatch(count,side,field,left,right):
  if len(diff)<12:diff.append(dict(count=count,side=side,field=field,original=left,native=right))
 mismatches=0
 for s in samples:
  count=s['count']
  for side,t in enumerate(s['teams']):
   key=(count,side,0 if t['role']=='master'else 1);expected=actors.get(key)
   if expected is None:mismatch(count,side,'missing_actor',key,None);mismatches+=1;continue
   counts['actor_rows']+=1
   for field in ['life','x','y','motion','take']:
    same=floatword(t[field])==floatword(expected[field])if field in ['x','y']else t[field]==expected[field]
    if not same:mismatch(count,side,field,t[field],expected[field]);mismatches+=1
   resources=teams[(count,side)]
   for field,(kind,value)in resources.items():
    original=t['team_resources'][field];typecode={'i':0x05000002,'f':0x05000004,'b':0x01000008}[kind]
    same=t['team_resource_types'][field]==typecode and(floatword(original)==floatword(value)if kind=='f'else original==value)
    counts['team_values']+=1
    if not same:mismatch(count,side,'team.'+field,original,value);mismatches+=1
   if side==0 and t['role']=='master':
    at=bisect.bisect_right(times,count)-1
    if at>=0:
     row=mami[at];counts['mamizou_states']+=1
     for field,key in [('raccoon','stock'),('revive','revive')]:
      if t[field]!=int(row[key]):mismatch(count,side,field,t[field],int(row[key]));mismatches+=1
    if t['motion']==4000 and t.get('event_getAttack_nonnull'):
     counts['armed_samples']+=1
     if t['hurt']!=0 or t['raccoon']!=4 or t['take']not in [3,4,5]:
      mismatch(count,side,'protected_window',t,None);mismatches+=1
 native_casts=[];last=None
 for row in mami:
  if int(row['motion'])==4000 and last!=4000:native_casts.append(int(row['count']))
  last=int(row['motion'])
 original_casts=[];last=None
 for s in samples:
  motion=s['teams'][0]['motion']
  if motion==4000 and last!=4000:original_casts.append(s['count'])
  last=motion
 checks=dict(native_complete=n['passed'],original_complete=o['passed']and o['returned_browser_or_title']and o['maxcount']==10780,
  expected_roster=n['metadata']['master_name']==['mamizou','tenshi']and n['metadata']['slave_name']==['udonge','futo']and n['metadata']['spell']==[0,0],
  replay_bound=n['replay_sha256']==plan['replay_sha256']==o['initial_files']['replay/phase1.rep']=='4dbe41e41fabb2b3d8320b7d9a17a37b91b44aa0a245022ed0b18e957b8e6d67',
  original_tuple=all(o['initial_files'][f]==pin for f,pin in plan['original_files'].items()),
  profiles_equal=n['fixture_sha256']==plan['fixture_sha256']and all(o['initial_files'][f]==pin for f,pin in plan['fixture_sha256'].items()),
  external_observer_bound=o['observer_sha256']==sha(a.original/'frozen-tools/observe_retail_spellA_replay.py')==plan['frozen_tools']['observe_retail_spellA_replay.py'],
  original_read_only=o['VM_calls']==o['process_writes']==0 and not o['injection'],
  selected_fields_match=counts['actor_rows']>0 and mismatches==0,
  three_actual_casts=len(native_casts)==len(original_casts)==3,
  protected_window_observed=counts['armed_samples']>30,
  no_native_drop=not n['mamizou_trace']['stock_drops'],
  workers_restored=all(read(f/'worker-restored.json')['all_private_files_restored']for f in [a.native,a.original]))
 report=dict(passed=all(checks.values()),scope=__doc__,checks=checks,completed=3 if all(checks.values())else 2,total=3,
  counts=counts,mismatches=mismatches,first_mismatches=diff,native_cast_counts=native_casts,original_first_sample_cast_counts=original_casts,
  conclusion='Three protected first-card casts with stock4; no natural resource-loss callback witness. Keep ordinary-attack trials off the critical path; preserve diagnostic handler implementation and await genuinely new evidence.',
  callback_branch_accepted=False,whole_character_complete=False,production_code_changed=False,
  limits=['Original samples are external read-only asynchronous polling, including every observed SpellA frame and one count phase per6 updates; not every frame or same-Present.','Compare current actor life/position/motion/take, nineteen typed team fields and Mamizou stock/revival at captured counts only.','No original IsDamage method is called, no pixel/GPU comparison and no claim that all scripted forced damage is impossible.'],
  proofs={str(f.resolve().relative_to(ROOT)).replace('\\','/'):sha(f)for f in [a.native/'report.json',a.native/'behavior.txt',a.native/'teams.txt',a.native/'mamizou.tsv',a.original/'plan.json',a.original/'reference/report.json',a.original/'reference/samples.jsonl']},verifier_sha256=sha(Path(__file__)))
 a.output.write_bytes((json.dumps(report,indent=2)+'\n').encode());print(json.dumps({k:report[k]for k in ['passed','checks','counts','mismatches','first_mismatches','native_cast_counts','original_first_sample_cast_counts']}));return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
