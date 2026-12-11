"""Original loader/reader pairing for bounded malformed savedata and recovery.

Host file/heap/VM adapters. Not arbitrary hostile inputs or all error behavior.
"""
import argparse,hashlib,json,struct,subprocess,zlib
from pathlib import Path
from native_practice_support import JSON_SERIALIZER
from check_native_savedata_merge import entries,typed
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def packed(raw):
 data=zlib.compress(raw);return struct.pack('<I',len(data))+data

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--driver',type=Path);a=p.parse_args()
 out=a.output.resolve();assert out.is_relative_to(ROOT/'artifacts');out.mkdir()
 fixtures=dict(valid=packed(entries(dict(value=73))),empty=b'',short=b'\0\0',invalid_zlib=struct.pack('<I',3)+b'bad',
  zero_tag=packed(bytes(4)),unknown_root=packed(struct.pack('<I',0x12345678)),
  missing_terminator=packed(entries(dict(value=73))[:-4]),partial_integer=packed(typed('value')+struct.pack('<I',0x05000002)+b'\x49'),
  noncanonical_bool=packed(typed('flag')+struct.pack('<I',0x01000008)+b'\x02'+typed(None)),
  unknown_value=packed(typed('value')+struct.pack('<I',0x12345678)+typed(None)))
 for name,data in fixtures.items():(out/(name+'.dat')).write_bytes(data)
 names=list(fixtures)+['missing'];script=JSON_SERIALIZER+'''
local rows=[];
foreach(name in NAMES){
 local original={value=7,flag=false,keep=8},native={value=7,flag=false,keep=8};
 local a=RetailLoadFile(name+".dat",original),b=NativeTableHost.Load(name+".dat",native,false);
 local originalBefore=clone original,nativeBefore=clone native;
 local c=RetailLoadFile("valid.dat",original),d=NativeTableHost.Load("valid.dat",native,false);
 rows.append({name=name,original_return=a,native_return=b,original=originalBefore,native=nativeBefore,original_recovered=c,native_recovered=d,original_after=original,native_after=native});
}
return json(rows);
'''.replace('NAMES',json.dumps(names))
 (out/'check.nut').write_bytes(script.encode());exe=ROOT/'build/native/savedata-merge.exe';original=Path(r'D:\Touhou-project\Game\th155-1.21b\th155.exe')
 assert sha(original)=='fc6708094b53afa3c00584ecb6e9be14bbf57c2fcd568ef8017af27f8b8ee1f8'
 command=[str(exe),str(original),str(out),'check.nut','full-loader'];run=subprocess.run(command,capture_output=True,timeout=10)
 (out/'stdout.json').write_bytes(run.stdout);(out/'stderr.txt').write_bytes(run.stderr);rows=json.loads(run.stdout)if run.returncode==0 else[]
 def expected(name):return dict(value=73 if name in ['valid','missing_terminator','partial_integer']else 7,flag=name=='noncanonical_bool',keep=8)
 checks=dict(process=run.returncode==0,all_cases=len(rows)==len(names),
  original_contract=len(rows)==len(names)and all(r['original_return']==(r['name']!='missing')and r['original']==expected(r['name'])for r in rows),
  native_exact=len(rows)==len(names)and all(r['native_return']==r['original_return']and r['native']==r['original']for r in rows),
  original_recovers=len(rows)==len(names)and all(r['original_recovered']and r['original_after']==dict(value=73,flag=r['name']=='noncanonical_bool',keep=8)for r in rows),
  native_recovers=len(rows)==len(names)and all(r['native_recovered']==r['original_recovered']and r['native_after']==r['original_after']for r in rows))
 if a.driver and rows:
  prodscript=script.replace('RetailLoadFile(name+".dat",original)','false').replace('RetailLoadFile("valid.dat",original)','false').replace('return json(rows);','print("SAVEDATA_MALFORMED "+json(rows)+"\\n");\n::AdvanceLocalBattle <- function(l,r,f){return "";};')
  (out/'battle_host.nut').write_bytes(prodscript.encode());(out/'physical.bin').write_bytes(b'TH155INP'+struct.pack('<II',1,0)+bytes(256))
  prod=subprocess.run([str(a.driver.resolve()),str(out),str(out/'physical.bin')],capture_output=True,timeout=15);(out/'production-stderr.txt').write_bytes(prod.stderr)
  events=[json.loads(line.split(b' ',1)[1])for line in prod.stderr.splitlines()if line.startswith(b'SAVEDATA_MALFORMED ')]
  checks['production_exact']=prod.returncode==0 and len(events)==1 and len(events[0])==len(rows)and all(all(x[k]==y[k]for k in ['native_return','native','native_recovered','native_after'])for x,y in zip(events[0],rows))
 report=dict(passed=all(checks.values()),scope=__doc__,checks=checks,rows=rows,command=command,original_sha256=sha(original),oracle_sha256=sha(exe),verifier_sha256=sha(Path(__file__)),source_sha256=sha(ROOT/'src/native_replay_vm.cpp'),driver_sha256=sha(a.driver)if a.driver else None)
 (out/'report.json').write_bytes((json.dumps(report,indent=2)+'\n').encode());print(json.dumps(dict(passed=report['passed'],checks=checks,rows=rows)));return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
