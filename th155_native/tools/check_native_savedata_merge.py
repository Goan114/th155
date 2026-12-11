"""Pair original recursive savedata merging, identity and null-slot behavior.

Original54c680 runs unchanged; raw data, VM API and allocation are host fixtures.
This is a component check, not original decompression or natural startup.
"""
import argparse,hashlib,json,struct,subprocess,zlib
from pathlib import Path
from native_practice_support import JSON_SERIALIZER
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
METHOD=object()
def typed(v):
 if v is METHOD:return struct.pack('<I',0x08000100)
 if v is None:return struct.pack('<I',0x01000001)
 if isinstance(v,bool):return struct.pack('<IB',0x01000008,v)
 if isinstance(v,int):return struct.pack('<Ii',0x05000002,v)
 if isinstance(v,float):return struct.pack('<If',0x05000004,v)
 if isinstance(v,str):
  b=v.encode('ascii');return struct.pack('<II',0x08000010,len(b))+b
 if isinstance(v,list):return struct.pack('<II',0x08000040,len(v))+(entries(dict(enumerate(v)))if v else b'')
 return struct.pack('<I',0x0a000020)+entries(v)
def entries(v):return b''.join(typed(k)+typed(x)for k,x in v.items())+typed(None)
SCRIPT=JSON_SERIALIZER+r'''
local seed=function(){local t={keep=17,arr=[10,20,30],nullValue=8,tableWrong=7,arrayWrong="old"};
 t.setdelegate({nested={keep=21,changed=1,Run=function(){return 42;}}});return t;};
local snapshot=function(t,n,a){return {keep=t.keep,nested=t.nested,arr=t.arr.slice(0),nullValue=t.nullValue,tableWrong=t.tableWrong,arrayWrong=t.arrayWrong,
 table_identity=t.nested==n,array_identity=t.arr==a,owns_nested=t.rawin("nested"),method_value=("Run"in t.nested)?t.nested.Run():null};};
// The JSON helper only needs supported state, never serialize live methods.
local clean=function(s){local n=s.nested,copy={};foreach(k,v in n)if(typeof v!="function")copy[k] <- v;s.nested=copy;return s;};
local original=seed(),native=seed(),on=original.nested,oa=original.arr,nn=native.nested,na=native.arr;
local rows=[];
foreach(name in ["fixture","grow","nulls"]){
 local consumed=RetailDecodeTable(name+".raw",original);
 local loaded=NativeTableHost.Load(name+".dat",native,false);
 rows.append({name=name,consumed=consumed,loaded=loaded,original=clean(snapshot(original,on,oa)),native=clean(snapshot(native,nn,na))});
}
foreach(path in ["missing.dat","directory.dat"]){
 local a=RetailLoadMissing(path),b=NativeTableHost.Load(path,native,false);
 rows.append({name=path,original_return=a,native_return=b,original=clean(snapshot(original,on,oa)),native=clean(snapshot(native,nn,na))});
}
return json(rows);
'''
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--game',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--driver',type=Path);a=p.parse_args()
 out=a.output.resolve();out.mkdir();assert sha(a.game/'th155.exe')=='fc6708094b53afa3c00584ecb6e9be14bbf57c2fcd568ef8017af27f8b8ee1f8'
 fixtures=dict(fixture=dict(nested=dict(changed=2,newValue=True,Run=METHOD),arr=[99],nullValue=None,tableWrong=dict(value=5),arrayWrong=[1,2]),grow=dict(arr=[1,2,3,4],nested=dict(changed=3)),nulls=dict(arr=[None,9,None],nested=None,nullValue=None))
 for name,values in fixtures.items():
  raw=entries(values);packed=zlib.compress(raw);(out/(name+'.raw')).write_bytes(raw);(out/(name+'.dat')).write_bytes(struct.pack('<I',len(packed))+packed)
 (out/'directory.dat').mkdir();(out/'check.nut').write_text(SCRIPT,'ascii')
 command=[str(ROOT/'build/native/savedata-merge.exe'),str(a.game/'th155.exe'),str(out),'check.nut'];run=subprocess.run(command,capture_output=True,text=True,timeout=30)
 (out/'stdout.json').write_text(run.stdout,'utf8');(out/'stderr.txt').write_text(run.stderr,'utf8');result=json.loads(run.stdout)if run.returncode==0 else None
 checks=dict(process=run.returncode==0,all_bytes_consumed=bool(result)and all(row['consumed']==(out/(row['name']+'.raw')).stat().st_size for row in result[:3]),native_load_success=bool(result)and all(row['loaded']for row in result[:3]),exact_merge=bool(result)and all(row['original']==row['native']for row in result),open_failures=bool(result)and all(row['original_return']==row['native_return']==False for row in result[3:]),defaults_and_references_retained=bool(result)and all(row['native']['table_identity']and row['native']['array_identity']and row['native']['method_value']==42 and row['native']['nested']['keep']==21 and row['native']['nullValue']==8 for row in result))
 checks['independent_array_snapshots']=bool(result)and[row['original']['arr']for row in result[:3]]==[[99,20,30],[1,2,3,4],[1,9,3,4]]
 production=None
 if a.driver:
  script=SCRIPT.replace('RetailDecodeTable(name+".raw",original)','0').replace('RetailLoadMissing(path)','false')
  script=script.replace('return json(rows);','print("SAVEDATA_STATE "+json(rows)+"\\n");\n::AdvanceLocalBattle <- function(l,r,f){return "";};')
  (out/'battle_host.nut').write_text(script,'ascii');(out/'physical.bin').write_bytes(b'TH155INP'+struct.pack('<II',1,0)+bytes(256))
  cmd=[str(a.driver.resolve()),str(out),str(out/'physical.bin')];prod=subprocess.run(cmd,capture_output=True,timeout=30)
  (out/'production-stdout.txt').write_bytes(prod.stdout);(out/'production-stderr.txt').write_bytes(prod.stderr)
  events=[json.loads(l.split(b' ',1)[1])for l in prod.stderr.splitlines()if l.startswith(b'SAVEDATA_STATE ')]
  checks['stock_executable_exact_merge']=prod.returncode==0 and len(events)==1 and bool(result)and all(v['native']==expected['original']for v,expected in zip(events[0],result))and len(events[0])==len(result)and all(v.get('loaded',True)and v.get('native_return',False)==False for v in events[0])
  production=dict(command=cmd,exit_code=prod.returncode,driver_sha256=sha(a.driver),events=events)
 report=dict(passed=all(checks.values()),scope=__doc__,checks=checks,result=result,production=production,command=command,exit_code=run.returncode,retail_exe_sha256=sha(a.game/'th155.exe'),oracle_sha256=sha(ROOT/'build/native/savedata-merge.exe'),verifier_sha256=sha(Path(__file__)),source_sha256=sha(ROOT/'src/native_replay_vm.cpp'),inputs={f.name:sha(f)for f in out.iterdir()if f.suffix in ['.raw','.dat','.nut']and f.is_file()})
 (out/'report.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps({k:report[k]for k in ['passed','exit_code','checks','result']}));return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
