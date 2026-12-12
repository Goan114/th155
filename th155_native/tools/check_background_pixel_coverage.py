"""Run a finite background pixel checklist, stopping at the first failed case.

Cold paired replay samples; shared retail/native workers, no resource copies.
The optional bg46 Switch fixture is a controlled callback exchange, not a STORY playthrough.
"""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['plan','fixture-root','output']:p.add_argument('--'+n,type=lambda v:Path(v).resolve(),required=True)
 p.add_argument('--stage',type=int,action='append');p.add_argument('--reuse-original',nargs=3,action='append',default=[]);p.add_argument('--reuse-native',nargs=3,action='append',default=[])
 p.add_argument('--include-switch',action='store_true',help='Also pair the controlled bg46 Switch branch after the two unchanged samples.')
 for side in ['original','native']:p.add_argument('--reuse-switch-'+side,type=lambda v:Path(v).resolve())
 a=p.parse_args();out=a.output;assert out.is_relative_to(ROOT/'artifacts');out.mkdir()
 plan=json.loads(a.plan.read_text('utf8'));rows=[r for r in plan['rows']if not a.stage or r['stage_id']in a.stage];assert rows
 originals={(int(s),int(c)):Path(n).resolve()for s,c,n in a.reuse_original};natives={(int(s),int(c)):Path(n).resolve()for s,c,n in a.reuse_native}
 report=dict(scope=__doc__,plan_sha256=sha(a.plan),stages_total=len(rows),stages_passed=0,cases=[],manual_branches_pending=[],passed=False)
 def save(): (out/'report.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
 def run(command,name,timeout):
  with(out/(name+'-stdout.txt')).open('wb')as stdout,(out/(name+'-stderr.txt')).open('wb')as stderr:
   r=subprocess.run(command,cwd=ROOT,stdout=stdout,stderr=stderr,timeout=timeout)
  return r.returncode
 save()
 for row in rows:
  stage=row['stage_id'];replay=a.fixture_root/('bg%02d.rep'%stage)
  assert sha(ROOT/'build/prepared-resources'/('stage-script-bg%02d.bin'%stage))==row['script_sha256']
  check_switch=a.include_switch and stage==46 and row['manual_branches']==['Switch']
  samples=[(c,False)for c in row['counts']]
  if check_switch:samples.append((1200,True))
  for count,controlled in samples:
   key=(stage,count);name='bg%02d-c%d'%(stage,count)+('-switch'if controlled else '');print('BEGIN '+name,flush=True)
   reference=a.reuse_switch_original if controlled else originals.get(key)
   if reference is None:
    for attempt in range(3):
     label=name+'-original'+(''if not attempt else '-retry%d'%attempt)
     capture=out/label
     code=run([sys.executable,'-X','utf8',str(ROOT/'tools/check_retail_idle_battle_pixels.py'),'--replay',str(replay),'--case','idle','--target-count',str(count),'--packed-constants','--output',str(capture)]+(['--script-clock']if stage in (43,46)else [])+(['--stage-switch']if controlled else []),label,300)
     if not code:break
     log=capture/'observer-stderr.txt'
     if not log.exists()or 'Choose a Present with stable FPS input'not in log.read_text(errors='replace'):break
     report.setdefault('invalid_fps_pairs',[]).append(label);save()
    if code:report['failure']=dict(case=name,phase='original_capture',exit_code=code);save();print('HALT '+name+' original capture',flush=True);return 1
    reference=capture/'reference/idle'
   metadata=json.loads((reference/'metadata.json').read_text('utf8'));assert metadata['gate_before_battle_count']==count and metadata['replay_sha256']==sha(replay)and metadata.get('capture_complete')and not metadata.get('extra_diagnostic_draws',False),'Incomplete or mismatched original capture'
   assert metadata['battle_counts']==[count,count+1] and metadata['VM_writes']==(2 if controlled else 0) and not metadata['clock_overrides']
   assert metadata.get('controlled_stage_switch')==(1000 if controlled else None)
   assert json.loads((reference.parent.parent/'private-restored.json').read_bytes())['private_files_restored']
   state=dict(line.split()for line in(reference/'draw/state-after.txt').read_text().splitlines())
   assert int(state['background/id'],16)==stage and int(state['battle/count'],16)==count+1
   if controlled:assert int(state['background/count'],16)==200 and (reference/'draw/stage-switch.txt').read_text()=='1000'
   native=a.reuse_switch_native if controlled else natives.get(key)
   if native is None:
    native=out/(name+'-native');code=run([sys.executable,'-X','utf8',str(ROOT/'tools/check_native_idle_battle_pixels.py'),'--reference',str(reference),'--replay',str(replay),'--output',str(native),'--wine','--pair-fps-source','--layers','--compact','--hash-only-on-pass'],name+'-native',950)
   else:code=0
   result_path=native/'report.json'
   result=json.loads(result_path.read_text('utf8'))if result_path.exists()else{}
   accepted=not code and result.get('passed')and result.get('background_layer',{}).get('rgba_different_pixels')==0
   if result:
    accepted=accepted and all([
     result.get('natural_final_present')is(not controlled),result.get('original_full_flow_unmodified')is(not controlled),
     result.get('controlled_stage_switch')==(1000 if controlled else None),result.get('frozen_additional_presents')==0,result.get('private_files_restored'),
     result.get('no_mid_battle_state_or_particle_restoration'),result.get('FPS_source_input_controlled'),
     result.get('original_framebuffer_sha256')==metadata['framebuffer_sha256']==sha(reference/'draw/framebuffer.bin'),
     result.get('actual_rendered_executable_sha256')==result['renderer_sha256'],
     result.get('driver_sha256')==sha(ROOT/'bin/th155-input.exe'),
     result.get('FPS_source_input_value')==metadata['fps_source']['before']==metadata['fps_source']['after'],
     result.get('state_fields')==len(metadata['fields']),not result.get('state_differences'),
     result.get('backend')=='Wine/Mesa reference backend',result['regions']['full']['rgba_different_pixels']==0])
    if stage in (43,46):
     clock=result['paired_stage_clock']
     assert clock['source_sha256']==sha(reference/'draw/script-clock.bin')
     assert clock['updates']==int(state['background/count'],16) and clock['reads']==clock['updates']+(2 if controlled else 1)
    assert result['renderer_sha256']==sha(ROOT/'bin/th155-native.exe')and result['manifest_sha256']==sha(ROOT/'build/prepared-resources/manifest.json')and result['replay_sha256']==sha(replay)
   report['cases'].append(dict(stage=stage,count=count,branch='Switch'if controlled else None,passed=bool(accepted),reference=str(reference),native_report=str(result_path),native_report_sha256=sha(result_path)if result else None,full=result.get('regions',{}).get('full'),background=result.get('background_layer'),state_differences=result.get('state_differences'),exit_code=code))
   save()
   if not accepted:report['failure']=dict(case=name,phase='native_compare',exit_code=code);save();print('HALT '+name+' pixel/state difference',flush=True);return 1
   print('PASS '+name+' fullRGBA=0 backgroundRGBA=0',flush=True)
  if row['manual_branches'] and not check_switch:
   report['manual_branches_pending'].append(dict(stage=stage,branches=row['manual_branches']))
  else:report['stages_passed']+=1
  save();print('STAGES %d/%d'%(report['stages_passed'],len(rows)),flush=True)
 report['passed']=report['stages_passed']==len(rows);save();return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
