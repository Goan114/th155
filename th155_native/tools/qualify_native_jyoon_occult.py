"""Qualify actual Shion occult entry, active teleport and shot-down return."""
import argparse,hashlib,json,struct
from pathlib import Path
from actor_sprites import GameResources
from closure import Closure
from compare_script_state_child import children,poses
from compare_script_state_watch import watched,number


def read(p):return json.loads(p.read_text('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def bits(v):return struct.unpack('<I',struct.pack('<f',float(v)))[0]


def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['game','assets','fixture','producer','recording','gpu','native','original','output']:p.add_argument('--'+n,type=Path,required=True)
 p.add_argument('--air-swap',action='store_true',help='Qualify air entry and a later actually airborne teleport; no child damage case required.')
 a=p.parse_args();q=read(a.original/'qualification.json');watch=read(a.original/'full-watch.json');child=read(a.original/'full-child.json')
 for report in[q,watch,child]:
  for f,h in report.get('references',report.get('input_sha256',{})).items():assert sha(Path(f))==h,f
 w,wu,_=watched(a.native/'audit.txt',False);c,cu,_=children(a.native/'audit.txt',['life','count'],False);po,pu,_=poses(a.native/'audit.txt',False)
 count_values=sorted(k[0]for k,v in po.items()if k[1:]==(1,0));active=lambda n:number(w[(n,1,0,'shion_act')]);life=lambda n:number(c[(n,1,0)][2]);pose=lambda n:po[(n,1,0)]
 entries=[n for n in count_values if n>1 and pose(n)[1]==5300 and pose(n-1)[1]!=5300]
 swap=next(n for n in count_values if pose(n)[1]==5310)
 hurt=damage=None
 if not a.air_swap:
  hurt=next(n for n in count_values if n>1 and life(n)<0<life(n-1));damage=next(n for n in count_values if n>hurt and pose(n)[1]==5100)
 returned=next(n for n in count_values if n>(swap if a.air_swap else damage)and pose(n)[1]==5000 and not active(n));last=count_values[-1]
 owner={int(v[1]):v for line in(a.native/'behavior.txt').read_text('ascii').splitlines()if(v:=line.split())[4:6]==['1','0']}
 team_fields=q['team_fields'];teams={}
 for line in(a.native/'teams.txt').read_text('ascii').splitlines():
  v=line.split()
  if v[4]=='1':teams[int(v[1])]={name:float(x[2:])if x.startswith('f:')else int(x[2:])for name,x in zip(team_fields,v[5:])}
 events=read(a.producer/'events.json');states=read(a.producer/'states.json');first=next(s for s in states if s['scene']=='battle');offset=first['frame']-first['count'];bridge=set();pairs=0;diff=[]
 for e in events:
  if 'jyoon'not in e:continue
  n=e['frame']-offset
  if(n,1,0)not in po:continue
  j=e['jyoon'];v=j['child'];bridge.add(n)
  expected=dict(active=active(n),banned=number(w[(n,1,0,'shion_ban')]),owner_motion=int(owner[n][12]))
  for name,value in expected.items():
   pairs+=1
   if j[name]!=value:diff.append(dict(count=n,field=name))
  if v:
   for name,value in zip(['motion','take','key','life','count'],list(pose(n)[1:4])+[life(n),number(c[(n,1,0)][3])]):
    pairs+=1
    if v[name]!=value:diff.append(dict(count=n,field='child.'+name))
 live=read(a.producer/'report.json');record=read(a.recording/'report.json');gpu=read(a.gpu/'report.json');plan=read(a.recording/'plan.json');fixture=read(a.fixture/'report.json');retail_plan=read(a.original/'plan.json');retail=read(a.original/'reference/report.json')
 original_bindings={str(f):sha(f)for f in[a.native/'audit.txt',a.original/'retail-replay-state.tsv']}
 resources=GameResources(a.game);manifest=read(a.assets/'manifest.json');sources={}
 for path in['data/actor/jyoon.nut','data/actor/jyoon_base.nut','data/actor/shion_option.nut','data/script/name.nut']:
  raw=resources.read(path);digest=hashlib.sha256(raw).hexdigest();names=[n for n,h in manifest.items()if h==digest];assert names and all((a.assets/n).read_bytes()==raw for n in names)
  sources[path]=dict(sha256=digest,prepared=names)
 script=Closure(resources.read('data/actor/shion_option.nut'))
 for index,name in[(69,b'Shion_Occult'),(76,b'Shion_OccultChange'),(28,b'Shion_Damage')]:assert script.functions[index][0]==name
 assert script.functions[69][2][2:4]==[(5300,2,4,0,0),(0,2,5,0,0)]and script.functions[69][2][7]==(100,2,3,0,0)
 assert script.functions[72][1][:5]==[b'life',b'team',b'op_stop',b'op_stop_max',b'Shion_Damage']and script.functions[72][2][15:18]==[(4,8,1,0,2),(60,2,3,0,0),(1,6,255,2,2)]
 checks=dict(complete_original_comparisons=q['passed']and watch['passed']and child['passed'],selected_characters=q['masters']==['marisa','jyoon'],
  exact_watch_inputs=watch['input_sha256']==original_bindings,all_motion_child=child['descriptor']==dict(owner_motion=-1,member='shion',fields=['life','count']),
  complete_child_pose=child['present_rows']==child['present_pose_rows']==q['track_frames'][0]and child['pose_mismatches']==0,
  unchanged_ordinary_live_flow=all(r['passed']for r in[live,record,gpu])and not plan['actor_device_or_outcome_writes'],
  frozen_inputs_and_observations=all((a.producer/f).read_bytes()==(d/f).read_bytes()for d in[a.recording,a.gpu]for f in['physical.bin','states.json','events.json']),
  actual_saved_replay=record['recording']['sha256']==sha(a.recording/'recorded.rep')==q['replay_sha256'],
  private_unlock_only=fixture['passed']and fixture['changed_leaves']==[dict(path='character.jyoon',before='absent',after=1)]and plan['fixture_sha256']==fixture['fixture_sha256'],
  same_private_fixture=retail_plan['fixture_sha256']==plan['fixture_sha256']=={n:sha(a.fixture/'profile'/n)for n in['system.dat','score.dat']}and all(retail['initial_files'][n]==h for n,h in plan['fixture_sha256'].items()),
  source_and_resource_pins=plan['manifest_sha256']==q['resource_manifest_sha256']==sha(a.assets/'manifest.json'),
  complete_live_bridges=not diff and not wu and not cu and not pu and all(n in bridge for n in entries+[n for n in[swap,hurt,damage,returned]if n is not None]))
 teleport=active(swap-1)and active(swap)and life(swap)==100 and int(owner[swap][12])==2502 and tuple(bits(x)for x in owner[swap][7:9])==pose(swap-1)[4:6]and tuple(bits(x)for x in owner[swap-1][7:9])==pose(swap)[4:6]and teams[swap-1]['mp']-teams[swap]['mp']==200
 if a.air_swap:
  source=Closure(resources.read('data/actor/jyoon.nut'));assert source.functions[285][0]==b'Okult_Air_Init'and source.functions[285][2][11]==(2501,2,4,0,0)
  checks['unharmed_air_return']=last-returned>=180 and all(life(n)==100 and pose(n)[1]!=5100 for n in range(entries[0],last+1))and all(teams[n]['life']==9999 for n in count_values)and pose(last)[1]==5000 and not active(last)
  conditions=dict(air_occult_entry=len(entries)==1 and active(entries[0])and life(entries[0])==100 and int(owner[entries[0]][12])==2501 and abs(float(owner[entries[0]][8])-360)>4 and teams[entries[0]-1]['mp']-teams[entries[0]]['mp']==200,
   actually_airborne_active_teleport=teleport and abs(float(owner[swap-1][8])-360)>4 and pose(swap)[5]!=bits(360))
  limits=['Selected air entry and actually airborne active teleport after a natural return to the center and second ascent; not an early cancel from the air entry hold.',
   'Ground exits, offscreen paths, role changes, emitted projectile identities and full destruction/reference counts are separate evidence.']
 else:
  conditions=dict(ordinary_occult_entry=len(entries)==2 and all(active(n)and life(n)==100 and int(owner[n][12])==2500 and teams[n-1]['mp']-teams[n]['mp']==200 for n in entries),active_occult_teleport=teleport,
   child_depletion_damage_return=damage==hurt+1 and pose(hurt)[1]==5300 and all(life(n)<0 and active(n)and pose(n)[1]==5100 for n in range(damage,returned))and last-returned>=180 and all(pose(n)[1]==5000 and not active(n)and life(n)==life(hurt)for n in range(returned,last+1)))
  limits=['Selected ground entry, active teleport and child shot-down return only; natural timeout, offscreen exit, owner-only damage, air variants and role changes require separate evidence.',
   'The owner is hit in the same event; the source checks child life<=0 first, so this is not credited as an isolated owner-hurt exit.']
 limits.append('Child presence/pose and life/count are directly paired; this does not establish every emitted projectile, persistent native identity or destructor/refcount behavior.')
 valid=all(checks.values());items=[dict(id=n,passed=valid and v)for n,v in conditions.items()]
 refs=[a.original/'qualification.json',a.original/'full-watch.json',a.original/'full-child.json',a.producer/'report.json',a.producer/'events.json',a.producer/'states.json',a.recording/'report.json',a.recording/'plan.json',a.recording/'recorded.rep',a.gpu/'report.json',a.fixture/'report.json']
 files={f.resolve()for d in[a.producer,a.recording,a.gpu,a.native,a.original,a.fixture]for f in d.rglob('*')if f.is_file()}
 result=dict(scope='Qualify air entry and actually airborne active teleport.'if a.air_swap else __doc__,passed=valid and all(conditions.values()),completed=sum(i['passed']for i in items),total=len(items),percentage=100*sum(i['passed']for i in items)/len(items),items=items,checks=checks,
  entry_counts=entries,teleport_count=swap,damage_count=hurt,first_damage_state_count=damage,return_count=returned,child_life_after_hit=life(hurt)if hurt is not None else None,observed_after_return_updates=last-returned,
  original_child_present_records=child['present_rows'],original_exact_watch_values=watch['paired_values'],live_replay_pairs=pairs,live_mismatches=diff[:8],sources=sources,references={str(f):sha(f)for f in refs},verifier_sha256=sha(Path(__file__)),
  game_fix_candidates=0,inventory=dict(files=len(files),bytes=sum(f.stat().st_size for f in files),full_resource_copies=0),whole_character_complete=False,pixels=False,
  limits=limits)
 a.output.write_text(json.dumps(result,indent=2)+'\n','utf8');print(json.dumps({k:result[k]for k in['passed','completed','total','entry_counts','teleport_count','damage_count','return_count']}));return 0 if result['passed']else 1


if __name__=='__main__':raise SystemExit(main())
