"""Missing/signature/version failures preserve preexisting raw recorder tracks.

Original568c10 with host file/vector ownership adapters, plus production native
raw recorder API. Not the userdata facade, arbitrary corruption or natural UI.
"""
import argparse,hashlib,json,struct,subprocess
from pathlib import Path
from native_practice_support import JSON_SERIALIZER
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

SCRIPT=JSON_SERIALIZER+r'''
local original=RetailReplayFailureState("valid.rep"),rows=[];
foreach(path in ["missing.rep","wrong_magic.rep","wrong_version.rep"]){
 local h=NativeReplayHost.Create();NativeReplayHost.Load(h,"valid.rep",1551210);
 NativeReplayHost.BeginPlay(h,0);NativeReplayHost.BeginPlay(h,1);
 NativeReplayHost.Next(h);NativeReplayHost.Next(h);
 local before=NativeReplayHost.Snapshot(h),failed=NativeReplayHost.Load(h,path,1551210),after=NativeReplayHost.Snapshot(h);
 local next=NativeReplayHost.Next(h),recovery=NativeReplayHost.Load(h,"valid.rep",1551210);
 NativeReplayHost.BeginPlay(h,0);NativeReplayHost.BeginPlay(h,1);local restarted=NativeReplayHost.Next(h);
 rows.append({name=path,loaded=failed!=null,unchanged=json(before)==json(after),before=before,after=after,next=next,recovery=recovery,restarted=restarted});
}
return json({original=original,native=rows});
'''

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
 p.add_argument('--source',type=Path,default=ROOT/'artifacts/replay-integrity-production/valid.rep')
 p.add_argument('--game',type=Path,default=Path(r'D:\Touhou-project\Game\th155-1.21b'));p.add_argument('--driver',type=Path,default=ROOT/'bin/th155-input.exe');a=p.parse_args()
 out=a.output.resolve();out.mkdir();original=a.game/'th155.exe';assert sha(original)=='fc6708094b53afa3c00584ecb6e9be14bbf57c2fcd568ef8017af27f8b8ee1f8'
 data=a.source.read_bytes();(out/'valid.rep').write_bytes(data);(out/'wrong_magic.rep').write_bytes(b'X'+data[1:]);(out/'wrong_version.rep').write_bytes(data[:5]+struct.pack('<I',1551211)+data[9:]);(out/'check.nut').write_bytes(SCRIPT.encode())
 cmd=[str(ROOT/'build/native/savedata-merge.exe'),str(original),str(out),'check.nut','full-loader'];run=subprocess.run(cmd,capture_output=True,timeout=15)
 (out/'stdout.json').write_bytes(run.stdout);(out/'stderr.txt').write_bytes(run.stderr);value=json.loads(run.stdout)if run.returncode==0 else None
 checks=dict(process=run.returncode==0,original_failure_preserves=bool(value)and len(value['original'])==3 and all(not x['loaded']and x['unchanged']for x in value['original']),
  native_failure_preserves=bool(value)and len(value['native'])==3 and all(not x['loaded']and x['unchanged']and x['before']==[[2,6,0],[2,4,0]]for x in value['native']),
  native_playback_continues=bool(value)and all(x['next']==[4,3]for x in value['native']),
  native_recovery=bool(value)and all(x['recovery']==dict(seed=155,game_mode=1)and x['restarted']==[1,0]for x in value['native']))
 prodscript=SCRIPT.replace('RetailReplayFailureState("valid.rep")','null').replace('return json({original=original,native=rows});','print("REPLAY_FAILURE_STATE "+json(rows)+"\\n");\n::AdvanceLocalBattle <- function(l,r,f){return "";};')
 (out/'battle_host.nut').write_bytes(prodscript.encode());(out/'physical.bin').write_bytes(b'TH155INP'+struct.pack('<II',1,0)+bytes(256))
 prod=subprocess.run([str(a.driver.resolve()),str(out),str(out/'physical.bin')],capture_output=True,timeout=15);(out/'production-stderr.txt').write_bytes(prod.stderr)
 events=[json.loads(line.split(b' ',1)[1])for line in prod.stderr.splitlines()if line.startswith(b'REPLAY_FAILURE_STATE ')]
 checks['stock_executable_exact']=prod.returncode==0 and bool(value)and events==[value['native']]
 report=dict(passed=all(checks.values()),scope=__doc__,checks=checks,rows=value,command=cmd,exitcode=run.returncode,
  source_replay_sha256=sha(a.source),original_sha256=sha(original),driver_sha256=sha(a.driver),oracle_sha256=sha(ROOT/'build/native/savedata-merge.exe'),
  oracle_source_sha256=sha(ROOT/'tests/native_savedata_merge_oracle.cpp'),verifier_sha256=sha(Path(__file__)),game_source_sha256=sha(ROOT/'src/native_replay_vm.cpp'))
 (out/'report.json').write_bytes((json.dumps(report,indent=2)+'\n').encode());print(json.dumps(report));return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
