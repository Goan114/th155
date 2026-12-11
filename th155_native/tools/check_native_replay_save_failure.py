"""Compare original Save return values and real native host failure/recovery.

Mapped retail568f60 uses host fopen_s/fwrite/fclose and a host-encoded metadata
block. Native executes the complete production replay host. No menu/pixel claim.
"""
import argparse,hashlib,json,shutil,struct,subprocess
from pathlib import Path
from native_practice_support import JSON_SERIALIZER
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
SCRIPT=JSON_SERIALIZER+r'''
::manbow <- {};::NativeReplayMode <- true;::config <- {};::network <- {inst=null};
dofile("replay_host.nut")(null);
local recorder=manbow.InputRecorder();recorder.userdata={game_mode=1,seed=155};
local result=[];
foreach(path in ["missing/owned.rep","directory.rep","locked.rep"]){
 local original=RetailSave(path,1551210,recorder.userdata),native=null,error=null;
 try{native=recorder.Save(path,1551210);}catch(e){error=e;}
 result.append({name=path,original=original,native=native,script_error=error});
}
local original=RetailSave("original-success.rep",1551210,recorder.userdata);
local native=recorder.Save("native-success.rep",1551210);
local loaded=recorder.Load("native-success.rep",1551210);
result.append({name="recovery",original=original,native=native,loaded=loaded,seed=recorder.userdata.seed});
return json(result);
'''
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--game',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--driver',type=Path);a=p.parse_args()
 out=a.output.resolve();out.mkdir();assert sha(a.game/'th155.exe')=='fc6708094b53afa3c00584ecb6e9be14bbf57c2fcd568ef8017af27f8b8ee1f8'
 (out/'directory.rep').mkdir();locked=out/'locked.rep';locked.write_bytes(b'owned marker');locked.chmod(0o444)
 for name in ['ce73305a.bin','title-GetVersionString.bin']:shutil.copyfile(ROOT/'build/prepared-resources'/name,out/name)
 shutil.copyfile(ROOT/'src/replay_host.nut',out/'replay_host.nut');(out/'native-session.nut').write_text('return {save_mode=0};\n','ascii');(out/'check.nut').write_text(SCRIPT,'ascii')
 cmd=[str(ROOT/'build/native/replay-save-failure.exe'),str(a.game/'th155.exe'),str(out),'check.nut']
 try:run=subprocess.run(cmd,capture_output=True,text=True,timeout=30)
 finally:locked.chmod(0o666)
 (out/'stdout.json').write_text(run.stdout,'utf8');(out/'stderr.txt').write_text(run.stderr,'utf8')
 rows=json.loads(run.stdout)if run.returncode==0 else[]
 for row in rows:
  row['passed']=row['original']==row['native']and(row.get('script_error')is None)
 checks=dict(process=run.returncode==0,return_pairs=len(rows)==4 and all(r['passed']for r in rows),
  original_false_on_open_failure=len(rows)==4 and all(r['original']is False for r in rows[:3]),
  marker_retained=locked.read_bytes()==b'owned marker',
  byte_exact_zero_track_save=(out/'original-success.rep').exists()and(out/'original-success.rep').read_bytes()==(out/'native-success.rep').read_bytes(),
  reuse_after_failure=len(rows)==4 and rows[-1]['loaded']and rows[-1]['seed']==155)
 production=None
 if a.driver:
  # Golden false/true values are independently established above by568f60.
  # This second run checks the actual stock executable's linked replay service.
  script=SCRIPT.replace('RetailSave(path,1551210,recorder.userdata)','false').replace('RetailSave("original-success.rep",1551210,recorder.userdata)','true')
  script=script.replace('return json(result);','print("SAVE_FAILURE_STATE "+json(result)+"\\n");\n::AdvanceLocalBattle <- function(l,r,f){return "";};')
  (out/'battle_host.nut').write_text(script,'ascii');(out/'physical.bin').write_bytes(b'TH155INP'+struct.pack('<II',1,0)+bytes(256))
  command=[str(a.driver.resolve()),str(out),str(out/'physical.bin')];locked.chmod(0o444)
  try:prod=subprocess.run(command,capture_output=True,timeout=30)
  finally:locked.chmod(0o666)
  (out/'production-stdout.txt').write_bytes(prod.stdout);(out/'production-stderr.txt').write_bytes(prod.stderr)
  events=[json.loads(l.split(b' ',1)[1])for l in prod.stderr.splitlines()if l.startswith(b'SAVE_FAILURE_STATE ')]
  production=dict(command=command,driver_sha256=sha(a.driver),exit_code=prod.returncode,events=events)
  expected=[{k:v for k,v in row.items()if k!='passed'}for row in rows]
  checks['stock_executable_same_results']=prod.returncode==0 and events==[expected]and b'AN ERROR HAS OCCURED'not in prod.stderr
 report=dict(passed=all(checks.values()),scope=__doc__,checks=checks,rows=rows,completed=sum(bool(r['passed'])for r in rows),total=4,command=cmd,exit_code=run.returncode,
  executable_sha256=sha(ROOT/'build/native/replay-save-failure.exe'),retail_sha256=sha(a.game/'th155.exe'),verifier_sha256=sha(Path(__file__)),
  sources={n:sha(ROOT/n)for n in ['src/native_replay_vm.cpp','src/replay_host.nut','tests/native_replay_save_failure_oracle.cpp']},
  production=production,natural_flow_accepted=False,retail_metadata_encoding_accepted=False,full_disk_or_flush_error_accepted=False)
 (out/'report.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps({k:report[k]for k in ['passed','completed','total','checks']}));return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
