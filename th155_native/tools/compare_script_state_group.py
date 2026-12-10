"""Compare ordered bounded owner-filtered particle snapshots, not child lifetimes."""
import argparse,hashlib,json,struct
from pathlib import Path


def read(path,partial):
 rows={};sizes={};unstable=[];errors=[];text=path.read_text('ascii');lines=text.splitlines()
 if text and not text.endswith('\n'):
  assert partial,'Truncated group record';lines=lines[:-1]
 for line in lines:
  w=line.split()
  if w[:1]==['AUDIT_ERROR']:errors.append(line)
  if w[:1]==['AUDIT_GROUP_SIZE']:
   assert len(w)==5;k=tuple(map(int,w[1:4]));value=int(w[4]);out=sizes
  elif w[:1]==['AUDIT_GROUP']:
   assert len(w)==16;k=tuple(map(int,w[1:5]));value=tuple(w[5:]);out=rows
  else:continue
  if k in out and out[k]!=value:unstable.append(k)
  out[k]=value
 return rows,sizes,unstable,errors


def describe(value):
 return dict(motion=int(value[0]),take=int(value[1]),key=int(value[2]),
  pose=[struct.unpack('<f',struct.pack('<I',int(v,16)))[0]for v in value[3:7]],slots=value[7:])if value else None


def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['native','original','build-report','output']:p.add_argument('--'+name,type=Path,required=True)
 p.add_argument('--partial',action='store_true');a=p.parse_args();build=json.loads(a.build_report.read_text('utf8'));config=build['group_watch']
 n,ns,nu,ne=read(a.native,a.partial);o,os,ou,oe=read(a.original,a.partial);keys=sorted(n.keys()&o.keys());mismatches=[k for k in keys if n[k]!=o[k]]
 expected={(c,s,r)for c in range(config['begin'],config['end']+1)for s in range(2)for r in range(2)}
 valid=lambda rows,sizes:set(rows)=={(*k,i)for k,size in sizes.items()for i in range(size)}
 checks=dict(nonempty=bool(keys),all_native_expected_sizes=set(ns)==expected,all_original_expected_sizes=set(os)==expected,
  complete_native_snapshot_indices=valid(n,ns),complete_original_snapshot_indices=valid(o,os),stable_records=not nu and not ou,
  no_instrumentation_errors=not ne and not oe,same_sizes=ns==os,same_keys=n.keys()==o.keys(),same_values=not mismatches,
  expected_motion=all(int(v[0])==config['motion']for rows in [n,o]for v in rows.values()))
 diffs=[dict(key=k,native=describe(n[k]),original=describe(o[k]))for k in mismatches[:8]]
 sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
 result=dict(scope=__doc__,passed=not a.partial and all(checks.values()),partial=a.partial,checks=checks,config=config,
  paired_rows=len(keys),mismatch_rows=len(mismatches),first_mismatches=diffs,missing=len(n.keys()-o.keys()),extra=len(o.keys()-n.keys()),
  unstable_native=nu[:4],unstable_original=ou[:4],errors=ne+oe,input_sha256={str(f):sha(f)for f in[a.native,a.original,a.build_report]},verifier_sha256=sha(Path(__file__)),
  limits=['Index is order within a single snapshot, not a persistent actor identity or destruction proof.','Only motion/take/key, raw x/y/vx/vy and selected script slots; opaque slots normalize to an opaque marker.',
   'Partial results are diagnosis only; full natural completion and independent actor/team comparisons are required for game acceptance.'])
 a.output.write_text(json.dumps(result,indent=2)+'\n','utf8');print(json.dumps({k:result[k]for k in['passed','partial','paired_rows','mismatch_rows','first_mismatches']}));return 0 if a.partial or result['passed']else 1


if __name__=='__main__':raise SystemExit(main())
