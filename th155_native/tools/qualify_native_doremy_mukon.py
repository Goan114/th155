"""Qualify three physical dream-charge conditions against complete original raw-word playback."""
import argparse,hashlib,json
from pathlib import Path
from actor_sprites import GameResources
from closure import Closure
from compare_script_state_watch import watched,number
from compare_script_state_array import read_array


def read(p):return json.loads(p.read_text('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['game','assets','producer','recording','gpu','native','original','output']:p.add_argument('--'+name,type=Path,required=True)
 p.add_argument('--case',choices=['resources','stock','levels'],default='resources');p.add_argument('--array-report',type=Path)
 a=p.parse_args();r=a.original;q=read(r/'qualification.json');watch=read(r/'full-watch.json');audit=read(r/'full-audit.json')
 if a.case in ['stock','levels']and not a.array_report:p.error('--case stock/levels requires --array-report')
 refs=[r/'qualification.json',r/'full-watch.json',r/'full-audit.json']
 for report in [q,watch,audit]:
  for name,h in report.get('references',report.get('input_sha256',{})).items():assert sha(Path(name))==h,name
 words,_,_=watched(a.native/'audit.txt',False)
 scalar=lambda c,name:number(words[(c,1,0,name)])
 counts=sorted(k[0]for k in words if k[1:]==(1,0,'mukon_charge'));charges=[scalar(c,'mukon_charge')for c in counts]
 live=read(a.producer/'report.json');record=read(a.recording/'report.json');gpu=read(a.gpu/'report.json');plan=read(a.recording/'plan.json')
 events=read(a.producer/'events.json');states=read(a.producer/'states.json');first=next(s for s in states if s['scene']=='battle');offset=first['frame']-first['count']
 rows=[e for e in events if 'doremy'in e and 0<e['frame']-offset<=counts[-1]];mismatches=[]
 for e in rows:
  c=e['frame']-offset
  for field,key in [('mukon_charge','charge'),('mukon_se','se')]:
   if scalar(c,field)!=e['doremy'][key]:mismatches.append(dict(count=c,field=field,live=e['doremy'][key],replay=scalar(c,field)))
 saturated=[];spent=[]
 for before,after in zip(rows,rows[1:]):
  x,y=before['doremy'],after['doremy'];c=after['frame']-offset
  new={i['id']for i in y['items']if i['take']==5}-{i['id']for i in x['items']if i['take']==5}
  if x['charge']==y['charge']==100 and new and scalar(c,'mukon_se')==3:saturated.append(dict(count=c,new_pickups=len(new)))
  if x['charge']==100 and y['charge']==75:
   spent.append(dict(count=c,native_first_stock_removed=y['stock']==x['stock'][1:],native_stock_before=len(x['stock']),native_stock_after=len(y['stock'])))
 resources=GameResources(a.game);manifest=read(a.assets/'manifest.json');sources={};closures={}
 for path in ['data/actor/doremy_init.nut','data/actor/doremy_base.nut','data/actor/doremy.nut','data/actor/doremy_shot.nut']:
  raw=resources.read(path);h=hashlib.sha256(raw).hexdigest();prepared=[name for name,pin in manifest.items()if pin==h]
  assert prepared and all((a.assets/name).read_bytes()==raw for name in prepared)
  sources[path]=dict(sha256=h,prepared=prepared);closures[path]=Closure(raw)
 base=closures['data/actor/doremy_base.nut'].functions[1];assert base[0]==b'Mukon_Charge'
 assert base[2][15]==(1,35,2,2,43)and base[2][17:23]==[(2,9,2,0,0),(100,2,3,0,0),(3,29,3,2,2),(2,1,2,0,0),(100,2,3,0,0),(0,13,255,2,3)]
 assert base[2][28:31]==[(25,2,4,0,0),(4,20,3,3,0),(15,29,3,2,3)]
 cast=closures['data/actor/doremy.nut'].functions[233];assert cast[1][7:10]==[b'mukon_charge',b'mukon_stock',b'len']
 assert cast[2][107:110]==[(7,1,2,0,0),(25,2,3,0,0),(3,35,2,2,45)]
 pickup=closures['data/actor/doremy_shot.nut'].functions[45]
 assert pickup[1][:3]==[b'SetMotion',b'owner',b'Mukon_Charge']and pickup[2][2:5]==[(2508,2,3,0,0),(5,2,4,0,0),(1,6,255,2,3)]and pickup[2][8]==(5,2,3,0,0)
 checks=dict(full_original_actor_team_and_scalar_pair=q['passed']and audit['passed'],exact_original_charge_and_sound_timer=watch['passed']and set(watch['fields'])=={'mukon_charge','mukon_se'},
  selected_original_characters=q['masters']==['mamizou','doremy'],live_recording_and_GPU_pass=live['passed']and record['passed']and gpu['passed'],
  frozen_observations_identical=all((a.producer/f).read_bytes()==(folder/f).read_bytes()for folder in [a.recording,a.gpu]for f in ['physical.bin','states.json','events.json']),
  actual_live_fields_match_replay=bool(rows)and not mismatches,real_recorder_is_original_input=record['recording']['sha256']==sha(a.recording/'recorded.rep')==q['replay_sha256'],
  recorder_covers_consumption=bool(spent)and record['recording']['frames']==[counts[-1]]*2 and counts[-1]>spent[-1]['count'],
  ordinary_values_and_physical_devices=not plan['actor_device_or_outcome_writes']and plan['keyboard_and_physical_pad'],
  current_resources=plan['manifest_sha256']==q['resource_manifest_sha256']==sha(a.assets/'manifest.json'))
 conditions=dict(actual_pickup_accumulation=charges[0]==0 and 25 in charges and all((b-a)%5==0 for a,b in zip(charges,charges[1:])if b>a),
  repeated_pickup_at_100=bool(saturated)and max(charges)==100 and min(charges)>=0,
  occult_consumes_25=bool(spent)and all(s['native_first_stock_removed']and s['native_stock_before']==4 and s['native_stock_after']==3 for s in spent))
 stock=None;tiers=None
 if a.case=='levels':
  ar=read(a.array_report);build=next(Path(name)for name in q['references']if Path(name).name=='instrumentation-build.json')
  checks['exact_original_hole_arrays_and_fields']=ar['passed']and ar['member']=='back_hole'and ar['child_fields'][-2:]==['flag1','flag5.shotRotSpeed']
  checks['hole_array_inputs_bound']=ar['input_sha256']=={str(f):sha(f)for f in [a.native/'audit.txt',r/'retail-replay-state.tsv',build]}
  data=read_array(a.native/'audit.txt',False);births={};live_births={};seen=set()
  for(c,s,k,i),value in sorted(data['children'].items()):
   if(s,k)==(1,0):births.setdefault(i,(c,value))
  for e in rows:
   for h in e['doremy']['holes']:
    if h['id']not in seen:seen.add(h['id']);live_births[e['frame']-offset]=h
  checks['five_actual_hole_creations']=len(births)==len(live_births)==5
  hole=closures['data/actor/doremy_shot.nut'].functions[180];assert hole[0]==b'Occult_Hole'
  assert hole[2][21:24]==[(7,4,2,3,8),(1,14,3,3,0),(0,13,255,2,3)]and hole[1][7:9]==[b'flag1',b'scale']
  rules=[(100,35,111),(75,46,129),(50,57,147),(25,68,165),(0,23,63)];tiers=[];conditions={}
  for charge,scale_pc,rotation_pc in rules:
   scale_op=cast[2][scale_pc];rotation_op=hole[2][rotation_pc];assert scale_op[1]==3 and rotation_op[1]==(2 if charge==0 else 3)
   expected_scale=(0x05000004,scale_op[0]&0xffffffff);expected_rotation=(0x05000002 if charge==0 else 0x05000004,rotation_op[0]&0xffffffff)
   candidates=[(i,c,v)for i,(c,v)in births.items()if scalar(c-1,'mukon_charge')==charge]
   valid=len(candidates)==1
   if candidates:
    i,c,v=candidates[0];live_hole=live_births.get(c);after=scalar(c,'mukon_charge')
    valid &= v[6:]==(expected_scale,expected_rotation)and after==max(0,charge-25)and live_hole is not None and live_hole['scale']==number(expected_scale)and live_hole['rotation']==number(expected_rotation)
    tiers.append(dict(before_charge=charge,count=c,after_charge=after,child=i,scale=number(v[6]),rotation=number(v[7]),scale_word=v[6],rotation_word=v[7],passed=bool(valid)))
   conditions['charge_'+str(charge)]=bool(valid)
  refs.append(a.array_report)
 if a.case=='stock':
  ar=read(a.array_report);build=next(Path(name)for name in q['references']if Path(name).name=='instrumentation-build.json')
  checks['exact_original_stock_arrays_and_children']=ar['passed']and ar['member']=='mukon_stock'
  checks['stock_array_inputs_bound']=ar['input_sha256']=={str(f):sha(f)for f in [a.native/'audit.txt',r/'retail-replay-state.tsv',build]}
  data=read_array(a.native/'audit.txt',False);arrays={c:ids for(c,s,k),(declared,ids)in data['arrays'].items()if(s,k)==(1,0)}
  transitions=[dict(count=c,ids=arrays[c])for c in sorted(arrays)if c==1 or arrays[c]!=arrays[c-1]];releases=[]
  for change in spent:
   c=change['count'];removed=arrays[c-1][0]
   child=lambda count:data['children'][(count,1,0,removed)]
   detached=next((k for k in counts if k>=c and child(k)[0]==0),None)
   releases.append(dict(removed_count=c,child=removed,first_detached_count=detached,
    live_at_array_removal=bool(child(c)[0]),live_until_detach=detached is not None and all(child(k)[0]for k in range(c,detached)),
    never_reattached=detached is not None and all(not child(k)[0]for k in range(detached,counts[-1]+1))))
  conditions=dict(stock_length_follows_charge=set(map(len,arrays.values()))==set(range(5))and all(len(ids)==scalar(c,'mukon_charge')//25 for c,ids in arrays.items()),
   oldest_stock_removed=bool(spent)and all(arrays[s['count']]==arrays[s['count']-1][1:]for s in spent)and all(b['ids'][:-1]==a0['ids']if len(b['ids'])>len(a0['ids'])else b['ids']==a0['ids'][1:]for a0,b in zip(transitions,transitions[1:])),
   removed_child_group_release=bool(releases)and all(s['live_at_array_removal']and s['live_until_detach']and s['never_reattached']for s in releases))
  fade=closures['data/actor/doremy_shot.nut'].functions[11]
  assert fade[1]==[b'sx',b'sy',b'alpha',b'ReleaseActor']and fade[2][7]==(1045220557,3,2,0,0)and fade[2][13]==(3,8,1,0,2)
  assert cast[2][102:106]==[(8,9,2,0,0),(12,8,2,2,3),(0,2,4,0,0),(2,6,255,3,2)]
  stock=dict(transitions=transitions,releases=releases,parent_rows=ar['parent_rows'],declared_array_rows=ar['declared_array_rows'],child_rows=ar['child_rows'],attached_child_rows=ar['attached_child_rows'],child_fields=ar['child_fields'])
  refs.append(a.array_report)
 prerequisites=all(checks.values());items=[dict(id=k,passed=prerequisites and v)for k,v in conditions.items()]
 refs += [a.producer/'report.json',a.recording/'report.json',a.gpu/'report.json',a.producer/'events.json',a.producer/'states.json',a.recording/'recorded.rep',a.recording/'plan.json']
 files={f.resolve()for d in [a.producer,a.recording,a.gpu,a.native,r,Path(read(a.native/'report.json')['command'][0]).parent]for f in d.rglob('*')if f.is_file()}
 result=dict(scope={'resources':__doc__,'stock':'Qualify original stock-array lengths, order and consumed child group-release boundary.','levels':'Qualify actual 100/75/50/25/0 dream-charge casts and original child parameters.'}[a.case],case=a.case,passed=prerequisites and all(conditions.values()),completed=sum(i['passed']for i in items),total=len(items),percentage=100*sum(i['passed']for i in items)/len(items),items=items,checks=checks,stock_array=stock,tiers=tiers,
  first_25_count=next(c for c in counts if scalar(c,'mukon_charge')==25),first_100_count=next(c for c in counts if scalar(c,'mukon_charge')==100),saturated_pickups=saturated,consumption=spent,
  exact_original_primitive_words=watch['paired_values'],scalar_digest_rows=audit['paired_rows'],live_field_pairs=2*len(rows),live_mismatches=mismatches[:8],live_physical_offset=offset,
  sources=sources,original_source_rules=dict(charge_cap=100,stock_step=25,pickup_mid_value=5,occult_charge_cost=25),references={str(f):sha(f)for f in refs},verifier_sha256=sha(Path(__file__)),
  inventory=dict(files=len(files),bytes=sum(f.stat().st_size for f in files),full_resource_copies=0),game_repair_candidates=0,whole_character_complete=False,pixels=False,
  limits=['Five actual charge tiers and hole parameters only; absorbed shots, interruptions, partners, round resets and scene-teardown lifetimes remain separate requirements.'if a.case=='levels'else 'Three selected stock-array/group-lifetime conditions only; empty stock, other removal paths, interruptions, partners and round resets remain separate requirements.'if a.case=='stock'else 'Three selected resource conditions only; other charge levels, empty stock, interruptions, partners and round resets remain separate requirements.',
   'Hole arrays, poses, scale and nested rotation-speed type/raw words are paired with original; this is not complete hole attack/absorption acceptance.'if a.case=='levels'else 'Stock arrays, local birth ordinals, child poses and group-removal counts are directly paired; object destructor/refcount timing is not compared.'if a.case=='stock'else 'Charge and sound-timer raw words are paired with original. Stock weak-reference order and pickup identities are native witnesses, not original array/object-content comparisons.',
   'Positions guide physical input through a read-only diagnostic API; they are not part of canonical GPU telemetry or original object-position acceptance.'])
 a.output.write_text(json.dumps(result,indent=2)+'\n','utf8');print(json.dumps({k:result[k]for k in ['passed','completed','total','exact_original_primitive_words','first_100_count','consumption']}));return 0 if result['passed']else 1


if __name__=='__main__':raise SystemExit(main())
