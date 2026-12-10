"""Qualify normal SAN gain/decay and a physical-input full-mode entry/exit witness."""
import argparse,hashlib,json
from pathlib import Path
from actor_sprites import GameResources
from compare_script_state_watch import watched,number


def read(p):return json.loads(p.read_text('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def comparisons(ref):
 q=read(ref/'qualification.json');w=read(ref/'full-watch.json');d=read(ref/'full-audit.json')
 assert q['passed']and w['passed']and d['passed']
 for report in [q,w,d]:
  for name,h in report.get('references',report.get('input_sha256',{})).items():assert sha(Path(name))==h,name
 return q,w,d


def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['game','assets','normal-reference','mode-reference','producer','recording','gpu','output']:p.add_argument('--'+name,type=Path,required=True)
 a=p.parse_args();n,nw,nd=comparisons(a.normal_reference);m,mw,md=comparisons(a.mode_reference)
 side=m['masters'].index('udonge');normal_side=n['masters'].index('udonge');native=next(Path(f)for f in mw['input_sha256']if Path(f).name=='audit.txt');words,_,_=watched(native,False)
 summary=lambda rows,name,side:next(s for s in rows if s['field']==name and s['side']==side and s['role']==0)
 gain=summary(nw['summary'],'san',normal_side);mode=summary(mw['summary'],'san_mode',side)
 entered=next(t['count']for t in mode['first_transitions']if t['value']is True);exited=next(t['count']for t in mode['first_transitions']if t['value']is False and t['count']>entered)
 scalar=lambda count,name:number(words[(count,side,0,name)])
 live=read(a.producer/'report.json');record=read(a.recording/'report.json');gpu=read(a.gpu/'report.json');plan=read(a.recording/'plan.json');events=read(a.producer/'events.json');states=read(a.producer/'states.json')
 first=next(s for s in states if s['scene']=='battle');offset=first['frame']-first['count'];last=max(k[0]for k in words);paired=0;differences=[]
 for event in events:
  count=event['frame']-offset
  if 'udonge'not in event or not 0<count<=last:continue
  for field,source in [('san','san'),('san_mode','mode')]:
   paired+=1
   if scalar(count,field)!=event['udonge'][source]:differences.append(dict(count=count,field=field,live=event['udonge'][source],replay=scalar(count,field)))
 resources=GameResources(a.game);manifest=read(a.assets/'manifest.json');source_pins={}
 for path in ['data/actor/udonge.nut','data/actor/udonge_init.nut','data/actor/udonge_shot.nut']:
  raw=resources.read(path);h=hashlib.sha256(raw).hexdigest();prepared=[name for name,pin in manifest.items()if pin==h];assert prepared and(a.assets/prepared[0]).read_bytes()==raw;source_pins[path]=dict(sha256=h,prepared=prepared)
 checks=dict(normal_and_mode_full_original_pairs=n['passed']and m['passed'],normal_SAN_gain_and_decay=gain['first']==gain['last']==0 and gain['maximum']>0 and gain['increases']>0 and gain['decreases']>0,
  full_mode_entered_at_10000=scalar(entered,'san')==10000,full_mode_exits_at_zero=scalar(exited,'san')==0,
  positive_mode_interval=exited>entered and all(0<=scalar(c,'san')<=10000 for c in range(entered,exited+1)),
  live_recording_and_GPU_passed=live['passed']and record['passed']and gpu['passed'],same_physical_input=sha(a.producer/'physical.bin')==sha(a.recording/'physical.bin')==sha(a.gpu/'physical.bin'),
  actual_live_fields_match_replay=paired>0 and not differences,recorder_output_is_original_input=record['recording']['sha256']==sha(a.recording/'recorded.rep')==m['replay_sha256'],
  recorder_covers_both_transitions=record['recording']['frames'][0]>exited,
  ordinary_actor_values=plan['actor_device_or_outcome_writes']is False,
  current_resources=n['resource_manifest_sha256']==m['resource_manifest_sha256']==sha(a.assets/'manifest.json'))
 items=[dict(id='normal_gain',passed=checks['normal_SAN_gain_and_decay']),dict(id='normal_decay_to_zero',passed=checks['normal_SAN_gain_and_decay']),dict(id='full_mode_entry',passed=checks['full_mode_entered_at_10000']),dict(id='full_mode_exit',passed=checks['full_mode_exits_at_zero'])]
 refs=[a.normal_reference/'qualification.json',a.normal_reference/'full-watch.json',a.normal_reference/'full-audit.json',a.mode_reference/'qualification.json',a.mode_reference/'full-watch.json',a.mode_reference/'full-audit.json',a.producer/'report.json',a.recording/'report.json',a.gpu/'report.json',a.producer/'events.json']
 files=[f for folder in [a.normal_reference,a.mode_reference,a.producer,a.recording,a.gpu]for f in folder.rglob('*')if f.is_file()]
 result=dict(passed=all(checks.values()),completed=sum(i['passed']for i in items),total=len(items),scope=__doc__,checks=checks,items=items,normal_maximum=gain['maximum'],mode_entry_count=entered,mode_exit_count=exited,live_physical_offset=offset,live_field_pairs=paired,live_mismatches=differences[:8],exact_original_field_pairs=nw['paired_values']+mw['paired_values'],scalar_summary_rows=nd['paired_rows']+md['paired_rows'],sources=source_pins,resource_manifest_sha256=sha(a.assets/'manifest.json'),references={str(f):sha(f)for f in refs},verifier_sha256=sha(Path(__file__)),inventory=dict(files=len(files),bytes=sum(f.stat().st_size for f in files),full_resource_copies=0),game_repair_candidates=0,whole_character_complete=False,pixels=False,limits=['Four selected SAN resource conditions only; no complete Udonge move or child-object lifecycle claim.','Native/GPU live flow and direct original type/raw-word field comparisons are separate gates; scalar summaries alone are not used for SAN acceptance.','Other SAN attack sources, partner/round combinations and object/table contents remain separate work.'])
 a.output.write_bytes((json.dumps(result,indent=2)+'\n').encode());print(json.dumps({k:result[k]for k in ['passed','completed','total','mode_entry_count','mode_exit_count','live_field_pairs','exact_original_field_pairs']}));return 0 if result['passed']else 1


if __name__=='__main__':raise SystemExit(main())
