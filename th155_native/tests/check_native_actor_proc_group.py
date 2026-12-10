"""Check native weak Actor procedure groups through the actual script VM.

Original traversal leaf comparison is separate;not whole STORY or original VM.
"""
import argparse,hashlib,json,struct,subprocess,sys
from pathlib import Path
from check_native_restart import ROOT
sys.path.insert(0,str(ROOT/'tools'))
from native_replay_workspace import Lease
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['assets','driver','output']:p.add_argument('--'+n,type=Path,required=True)
 p.add_argument('--workspace',type=Path,default=ROOT/'sandbox/replay-worker')
 a=p.parse_args();a.output.mkdir();m=json.loads((a.assets/'manifest.json').read_text('utf8'));assert all(sha(a.assets/n)==h for n,h in m.items())
 probe=br'''
dofile("/actor_definition_host.nut")();local checks=0,require=function(v,m){if(!v)throw m;++checks;};
local exercise=function(){
 local group=NativeActorGroupHost.Actor2DGroup(),manager=manbow.Actor2DManager();manager.SetGroup(group);manager.LoadAnimationData("data/actor/reimu/reimu.pat",null);class Probe extends manbow.Actor2D {}
 local make=function(){return manager.CreateActor2D(Probe,100,200,1,null,null);};local a=make(),b=make(),c=make(),proc=manbow.Actor2DProcGroup(),seen=[];
 proc.Foreach(function(){seen.append(id);});require(seen.len()==0,"empty group invoked callback");
 proc.Add(a);proc.Add(b);proc.Add(c);proc.Add(b);proc.Foreach(function(){seen.append(id);});
 require(seen.len()==4 && seen[0]==a.id && seen[1]==b.id && seen[2]==c.id && seen[3]==b.id,"head insertion/reverse traversal or duplicates differ");
 seen.clear();local token={},args=[token,2,3,4,5,6,7,8,9,10,11,12];
 proc.Foreach(function(...){require(vargv.len()==10 && vargv[0]==token && vargv[9]==10,"extra parameters not capped/forwarded");seen.append(id);},token,2,3,4,5,6,7,8,9,10,11,12);
 require(seen.len()==4,"parameter call did not traverse all members");
 local result=proc.Foreach(function(){return false;});require(result==null,"callback return leaked as group result");
 seen.clear();proc.Foreach(function(){seen.append(id);throw "EXPECTED_PROC_CALLBACK_ERROR";});require(seen.len()==4,"callback failure stopped group traversal");
 proc.Clear();proc.Foreach(function(){throw "clear retained a member";});require(NativeActorHost.Snapshot(a).flags==1,"proc Clear released Actor from owning group");
 proc.Add(a);proc.Add(b);proc.Add(c);seen.clear();local d=null;
 proc.Foreach(function(){seen.append(id);if(d==null){d=make();proc.Add(d);}});
 require(seen.len()==4 && seen[0]==a.id && seen[1]==b.id && seen[2]==c.id && seen[3]==d.id,"Add in first callback did not extend the remaining traversal");
 seen.clear();proc.Foreach(function(){seen.append(id);});require(seen.len()==4 && seen[0]==a.id && seen[1]==b.id && seen[2]==c.id && seen[3]==d.id,"new member not present on next traversal");
 proc.Clear();proc.Add(a);a.Release();seen.clear();proc.Foreach(function(){seen.append(id);});require(seen.len()==1 && seen[0]==a.id,"release flag incorrectly filtered live native Actor");
 group.Refresh();seen.clear();proc.Foreach(function(){seen.append(id);});require(seen.len()==1 && seen[0]==a.id,"script-owned native Actor incorrectly expired after owner refresh");
 local inner=manbow.Actor2DProcGroup();inner.Add(b);proc.Clear();proc.Add(a);proc.Add(c);seen.clear();local once=false;
 proc.Foreach(function(value){seen.append(value);if(!once){once=true;inner.Foreach(function(v){require(v==99,"nested parameter differs");},99);}},7);
 require(seen.len()==2 && seen[0]==7 && seen[1]==99,"retail shared argument scratch was incorrectly restored after nested Foreach");
 local weakproc=manbow.Actor2DProcGroup(),dying=make();weakproc.Add(dying);local weak=dying.weakref();group.Refresh();group.ClearAll();
 require(group.GetSize()==0,"owning group cleanup failed");return {proc=weakproc,weak=weak};
};
local tick=0,future=null;
::AdvanceLocalBattle=function(l,r,f){
 if(tick==0)future=exercise();
 else {collectgarbage();require(future.weak==null,"procedure group strongly retained native Actor/script");local calls=0;future.proc.Foreach(function(){++calls;});require(calls==0,"expired native Actor invoked callback");future.proc.Clear();require(future.proc.Foreach(function(){})==null,"empty expired group result differs");print(format("ACTOR_PROC_CHECKS %d\n",checks));}
 ++tick;return "actor-proc";
};
'''
 lease=Lease(a.workspace,a.assets)
 try:
  assets=lease.bank;entry=(a.assets/'battle_host.nut').read_bytes()+probe;(assets/'battle_host.nut').write_bytes(entry);inp=a.output/'physical.bin';inp.write_bytes(b'TH155INP'+struct.pack('<II',2,0)+bytes(512));run=subprocess.run([str(a.driver.resolve()),str(assets),str(inp)],capture_output=True,timeout=45)
  (a.output/'entry.nut').write_bytes(entry);(a.output/'stderr.txt').write_bytes(run.stderr);assert run.returncode==0 and b'AN ERROR HAS OCCURED'not in run.stderr,(run.returncode,run.stderr[-3000:])
 finally:lease.close()
 counts=[int(s.split()[1])for s in run.stderr.decode().splitlines()if s.startswith('ACTOR_PROC_CHECKS ')];assert counts==[20],counts
 report=dict(passed=True,VM_checks_passed=counts[0],VM_checks_total=20,percent=100,driver_sha256=sha(a.driver),assets_manifest_sha256=sha(a.assets/'manifest.json'),entry_sha256=hashlib.sha256(entry).hexdigest(),scope=__doc__,full_story_accepted=False)
 (a.output/'report.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps(report))
if __name__=='__main__':main()
