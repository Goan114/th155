"""Bounded original stage.Load component sweep in a cold production GPU replay.

Stage IDs are controlled component calls, not natural STORY scene transitions.
No actor state restoration. Shared resource bank/private files restored.
"""
import argparse,hashlib,json,struct,subprocess,sys
from pathlib import Path
from native_replay_workspace import Lease,PRIVATE
from check_native_story_resource_bindings import mapping
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();assert out.is_relative_to(ROOT/'artifacts');out.mkdir()
 assets=ROOT/'build/prepared-resources';work=ROOT/'sandbox/replay-worker';bank=work/'assets';names=[*PRIVATE,'replay/phase1.rep'];before={n:(bank/n).read_bytes()if(bank/n).exists()else None for n in names};lease=None
 scripts=mapping(assets/'native-stage-scripts.nut');stages=sorted(int(n.rsplit('bg',1)[1][:-4])for n in scripts if n.startswith('data/script/background/bg')and n.rsplit('bg',1)[1][:-4].isdigit())
 source=ROOT/'artifacts/savedata-merge-final-natural/assets/replay/phase1.rep'
 try:
  cmd=[sys.executable,str(ROOT/'tools/check_native_production_replay.py'),'--assets',str(assets),'--driver',str(ROOT/'bin/th155-native.exe'),'--fixture',str(ROOT/'profiles/default'),'--replay',str(source),'--output',str(out/'prepare'),'--gpu','--prepare-only']
  r=subprocess.run(cmd,capture_output=True,timeout=20);assert r.returncode==0,r.stderr
  plan=json.loads((out/'prepare/preparation.json').read_text('utf8'));lease=Lease(work,assets)
  probe='''
local sweepStep=AdvanceLocalBattle,sweepFrame=0,sweepIds=IDS;
::AdvanceLocalBattle=function(l,r,f){
 ++sweepFrame;
 if(sweepFrame>=1000 && (sweepFrame-1000)%12==0 && (sweepFrame-1000)/12<sweepIds.len()){
  local id=sweepIds[(sweepFrame-1000)/12];
  print("STAGE_SWEEP_BEGIN "+id+"\\n");stage.Clear();NativeStage3D.Reset();collectgarbage();stage.Load(id);
  print("STAGE_SWEEP_LOADED "+stage.background.id+"\\n");
 }
 return sweepStep(l,r,f);
};
'''.replace('IDS',json.dumps(stages))
  entry=(out/'prepare/entry.nut').read_bytes().replace(b'::REPLAY_DRAW_EVERY <- 120',b'::REPLAY_DRAW_EVERY <- 1')+probe.encode();(out/'entry.nut').write_bytes(entry);(bank/'battle_host.nut').write_bytes(entry)
  cmd=plan['command'];cmd[cmd.index('--render-every')+1]='1'
  with(out/'stdout.json').open('wb')as stdout,(out/'stderr.txt').open('wb')as stderr:run=subprocess.run(cmd,stdout=stdout,stderr=stderr,timeout=90)
 finally:
  if lease is None:lease=Lease(work,assets)
  for n,raw in before.items():
   p=bank/n
   if raw is None:
    if p.exists():p.unlink()
   else:t=p.with_name(p.name+'.stage-sweep.tmp');assert not t.exists();t.write_bytes(raw);t.replace(p)
  restored=all(((bank/n).read_bytes()if(bank/n).exists()else None)==raw for n,raw in before.items());lease.close()
 text=(out/'stderr.txt').read_text('cp932','replace');loaded=[int(x.split()[-1])for x in text.splitlines()if x.startswith('STAGE_SWEEP_LOADED ')];graphics=json.loads((out/'stdout.json').read_bytes())if run.returncode==0 else None
 checks=dict(exit_zero=run.returncode==0,all_stage_loads=loaded==stages,no_vm_error='AN ERROR HAS OCCUR'not in text,all_updates=bool(graphics)and graphics['updates']==plan['frames'],no_missing_visuals=bool(graphics)and graphics['frames_with_missing_visuals']==0,private_files_restored=restored)
 report=dict(passed=all(checks.values()),scope=__doc__,checks=checks,stages=stages,loaded=loaded,graphics=graphics,command=cmd,driver_sha256=sha(ROOT/'bin/th155-native.exe'),manifest_sha256=sha(assets/'manifest.json'),entry_sha256=sha(out/'entry.nut'),verifier_sha256=sha(Path(__file__)),original_execution_compared=False,natural_stage_transitions=False,pixels=False)
 (out/'report.json').write_bytes((json.dumps(report,indent=2)+'\n').encode());print(json.dumps(dict(passed=report['passed'],checks=checks,loaded=loaded)));return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
