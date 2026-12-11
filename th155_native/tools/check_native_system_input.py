"""Compare menu device adapters to the effective original system-input factory.

The reference executes original input.nut with the separately retail-paired
native InputSingle/InputMulti VM services. This is device/component acceptance,
not a new original window, hardware hotplug or pixel comparison.
"""
import argparse,hashlib,json,shutil,struct,subprocess
from pathlib import Path
from native_practice_support import JSON_SERIALIZER
from native_replay_workspace import Lease
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
PROBE=JSON_SERIALIZER+r'''
local frame=0,actual=null,reference=null,combined=null,referenceCombined=null;
local engine=clone manbow;foreach(n in ["DeviceMapping","InputSingle","InputMulti"])engine[n] <- NativePlayerInputHost[n];
engine.GetJoyNum <- NativeInputHost.PadCount;
local env={manbow=engine,loop={AddTask=function(task){}}},module={};env.setdelegate(getroottable());env.input <- module;
local factory=function(id){return NativePlayerInputHost.Call(env,module.CreateSystemInputDevice,module,[id]);};
local snapshot=function(d){local v={};foreach(k in ["x","y","b0","b1","b2","b3","b4","b5","b10"])v[k] <- d[k];v.device <- d.GetLastDevice();return v;};
local advance=AdvanceLocalBattle;
::AdvanceLocalBattle=function(l,r,f){Now+=16;local packet=advance(l,r,f);++frame;
 if(frame==450){print("SYSTEM_INSTALL_TRACE "+json({installer=("NativeInstallSystemInput"in getroottable()),talk_native=NativePlayerInputHost.IsDevice(input_talk),global_proxy=("Current"in input_all)})+"\n");NativePlayerInputHost.Call(env,loadfile("/player-input-module.bin"),module,[]);actual=[input.CreateSystemInputDevice(-1),input.CreateSystemInputDevice(0)];reference=[factory(-1),factory(0)];combined=manbow.InputMulti();referenceCombined=NativePlayerInputHost.InputMulti();foreach(id in [-1,0]){combined.Append(input.CreateSystemInputDevice(id));referenceCombined.Append(factory(id));}}
 if(frame>=450){foreach(i,d in actual){d.Update();reference[i].Update();
  print("SYSTEM_INPUT_STATE "+json({frame=frame,device=i-1,actual=snapshot(d),reference=snapshot(reference[i])})+"\n");}
  if(frame==550){combined.Lock();referenceCombined.Lock();}
  if(frame==580){combined.Release();referenceCombined.Release();}
  combined.Update();referenceCombined.Update();
  print("SYSTEM_COMBINED_STATE "+json({frame=frame,actual=snapshot(combined),reference=snapshot(referenceCombined)})+"\n");
  env.input_all.Update();
  if(frame>=461 && frame<=549)print("SYSTEM_GLOBAL_STATE "+json({frame=frame,actual=snapshot(input_all),reference=snapshot(env.input_all)})+"\n");
 }
 return DRAW_PACKET?packet:"";
};
'''
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['assets','driver','fixture','output']:p.add_argument('--'+n,type=Path,required=True)
 p.add_argument('--gpu',action='store_true');a=p.parse_args();out=a.output.resolve();out.mkdir()
 rows=[];padbytes=struct.pack('<8i32B',*([0]*40))
 for frame in range(620):
  key=bytearray(256);axes=[0]*8
  if frame==150:key[44]=128
  if 460<=frame<470:
   for k in [200,203,205,208]:key[k]=128
  if 470<=frame<475:key[205]=key[208]=128
  if 500<=frame<520:axes[0]=1000;axes[1]=1000
  if 510<=frame<525:axes[6]=-1;axes[7]=-1
  if 560<=frame<564:key[28]=key[1]=128
  rows.append(bytes(key)+struct.pack('<8i32B',*(axes+[0]*32)))
 physical=out/'physical.bin';physical.write_bytes(b'TH155INP'+struct.pack('<II',len(rows),1)+b''.join(rows))
 entry=b'::Now <- 1000;NativeWindowHost.TimeMS <- function(){return Now;};NativeWindowHost.SleepMS <- function(ms){Now+=ms;};\n'+(a.assets/'battle_host.nut').read_bytes()+PROBE.replace('DRAW_PACKET',str(a.gpu).lower()).encode('ascii')
 (out/'entry.nut').write_bytes(entry)
 with_lease=Lease(ROOT/'sandbox/replay-worker',a.assets);bank=with_lease.bank
 try:
  for n in ['system.dat','score.dat']:shutil.copyfile(a.fixture/n,bank/n)
  (bank/'battle_host.nut').write_bytes(entry)
  command=[str(a.driver.resolve()),str(bank),str(physical)]if not a.gpu else[str(a.driver.resolve()),str(bank),'--offscreen','--physical-inputs',str(physical),'--frames',str(len(rows)),'--render-every','120']
  run=subprocess.run(command,capture_output=True,timeout=90)
 finally:with_lease.close()
 (out/'stdout.txt').write_bytes(run.stdout);(out/'stderr.txt').write_bytes(run.stderr)
 states=[json.loads(l.split(b' ',1)[1])for l in run.stderr.splitlines()if l.startswith(b'SYSTEM_INPUT_STATE ')]
 globals_=[json.loads(l.split(b' ',1)[1])for l in run.stderr.splitlines()if l.startswith(b'SYSTEM_GLOBAL_STATE ')]
 combined=[json.loads(l.split(b' ',1)[1])for l in run.stderr.splitlines()if l.startswith(b'SYSTEM_COMBINED_STATE ')]
 for r in states:r['passed']=r['actual']==r['reference']
 differences=[r for r in states if not r['passed']]
 checks=dict(menu_combiner=len(combined)==171 and all(r['actual']==r['reference']for r in combined),process=run.returncode==0,complete_samples=len(states)==342,exact_states=not differences and bool(states),global_combiner=len(globals_)==89 and all(r['actual']==r['reference']for r in globals_),original_module_unchanged=sha(a.assets/'player-input-module.bin')==json.loads((a.assets/'manifest.json').read_text())['player-input-module.bin'])
 report=dict(passed=all(checks.values()),scope=__doc__,checks=checks,samples=len(states),mismatches=len(differences),first_mismatches=differences[:8],command=command,driver_sha256=sha(a.driver),manifest_sha256=sha(a.assets/'manifest.json'),entry_sha256=sha(out/'entry.nut'),physical_sha256=sha(physical),verifier_sha256=sha(Path(__file__)),reference_factory='Effective player-input-module.bin CreateSystemInputDevice; exact production native device backend, not a rewritten mask oracle.')
 (out/'combined-states.json').write_text(json.dumps(combined,indent=2)+'\n','utf8');(out/'states.json').write_text(json.dumps(states,indent=2)+'\n','utf8');(out/'global-states.json').write_text(json.dumps(globals_,indent=2)+'\n','utf8');(out/'report.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps({k:report[k]for k in ['passed','checks','samples','mismatches','first_mismatches']}));return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
