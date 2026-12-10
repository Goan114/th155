"""Qualify three actual Kokoro emotion transitions, with full retail replay pairing."""
import argparse,hashlib,json
from pathlib import Path
from actor_sprites import GameResources
from closure import Closure
from compare_script_state_watch import watched,number


def read(p):return json.loads(p.read_text('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['game','assets','producer','recording','gpu','native','original','output']:p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();q=read(a.original/'qualification.json');watch=read(a.original/'full-watch.json')
 for report in [q,watch]:
  for file,digest in report.get('references',report.get('input_sha256',{})).items():assert sha(Path(file))==digest,file
 w,ambiguous,_=watched(a.native/'audit.txt',False);field_map={'emotion':'emotion','emotionChange':'changing','spellA_Charge':'charge'}
 states=read(a.producer/'states.json');events=read(a.producer/'events.json');first=next(s for s in states if s['scene']=='battle');offset=first['frame']-first['count']
 count_values=sorted((c,number(v))for(c,s,r,f),v in w.items()if(s,r,f)==(1,0,'emotion'))
 transitions=[dict(count=c,before=old,after=value)for(c,value),(_,old)in zip(count_values[1:],count_values)if value!=old]
 pairs=0;differences=[];bridged=set()
 for e in events:
  if 'kokoro'not in e:continue
  count=e['frame']-offset
  for name,key in field_map.items():
   k=(count,1,0,name)
   if k not in w:continue
   pairs+=1;bridged.add((count,name))
   if number(w[k])!=e['kokoro'][key]:differences.append(dict(count=count,field=name))
 live=read(a.producer/'report.json');record=read(a.recording/'report.json');gpu=read(a.gpu/'report.json');plan=read(a.recording/'plan.json')
 resources=GameResources(a.game);manifest=read(a.assets/'manifest.json');sources={}
 for path in ['data/actor/kokoro.nut','data/actor/kokoro_base.nut','data/actor/kokoro_init.nut']:
  raw=resources.read(path);digest=hashlib.sha256(raw).hexdigest();files=[f for f,h in manifest.items()if h==digest]
  assert files and all((a.assets/f).read_bytes()==raw for f in files)
  sources[path]=dict(sha256=digest,prepared=files)
 c=Closure(resources.read('data/actor/kokoro.nut'));constructors=[]
 for i,name,target in [(275,b'SP_A_Init',2),(298,b'SP_D_Init',0),(309,b'SP_F_Init',1)]:
  n,l,o=c.functions[i];assert n==name;literal=l.index(b'ChangeEmotion');pc=next(j for j,x in enumerate(o)if x[1]==8 and x[0]==literal)
  assert o[pc+1]==(target,2,o[pc][4]+1,0,0)and o[pc+2][1]==6
  constructors.append(dict(function=i,name=name.decode(),emotion=target,call_pc=pc))
 expected=[dict(before=-1,after=2),dict(before=2,after=0),dict(before=0,after=1)]
 checks=dict(complete_retail_pair=q['passed']and watch['passed'],selected_characters=q['masters']==['mamizou','kokoro'],
  watch_inputs_bound=watch['input_sha256']=={str(f):sha(f)for f in [a.native/'audit.txt',a.original/'retail-replay-state.tsv']},
  live_recording_GPU_pass=all(r['passed']for r in [live,record,gpu]),
  same_physical_inputs_and_observations=all((a.producer/f).read_bytes()==(d/f).read_bytes()for d in [a.recording,a.gpu]for f in ['physical.bin','states.json','events.json']),
  actual_ordinary_physical_inputs=plan['keyboard_and_physical_pad']and not plan['actor_device_or_outcome_writes'],
  actual_saved_replay_bound=record['recording']['sha256']==sha(a.recording/'recorded.rep')==q['replay_sha256'],
  live_fields_match_replay=bool(bridged)and not differences and not ambiguous and
   all((t['count'],name)in bridged for t in transitions for name in field_map)and
   min(c for c,_ in bridged)<transitions[0]['count'],
  current_resources=plan['manifest_sha256']==q['resource_manifest_sha256']==sha(a.assets/'manifest.json'),
  exactly_three_requested_changes=[{k:v for k,v in t.items()if k!='count'}for t in transitions]==expected)
 valid=all(checks.values());items=[dict(id=str(t['after']),passed=valid and t['after']in{v['after']for v in transitions})for t in expected]
 refs=[a.original/'qualification.json',a.original/'full-watch.json',a.producer/'report.json',a.producer/'states.json',a.producer/'events.json',a.recording/'report.json',a.recording/'plan.json',a.recording/'recorded.rep',a.gpu/'report.json']
 directories=[a.producer,a.recording,a.gpu,a.native,a.original];files={f.resolve()for d in directories for f in d.rglob('*')if f.is_file()}
 result=dict(scope=__doc__,passed=valid,completed=sum(v['passed']for v in items),total=3,percentage=100*sum(v['passed']for v in items)/3,items=items,checks=checks,
  transitions=transitions,source_constructors=constructors,live_replay_field_pairs=pairs,differences=differences[:8],original_watch_values=watch['paired_values'],
  sources=sources,references={str(f):sha(f)for f in refs},verifier_sha256=sha(Path(__file__)),inventory=dict(files=len(files),bytes=sum(f.stat().st_size for f in files),full_resource_copies=0),
  game_fix_candidates=0,pixels=False,whole_character_complete=False,limits=['Three selected normal skill transitions only; masks, UV contents, projectile hit/guard/cancel, same-emotion early return, emotion consumption, damage cleanup and spell interactions need separate evidence.',
  'emotionChange and spellA_Charge stay at their default values in this case; no dynamic coverage is inferred for them.'])
 a.output.write_text(json.dumps(result,indent=2)+'\n','utf8');print(json.dumps({k:result[k]for k in ['passed','completed','total','transitions','original_watch_values']}));return 0 if valid else 1


if __name__=='__main__':raise SystemExit(main())
