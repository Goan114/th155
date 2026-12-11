"""Severely short replay headers: original rejection, old state and recovery."""
import argparse,hashlib,json,struct,subprocess
from pathlib import Path
from native_practice_support import JSON_SERIALIZER
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir()
 source=ROOT/'artifacts/replay-integrity-production/valid.rep';data=source.read_bytes();(out/'valid.rep').write_bytes(data)
 fixtures=dict(empty=b'',magic_only=b'TFRP',partial_version=data[:8])
 for n,raw in fixtures.items():(out/(n+'.rep')).write_bytes(raw)
 names=[n+'.rep'for n in fixtures]+['missing.rep'];script=JSON_SERIALIZER+'''
local names=NAMES,original=RetailReplayFailureState("valid.rep",names),rows=[];
foreach(path in names){
 local h=NativeReplayHost.Create();NativeReplayHost.Load(h,"valid.rep",1551210);
 NativeReplayHost.BeginPlay(h,0);NativeReplayHost.BeginPlay(h,1);NativeReplayHost.Next(h);NativeReplayHost.Next(h);
 local before=NativeReplayHost.Snapshot(h),header=NativeReplayHost.Header(path,1551210),loaded=NativeReplayHost.Load(h,path,1551210),after=NativeReplayHost.Snapshot(h);
 local next=NativeReplayHost.Next(h),recovered=NativeReplayHost.Load(h,"valid.rep",1551210);
 NativeReplayHost.BeginPlay(h,0);NativeReplayHost.BeginPlay(h,1);
 rows.append({path=path,header=header,loaded=loaded,preserved=json(before)==json(after),next=next,recovered=recovered,restarted=NativeReplayHost.Next(h)});
}
local headers=[];NativeReplayHost.EnumReplayHeaders(".","^(empty|magic_only|partial_version)\\\\.rep$",1551210,headers);
return json({original=original,native=rows,bad_enumeration=headers});
'''.replace('NAMES',json.dumps(names))
 (out/'check.nut').write_bytes(script.encode());exe=ROOT/'build/native/savedata-merge.exe';original=Path(r'D:\Touhou-project\Game\th155-1.21b\th155.exe')
 command=[str(exe),str(original),str(out),'check.nut','full-loader'];run=subprocess.run(command,capture_output=True,timeout=10)
 (out/'stdout.json').write_bytes(run.stdout);(out/'stderr.txt').write_bytes(run.stderr);value=json.loads(run.stdout)if run.returncode==0 else None
 checks=dict(process=run.returncode==0,original_rejects_and_preserves=bool(value)and len(value['original'])==4 and all(not r['loaded']and r['unchanged']for r in value['original']),
  native_rejects_and_preserves=bool(value)and len(value['native'])==4 and all(r['header']is None and r['loaded']is None and r['preserved']for r in value['native']),
  native_continuation_recovery=bool(value)and all(r['next']==[4,3]and r['recovered']==dict(seed=155,game_mode=1)and r['restarted']==[1,0]for r in value['native']),
  invalid_headers_not_listed=bool(value)and value['bad_enumeration']==[])
 prodscript=script.replace('RetailReplayFailureState("valid.rep",names)','null').replace('return json({original=original,native=rows,bad_enumeration=headers});','print("REPLAY_MALFORMED "+json({native=rows,bad_enumeration=headers})+"\\n");\n::AdvanceLocalBattle <- function(l,r,f){return "";};')
 (out/'battle_host.nut').write_bytes(prodscript.encode());(out/'physical.bin').write_bytes(b'TH155INP'+struct.pack('<II',1,0)+bytes(256))
 driver=ROOT/'bin/th155-input.exe';prod=subprocess.run([str(driver),str(out),str(out/'physical.bin')],capture_output=True,timeout=15);(out/'production-stderr.txt').write_bytes(prod.stderr)
 events=[json.loads(l.split(b' ',1)[1])for l in prod.stderr.splitlines()if l.startswith(b'REPLAY_MALFORMED ')]
 checks['stock_executable_exact']=prod.returncode==0 and bool(value)and events==[dict(native=value['native'],bad_enumeration=[])]
 report=dict(passed=all(checks.values()),checks=checks,scope=__doc__,value=value,command=command,source_sha256=sha(ROOT/'src/native_replay_vm.cpp'),oracle_sha256=sha(exe),driver_sha256=sha(driver),verifier_sha256=sha(Path(__file__)),fixtures={n+'.rep':sha(out/(n+'.rep'))for n in fixtures},original_sha256=sha(original))
 (out/'report.json').write_bytes((json.dumps(report,indent=2)+'\n').encode());print(json.dumps(dict(passed=report['passed'],checks=checks)));return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
