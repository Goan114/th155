"""Pair actual original typed-table writer/reader for nested empty arrays.

Original54cfc0/54c680 execute, with host VM/heap and bounded raw I/O. Compressed
wrapping is host zlib; this does not accept original compression or menu pixels.
"""
import argparse,hashlib,io,json,struct,subprocess,sys,zlib
from pathlib import Path
from native_practice_support import JSON_SERIALIZER
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from check_native_table import table as savedata_table
from replay_info import table as replay_table
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
ENCODE=r'''
local source={empty=[],after=17,nested=[[],{empty=[]},3],empty_table={}};
RetailEncodeTable("retail.raw",source);NativeEncodeTable("native.raw",source);
if(!NativeTableHost.Save("native.dat",source))throw "Native save failed";
return "encoded";
'''
DECODE=JSON_SERIALIZER+r'''
local a={},b={},c={},d={};
local original_used=RetailDecodeTable("retail.raw",a);
local native_loaded=NativeTableHost.Load("retail.dat",b,false);
local own_loaded=NativeTableHost.Load("native.dat",c,false);
local cross_used=RetailDecodeTable("native.raw",d);
return json({original_used=original_used,cross_used=cross_used,native_loaded=native_loaded,own_loaded=own_loaded,
 original=a,native=b,own=c,original_read_native=d});
'''
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--game',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--driver',type=Path);a=p.parse_args()
 out=a.output.resolve();out.mkdir();assert sha(a.game/'th155.exe')=='fc6708094b53afa3c00584ecb6e9be14bbf57c2fcd568ef8017af27f8b8ee1f8'
 command=[str(ROOT/'build/native/savedata-merge.exe'),str(a.game/'th155.exe'),str(out)]
 def run(name,script):
  (out/(name+'.nut')).write_text(script,'ascii');r=subprocess.run(command+[name+'.nut'],capture_output=True,text=True,timeout=30)
  (out/(name+'-stdout.txt')).write_text(r.stdout,'utf8');(out/(name+'-stderr.txt')).write_text(r.stderr,'utf8');return r
 first=run('encode',ENCODE);result=None;second=None
 if first.returncode==0:
  raw=(out/'retail.raw').read_bytes();packed=zlib.compress(raw);(out/'retail.dat').write_bytes(struct.pack('<I',len(packed))+packed);second=run('decode',DECODE)
  if second.returncode==0:result=json.loads(second.stdout)
 expected=dict(empty=[],after=17,nested=[[],dict(empty=[]),3],empty_table={})
 checks=dict(writer_ran=first.returncode==0,reader_ran=bool(second is not None and second.returncode==0),
  exact_original_encoded_bytes=bool(result)and(out/'native.raw').read_bytes()==(out/'retail.raw').read_bytes(),
  independent_original_roundtrip=bool(result)and result['original']==expected and result['original_used']==(out/'retail.raw').stat().st_size,
  native_reads_original=bool(result)and result['native_loaded']and result['native']==expected,
  native_reads_own=bool(result)and result['own_loaded']and result['own']==expected,
  original_reads_native=bool(result)and result['original_read_native']==expected and result['cross_used']==(out/'native.raw').stat().st_size)
 def normalize(v):
  if isinstance(v,dict):return{(k.decode('ascii')if isinstance(k,bytes)else k):normalize(x)for k,x in v.items()}
  if isinstance(v,list):return[normalize(x)for x in v]
  return v
 if result:
  rstream=io.BytesIO((out/'retail.raw').read_bytes());sstream=io.BytesIO((out/'retail.raw').read_bytes())
  checks['independent_python_readers']=replay_table(rstream)==expected and normalize(savedata_table(sstream))==expected and not rstream.read(1)and not sstream.read(1)
 production=None
 if a.driver and result:
  script=JSON_SERIALIZER+r'''local t={empty=[],after=17,nested=[[],{empty=[]},3],empty_table={}};
if(!NativeTableHost.Save("production.dat",t))throw "save failed";
local r={};local loaded=NativeTableHost.Load("retail.dat",r,false);
print("EMPTY_ARRAY_STATE "+json({loaded=loaded,state=r})+"\n");
::AdvanceLocalBattle <- function(l,r,f){return "";};'''
  (out/'battle_host.nut').write_text(script,'ascii');(out/'physical.bin').write_bytes(b'TH155INP'+struct.pack('<II',1,0)+bytes(256))
  cmd=[str(a.driver.resolve()),str(out),str(out/'physical.bin')];prod=subprocess.run(cmd,capture_output=True,timeout=30)
  (out/'production-stdout.txt').write_bytes(prod.stdout);(out/'production-stderr.txt').write_bytes(prod.stderr)
  events=[json.loads(l.split(b' ',1)[1])for l in prod.stderr.splitlines()if l.startswith(b'EMPTY_ARRAY_STATE ')]
  produced=(out/'production.dat').read_bytes()if(out/'production.dat').exists()else b''
  checks['stock_executable_interop']=prod.returncode==0 and events==[dict(loaded=True,state=expected)]and len(produced)>4 and zlib.decompress(produced[4:])==(out/'retail.raw').read_bytes()
  production=dict(command=cmd,driver_sha256=sha(a.driver),exit_code=prod.returncode)
 report=dict(passed=all(checks.values()),scope=__doc__,checks=checks,result=result,production=production,retail_sha256=sha(a.game/'th155.exe'),oracle_sha256=sha(ROOT/'build/native/savedata-merge.exe'),verifier_sha256=sha(Path(__file__)),source_sha256=sha(ROOT/'src/native_replay_vm.cpp'),input_and_streams={f.name:sha(f)for f in out.iterdir()if f.suffix in ['.raw','.dat','.nut']},original_bytes=(out/'retail.raw').stat().st_size if(out/'retail.raw').exists()else None,native_bytes=(out/'native.raw').stat().st_size if(out/'native.raw').exists()else None)
 (out/'report.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps({k:report[k]for k in ['passed','checks','original_bytes','native_bytes']}));return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
