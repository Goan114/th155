"""Qualify actual periodic portal firing and the owner-damage stop latch."""
import argparse,hashlib,json
from pathlib import Path
from actor_sprites import GameResources
from closure import Closure
from compare_script_state_array import read_array
from compare_script_state_watch import number
from qualify_native_doremy_mukon import read,sha


def damage(motion):
 return 1 if 200<=motion<=202 or motion in [130,131]else 2 if 203<=motion<=399 else 0


def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['game','assets','producer','recording','gpu','native','original','output']:p.add_argument('--'+name,type=Path,required=True)
 a=p.parse_args();r=a.original;q=read(r/'qualification.json');ar=read(r/'full-array.json');audit=read(r/'full-audit.json')
 for report in [q,ar,audit]:
  for name,h in report.get('references',report.get('input_sha256',{})).items():assert sha(Path(name))==h,name
 build=next(Path(name)for name in q['references']if Path(name).name=='instrumentation-build.json')
 data=read_array(a.native/'audit.txt',False);children={c:v for(c,s,k,i),v in data['children'].items()if(s,k,i)==(1,0,1)};counts=sorted(children)
 fields=ar['child_fields'];value=lambda c,name:number(children[c][fields.index(name)])
 stopped=next(c for c in counts if value(c,'flag5.damage'));last=counts[-1]
 actors={int(w[1]):dict(life=int(w[6]),motion=int(w[12]))for line in(a.native/'behavior.txt').read_text('ascii').splitlines()if(w:=line.split())[4:6]==['1','0']}
 hurt=next(c for c in sorted(actors)if c>1 and actors[c]['life']<actors[c-1]['life']and damage(actors[c]['motion']))
 recovered=next(c for c in sorted(actors)if c>hurt and not damage(actors[c]['motion']))
 events=read(a.producer/'events.json');states=read(a.producer/'states.json');first=next(s for s in states if s['scene']=='battle');offset=first['frame']-first['count']
 seen=set();births=[];pairs=0;diff=[]
 for e in events:
  c=e['frame']-offset
  if 'doremy'not in e or c not in children:continue
  d=e['doremy'];new={s['id']for s in d['shots']}-seen;seen.update(new)
  if new:births.append(dict(count=c,new_shots=len(new),age=value(c,'count'),timer=value(c,'flag3')))
  if len(d['holes'])==1:
   h=d['holes'][0]
   for field,key in [('flag5.damage','stopped'),('count','age'),('flag3','timer'),('flag5.shotRot','angle'),('flag1','scale'),('flag5.shotRotSpeed','rotation')]:
    pairs+=1
    if h[key]!=value(c,field):diff.append(dict(count=c,field=field))
  pairs+=2
  if d['owner']['life']!=actors[c]['life']or d['owner']['damage']!=damage(actors[c]['motion']):diff.append(dict(count=c,field='owner_life_or_IsDamage'))
 live=read(a.producer/'report.json');record=read(a.recording/'report.json');gpu=read(a.gpu/'report.json');plan=read(a.recording/'plan.json')
 resources=GameResources(a.game);manifest=read(a.assets/'manifest.json');sources={};closures={}
 for path in ['data/actor/doremy_shot.nut','data/actor/doremy.nut','data/actor/script/player_check.nut']:
  raw=resources.read(path)
  h=hashlib.sha256(raw).hexdigest();prepared=[name for name,v in manifest.items()if v==h];assert prepared and all((a.assets/name).read_bytes()==raw for name in prepared)
  sources[path]=dict(sha256=h,prepared=prepared);closures[path]=Closure(raw)
 script=closures['data/actor/doremy_shot.nut'];shot=script.functions[174];update=script.functions[186];check=closures['data/actor/script/player_check.nut'].functions[3]
 assert shot[0]==b'Occult_Mukon'and shot[2][2:5]==[(2509,2,4,0,0),(4,2,5,0,0),(2,6,255,3,3)]
 assert update[1][13:17]==[b'damage',b'team',b'current',b'IsDamage']and update[2][85:88]==[(13,1,2,0,0),(1,26,3,0,0),(1,13,255,2,3)]
 assert update[2][89:99]==[(3,9,1,0,0),(25,2,2,0,0),(2,40,1,1,2),(6,43,1,1,0),(0,9,2,0,0),(3,2,3,0,0),(3,21,2,2,0),(1,2,3,0,0),(3,15,2,2,0),(2,10,1,0,0)]
 assert check[0]==b'IsDamage'and check[1]==[b'motion']and (203,2,2,0,0)in check[2]and (399,2,3,0,0)in check[2]
 checks=dict(full_original_comparisons=q['passed']and ar['passed']and audit['passed'],selected_characters=q['masters']==['marisa','doremy'],
  complete_hole_fields=ar['member']=='back_hole'and fields[6:]==['flag5.damage','count','flag3','flag5.shotRot','flag1','flag5.shotRotSpeed'],
  array_inputs_bound=ar['input_sha256']=={str(f):sha(f)for f in [a.native/'audit.txt',r/'retail-replay-state.tsv',build]},
  live_and_frozen_pass=live['passed']and record['passed']and gpu['passed'],frozen_inputs_and_observations=all((a.producer/f).read_bytes()==(d/f).read_bytes()for d in [a.recording,a.gpu]for f in ['physical.bin','states.json','events.json']),
  live_fields_match_replay=pairs>0 and not diff,real_recording_bound=record['recording']['sha256']==sha(a.recording/'recorded.rep')==q['replay_sha256'],
  ordinary_physical_values=not plan['actor_device_or_outcome_writes']and plan['keyboard_and_physical_pad'],current_resources=plan['manifest_sha256']==q['resource_manifest_sha256']==sha(a.assets/'manifest.json'))
 conditions=dict(periodic_projectile_firing=bool(births)and all(b['count']<=stopped and b['age']%3==1 and b['timer']>=25 for b in births)and all(not value(c,'flag5.damage')for c in counts if c<stopped),
  owner_hit_latches_stop=stopped==hurt+1 and last-recovered>=240 and all(value(c,'flag5.damage')and children[c][0]for c in range(stopped,last+1))and
   all(value(c,'flag5.shotRot')==value(stopped,'flag5.shotRot')for c in range(stopped,last+1))and -90<value(stopped,'flag5.shotRot')<90 and value(last,'count')-value(stopped,'count')>=300)
 valid=all(checks.values());items=[dict(id=name,passed=valid and result)for name,result in conditions.items()]
 refs=[r/'qualification.json',r/'full-array.json',r/'full-audit.json',a.producer/'report.json',a.recording/'report.json',a.gpu/'report.json',a.producer/'events.json',a.producer/'states.json',a.recording/'recorded.rep',a.recording/'plan.json']
 files={f.resolve()for d in [a.producer,a.recording,a.gpu,a.native,r,Path(read(a.native/'report.json')['command'][0]).parent]for f in d.rglob('*')if f.is_file()}
 result=dict(scope=__doc__,passed=valid and all(conditions.values()),completed=sum(i['passed']for i in items),total=2,percentage=50*sum(i['passed']for i in items),items=items,checks=checks,
  hole_creation_count=counts[0],owner_hit_count=hurt,owner_damage=actors[hurt-1]['life']-actors[hurt]['life'],owner_recovered_count=recovered,first_stop_count=stopped,stop_angle=value(stopped,'flag5.shotRot'),
  observed_after_stop_updates=last-stopped,observed_after_recovery_updates=last-recovered,projectile_birth_events=births,observed_new_projectiles=sum(b['new_shots']for b in births),
  exact_original_child_records=ar['child_rows'],live_field_pairs=pairs,live_mismatches=diff[:8],sources=sources,references={str(f):sha(f)for f in refs},verifier_sha256=sha(Path(__file__)),
  inventory=dict(files=len(files),bytes=sum(f.stat().st_size for f in files),full_resource_copies=0),game_fix_candidates=0,whole_character_complete=False,pixels=False,
  limits=['Actual projectile births are native/GPU observations; original emitter fields, actor/team states and poses are directly paired, not every emitted projectile instance.',
   'This selected owner hit occurs off the firing remainder. A stop-flag write can still be followed by firing in the same update if the remaining source conditions hold.',
   'No claim that existing projectiles disappear on owner damage; the laser can cancel them independently.',
   'Portal linking, other charge tiers under damage, partner changes, round reset and complete scene teardown remain separate paths.'])
 a.output.write_text(json.dumps(result,indent=2)+'\n','utf8');print(json.dumps({k:result[k]for k in ['passed','completed','total','owner_hit_count','first_stop_count','owner_damage','observed_new_projectiles']}));return 0 if result['passed']else 1


if __name__=='__main__':raise SystemExit(main())
