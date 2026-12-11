"""Pair complete replay payloads with bad/missing zlib checksum bytes.

Original5692a0/433060/54c680 metadata plus original568c10 track loader.
Host file, heap, VM and track/vector ownership adapters, not natural gameplay.
"""
import argparse,hashlib,json,struct,subprocess,zlib
from pathlib import Path
from native_practice_support import JSON_SERIALIZER
from check_native_savedata_merge import entries
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
 p.add_argument('--game',type=Path,default=Path(r'D:\Touhou-project\Game\th155-1.21b'));p.add_argument('--driver',type=Path);a=p.parse_args()
 out=a.output.resolve();out.mkdir();original=a.game/'th155.exe'
 assert sha(original)=='fc6708094b53afa3c00584ecb6e9be14bbf57c2fcd568ef8017af27f8b8ee1f8'
 def block(raw,mode):
  packed=zlib.compress(raw)
  if mode=='bad':packed=packed[:-1]+bytes([packed[-1]^0xff])
  if mode=='short':packed=packed[:-1]
  return struct.pack('<II',len(packed),len(raw))+packed
 metadata=dict(seed=155,game_mode=1);expected=[[1,2,4,8,16,32],[0,65535,3,12]]
 cases=dict(valid=('valid','valid'),header_bad=('bad','valid'),header_short=('short','valid'),tracks_bad=('valid','bad'),tracks_short=('valid','short'),both_bad=('bad','bad'))
 for name,(hm,tm)in cases.items():
  h=block(entries(metadata),hm)
  data=b'TFRP\0'+struct.pack('<II',1551210,len(h))+h+struct.pack('<I',2)+b''.join(block(struct.pack('<'+'H'*len(t),*t),tm)for t in expected)
  (out/(name+'.rep')).write_bytes(data)
 names=list(cases)+['missing']
 script=JSON_SERIALIZER+'''
local rows=[];
foreach(name in NAMES){
 local original=RetailReplayHeader(name+".rep",1551210),tracks=RetailReplayLoad(name+".rep",1551210);
 local native=NativeReplayHost.Header(name+".rep",1551210),r=NativeReplayHost.Create();
 local loaded=NativeReplayHost.Load(r,name+".rep",1551210),words=[];
 if(loaded!=null){NativeReplayHost.BeginPlay(r,0);NativeReplayHost.BeginPlay(r,1);
  for(local i=0;i<6;++i)words.append(NativeReplayHost.Next(r));}
 local headers=[];NativeReplayHost.EnumReplayHeaders(".","^"+name+"\\\\.rep$",1551210,headers);
 rows.append({name=name,original=original,original_tracks=tracks,native=native,load=loaded,words=words,headers=headers});
}
return json(rows);
'''.replace('NAMES',json.dumps(names))
 (out/'check.nut').write_bytes(script.encode());exe=ROOT/'build/native/savedata-merge.exe'
 command=[str(exe),str(original),str(out),'check.nut','full-loader'];run=subprocess.run(command,capture_output=True,timeout=15)
 (out/'stdout.json').write_bytes(run.stdout);(out/'stderr.txt').write_bytes(run.stderr)
 rows=json.loads(run.stdout)if run.returncode==0 else[]
 words=[[expected[0][i],expected[1][i]if i<len(expected[1])else 0]for i in range(6)]
 checks=dict(process=run.returncode==0,original_headers=len(rows)==len(names)and all(r['original']==metadata for r in rows[:-1]),
  original_track_loader=len(rows)==len(names)and all(r['original_tracks']['loaded']and r['original_tracks']['tracks']==expected for r in rows[:-1]),
  native_header_load_words=len(rows)==len(names)and all(r['native']==metadata and r['load']==metadata and r['words']==words for r in rows[:-1]),
  native_enumeration=len(rows)==len(names)and all(r['headers']==[dict(metadata,filename=r['name']+'.rep')]for r in rows[:-1]),
  missing_rejected=len(rows)==len(names)and rows[-1]['original']is None and not rows[-1]['original_tracks']['loaded']and rows[-1]['native']is None and rows[-1]['load']is None and rows[-1]['headers']==[])
 if a.driver and rows:
  prodscript=script.replace('RetailReplayHeader(name+".rep",1551210)','null').replace('RetailReplayLoad(name+".rep",1551210)','null').replace('return json(rows);','print("REPLAY_INTEGRITY "+json(rows)+"\\n");\n::AdvanceLocalBattle <- function(l,r,f){return "";};')
  (out/'battle_host.nut').write_bytes(prodscript.encode());(out/'physical.bin').write_bytes(b'TH155INP'+struct.pack('<II',1,0)+bytes(256))
  prod=subprocess.run([str(a.driver.resolve()),str(out),str(out/'physical.bin')],capture_output=True,timeout=15)
  (out/'production-stderr.txt').write_bytes(prod.stderr)
  events=[json.loads(line.split(b' ',1)[1])for line in prod.stderr.splitlines()if line.startswith(b'REPLAY_INTEGRITY ')]
  checks['stock_executable_exact']=prod.returncode==0 and len(events)==1 and len(events[0])==len(rows)and all(all(x[k]==y[k]for k in ['native','load','words','headers'])for x,y in zip(events[0],rows))
 report=dict(passed=all(checks.values()),scope=__doc__,checks=checks,rows=rows,command=command,exit_code=run.returncode,
  verifier_sha256=sha(Path(__file__)),source_sha256=sha(ROOT/'src/native_replay_vm.cpp'),oracle_source_sha256=sha(ROOT/'tests/native_savedata_merge_oracle.cpp'),oracle_sha256=sha(exe),original_sha256=sha(original),driver_sha256=sha(a.driver)if a.driver else None,
  inputs={x.name:sha(x)for x in out.iterdir()if x.suffix in ['.rep','.nut','.bin']})
 (out/'report.json').write_bytes((json.dumps(report,indent=2)+'\n').encode());print(json.dumps(dict(passed=report['passed'],checks=checks,exit_code=run.returncode,rows=rows)))
 return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
