"""Two normal-input Miko mantle choices: cold native, frozen GPU and original.

Accept selected mantle state/lifetime and cleanup only, not all Miko or pixels.
"""
import argparse,bisect,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(p.read_text('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();cases=[];proofs={}
 for choice in [1,2]:
  n=ROOT/('artifacts/miko-mantle-choice'+str(choice));g=n.with_name(n.name+'-gpu');r=n.with_name(n.name+'-original')
  native=read(n/'report.json');gpu=read(g/'report.json');original=read(r/'reference/report.json');plan=read(n/'plan.json');gp=read(g/'plan.json');rp=read(r/'plan.json')
  states=read(n/'states.json');events=read(n/'events.json');fight=[s for s in states if s['scene']=='battle'and s['state']==8 and s['frame']<=gp['recording_save_frame']]
  offsets={s['frame']-s['count']for s in fight};assert len(offsets)==1
  offset=next(iter(offsets));timeline=[e for e in events if 'miko'in e];times=[e['frame']-offset for e in timeline];assert times==sorted(times)
  samples=[json.loads(l)for l in(r/'reference/samples.jsonl').read_text().splitlines()];diff=[];paired=0;chosen=[]
  for row in samples:
   t=row['teams'][1]
   if 'miko'not in t:continue
   at=bisect.bisect_right(times,row['count'])-1
   if at<0:continue
   expected=timeline[at]['miko'];paired+=1
   if t['miko']!=expected:
    if len(diff)<8:diff.append(dict(count=row['count'],original=t['miko'],native=expected))
   if t['miko']['style']==choice:chosen.append(row)
  change=next((e for e in timeline if e['miko']['style']==choice),None)
  held=[s for s in states if change and s['scene']=='battle'and s['frame']>=change['frame']and s['miko']['style']==choice]
  checks=dict(native_complete=native['passed'],GPU_complete=gpu['passed'],frozen_states_events=gpu['checks']['frozen_states_exact']and gpu['checks']['frozen_events_exact'],
   same_inputs=sha(n/'physical.bin')==native['physical_sha256']==sha(g/'physical.bin')==gpu['physical_sha256'],
   export_from_production=gpu['checks']['two_real_tracks_saved']and gpu['checks']['recording_covers_requested_update']and gpu['recording']['sha256']==sha(g/'recorded.rep'),
   original_complete=original['passed']and original['returned_browser_or_title']and original['maxcount']==gpu['recording']['frames'][0]==1172,
   original_reads_only=original['VM_calls']==original['process_writes']==0 and not original['injection'],
   original_source_bound=original['observer_sha256']==rp['frozen_tools']['observe_retail_spellA_replay.py']==sha(r/'frozen-tools/observe_retail_spellA_replay.py'),
   exact_same_recording=rp['replay_sha256']==original['initial_files']['replay/phase1.rep']==gpu['recording']['sha256'],
   profiles_match=plan['fixture_sha256']==gp['fixture_sha256']==rp['fixture_sha256']and all(original['initial_files'][name]==pin for name,pin in plan['fixture_sha256'].items()),
   original_tuple=all(original['initial_files'][name]==pin for name,pin in rp['original_files'].items()),
   selected_Miko_fields_match=paired>0 and not diff,
   original_selected_style_seen=len(chosen)>10 and all(s['teams'][1]['miko']['time']==1000 and s['teams'][1]['miko']['auras']==1 for s in chosen),
   native_held_at_least180_updates=bool(held)and held[-1]['frame']-held[0]['frame']>=180 and all(e['miko']['time']==1000 for e in held),
   independent_devices=all([t['device']for t in s['teams']]==[-1,0]for s in fight),
   workers_restored=all(read(folder/'worker-restored.json')['all_private_files_restored']for folder in [n,g,r]),
   current_generation=plan['manifest_sha256']==gp['manifest_sha256']==sha(ROOT/'build/prepared-resources/manifest.json')and plan['driver_sha256']==sha(ROOT/'bin/th155-input.exe')and gp['driver_sha256']==sha(ROOT/'bin/th155-native.exe'))
  cases.append(dict(choice=choice,passed=all(checks.values()),checks=checks,live_updates=native['frames'],native_field_change_frame=change['frame']if change else None,original_paired_samples=paired,original_chosen_samples=len(chosen),first_mismatches=diff))
  for folder in [n,g,r]:
   for name in ['plan.json','report.json','states.json','events.json','recorded.rep','reference/report.json','reference/samples.jsonl','worker-restored.json']:
    f=folder/name
    if f.is_file():proofs[str(f.relative_to(ROOT)).replace('\\','/')]=sha(f)
 report=dict(passed=all(c['passed']for c in cases),completed=sum(c['passed']for c in cases),total=2,cases=cases,scope=__doc__,proofs=proofs,verifier_sha256=sha(Path(__file__)),
  production_game_code_changed=False,limits=['Normal VS with Mamizou/Marisa vs Miko/Reimu and independent synthetic keyboard/pad packets, no actor/outcome writes.','Frozen production GPU run preserves all observed states/events and has no missing visuals; no original pixel comparison.','Original replay is externally polled with stable snapshot filtering, selected style/time/aura/choice/hand fields only; no same-Present or all-frame guarantee.','Ordinary selection initializes styleTime1000; automatic expiration at1000 is not an original behavior. Timed values below1000, last-word consumption, partner changes and all Miko attacks remain separate.'])
 a.output.write_bytes((json.dumps(report,indent=2)+'\n').encode());print(json.dumps(dict(passed=report['passed'],completed=report['completed'],total=2,cases=cases)));return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
