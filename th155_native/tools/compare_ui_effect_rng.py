"""Compare complete cold effect RNG histories, including semantic consumers.

Separate generator correctness from callback timing and concurrent assignment.
Never substitute random values, particle fields or captured rendering inputs.
"""
import argparse,collections,hashlib,json,struct,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['original','native','output']:p.add_argument('--'+name,type=lambda v:Path(v).resolve(),required=True)
 a=p.parse_args();assert not a.output.exists()
 reference=json.loads((a.original/'reference/capture.json').read_text('utf8'))
 last=a.original/'reference'/reference['cases'][-1]['name']/'draw'
 begin=a.original/'rng/random-begin.bin';b=begin.read_bytes();assert b[:8]==b'TH155RNB'
 count,cursor,present=struct.unpack_from('<3I',b,8);assert count==24 and present==cursor==0 and len(b)==20+count*2504
 identities={struct.unpack_from('<I',b,20+i*2504)[0]:i for i in range(count)}
 initial_indices=[struct.unpack_from('<I',b,20+i*2504+4+2496)[0]for i in range(count)]
 assert initial_indices==[624]*count,'Capture missed earlier generator consumption.'
 raw=list(struct.iter_unpack('<7I',(last/'random-trace.bin').read_bytes()))
 data=(last/'random-consumers.bin').read_bytes();assert data[:8]==b'TH155RNC'
 n,stride=struct.unpack_from('<2I',data,8);assert stride==48 and n==len(raw)<16384
 consumers=[list(r)for r in struct.iter_unpack('<12I',data[16:])];assert len(consumers)==n
 owners=collections.defaultdict(set)
 for r in consumers:
  if r[8]:owners[r[0],r[2]].add((r[3],r[4]))
 inferred=0
 for event,r in enumerate(consumers):
  if r[8]:continue
  assert raw[event][1]in [0x50bb43,0x51996c]and r[11]==0x4e9884
  found=owners[r[0],r[9]-0x44];assert len(found)==1
  r[3],r[4]=next(iter(found));r[8]=6;inferred+=1
 original=[dict(serial=i,frame=r[0]+1,root=r[4],stage=r[8],point=r[1],slot=r[5],age=r[7],phase=r[6],generator=identities[t[2]],index=t[3],low=t[5],high=t[6],caller=t[1],thread=t[0])for i,(r,t)in enumerate(zip(consumers,raw))]
 data=(a.native/'random-native.bin').read_bytes();assert data[:8]==b'TH155NRT'
 n,stride,overflow,seed,generators,frames=struct.unpack_from('<6I',data,8)
 assert not overflow and stride==60 and len(data)==32+n*stride and generators==24 and seed==reference['initial_effect_seed']
 fields=['serial','frame','thread','root','stage','point','slot','age','phase','generator','index','cursor','low','high','caller']
 native=[dict(zip(fields,r))for r in struct.iter_unpack('<15I',data[32:])]
 assert [r['serial']for r in native]==list(range(n))
 producer=json.loads((a.native/'report.json').read_text('utf8'))
 assert producer['all_updates']and producer['private_files_restored']and producer['frames']==frames
 def signature(r):return tuple(r[k]for k in ['generator','index','low','high'])
 first_raw=next((dict(call=i+1,original=x,native=y)for i,(x,y)in enumerate(zip(original,native))if signature(x)!=signature(y)),None)
 first_consumer=next((dict(call=i+1,original=x,native=y)for i,(x,y)in enumerate(zip(original,native))if any(x[k]!=y[k]for k in ['frame','root','stage'])),None)
 def streams(rows):
  result=collections.defaultdict(list)
  for r in rows:result[r['generator']].append((r['index'],r['low'],r['high']))
  return result
 left,right=streams(original),streams(native);stream_mismatches=[]
 for g in range(24):
  for i,(x,y)in enumerate(zip(left[g],right[g])):
   if x!=y:stream_mismatches.append(dict(generator=g,draw=i,original=x,native=y));break
 def operations(rows):
  births=collections.Counter();identity={};seen={};result=collections.defaultdict(list)
  for r in rows:
   key=(r['root'],r['point']);stage=r['stage']
   if stage==1 and seen.get(key)!=r['frame']:
    births[r['root']]+=1;identity[key]=births[r['root']];seen[key]=r['frame']
   point=identity.get(key,-1)if stage in [1,2]else r['slot']if stage==3 else -1
   operation=(r['frame'],r['root'],stage,point,r['age']if stage==2 else 0,r['phase']if stage==2 else 0)
   result[operation].append(signature(r))
  return result
 lop,rop=operations(original),operations(native);opdiff=[]
 for key in sorted(set(lop)|set(rop)):
  if lop.get(key)!=rop.get(key):opdiff.append(dict(operation=key,original=lop.get(key),native=rop.get(key)))
 oracle=ROOT/'build/native/effect-window-trace.exe'
 check=subprocess.run([str(oracle),str(begin),str(last/'random-trace.bin'),str(last/'effect-state.bin')],capture_output=True,timeout=15)
 assert check.returncode==0,check.stderr
 report=dict(scope=__doc__,original_calls=len(original),native_calls=len(native),initial_seed=seed,all_24_initial_indices=initial_indices,original_history_starts_before_any_draw=True,
  original_returns_and_final_24_states_verified=True,oracle_stdout=check.stdout.decode('ascii'),oracle_sha256=sha(oracle),
  first_raw_sequence_mismatch=first_raw,first_frame_root_stage_mismatch=first_consumer,per_generator_stream_mismatches=stream_mismatches,
  original_generator_counts=[len(left[g])for g in range(24)],native_generator_counts=[len(right[g])for g in range(24)],
  logical_operations=len(lop),logical_operation_differences=len(opdiff),first_logical_operation_differences=opdiff[:8],
  emitter_texture_requests_resolved=inferred,producer=producer,
  passed=len(original)==len(native)and first_raw is None and first_consumer is None and not opdiff,
  reference_sha256={p.name:sha(p)for p in [begin,last/'random-trace.bin',last/'random-consumers.bin',last/'effect-state.bin']},native_trace_sha256=sha(a.native/'random-native.bin'),verifier_sha256=sha(Path(__file__)))
 a.output.write_text(json.dumps(report,indent=2)+'\n','utf8')
 print(json.dumps({k:report[k]for k in ['original_calls','native_calls','logical_operations','logical_operation_differences','passed']}))
 if first_consumer:print('First frame/root/stage mismatch at call',first_consumer['call'])
 return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
