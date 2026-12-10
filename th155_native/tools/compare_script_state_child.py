"""Compare a bounded declared child-reference view; null outside scope is not release proof."""
import argparse,hashlib,json
from pathlib import Path
from compare_script_state_audit import capture


def children(path,fields,partial):
 text=path.read_text('ascii');lines=text.splitlines();values={};unstable=[];records=0
 if text and not text.endswith('\n'):
  assert partial,'Truncated child row';lines=lines[:-1]
 for line in lines:
  c=line.split()
  if c[:1]!=['AUDIT_CHILD']:continue
  assert len(c)==6+len(fields)
  if int(c[1])<=0:continue
  key=tuple(map(int,c[1:4]));row=tuple(map(int,c[4:6]))+tuple(tuple(int(x,16)for x in t.split(':'))for t in c[6:]);records+=1
  if key in values and values[key]!=row:unstable.append(key)
  values[key]=row
 return values,unstable,records


def poses(path,partial):
 text=path.read_text('ascii');lines=text.splitlines();values={};unstable=[];records=0
 if text and not text.endswith('\n'):
  assert partial,'Truncated child pose';lines=lines[:-1]
 for line in lines:
  c=line.split()
  if c[:1]!=['AUDIT_CHILD_POSE']:continue
  assert len(c)==12
  if int(c[1])<=0:continue
  key=tuple(map(int,c[1:4]));row=tuple(map(int,c[4:8]))+tuple(int(v,16)for v in c[8:]);records+=1
  if key in values and values[key]!=row:unstable.append(key)
  values[key]=row
 return values,unstable,records


def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['native','original','build-report','output']:p.add_argument('--'+n,type=Path,required=True)
 p.add_argument('--partial',action='store_true');a=p.parse_args();build=json.loads(a.build_report.read_text('utf8'));descriptor=build['child_watch'];fields=descriptor['fields'];assert descriptor['owner_motion']!=0 and fields
 _,n,_,_,ne=capture(a.native,a.partial);_,o,_,_,oe=capture(a.original,a.partial);nc,nu,nr=children(a.native,fields,a.partial);oc,ou,orr=children(a.original,fields,a.partial);keys=sorted(nc.keys()&oc.keys());diff=[dict(key=k,native=nc[k],original=oc[k])for k in keys if nc[k]!=oc[k]]
 checks=dict(nonempty=bool(keys),all_native_actor_keys=set(nc)==set(n),all_original_actor_keys=set(oc)==set(o),same_complete_key_set=set(nc)==set(oc),unique_native=nr==len(nc),stable_original=not ou,no_instrumentation_error=not ne and not oe,all_exact_words_equal=not diff,
  valid_presence=all(row[0]in[0,1]and row[1]in[0,1]and(row[0]or not row[1])for row in list(nc.values())+list(oc.values())),
  only_primitive_child_fields=all(v[0]in[0x05000002,0x05000004,0x01000008,0x01000001]for row in list(nc.values())+list(oc.values())for v in row[2:]))
 np,npu,npr=poses(a.native,a.partial);op,opu,opr=poses(a.original,a.partial);pose_diff=[dict(key=k,native=np[k],original=op[k])for k in sorted(np.keys()&op.keys())if np[k]!=op[k]]
 if np or op:checks.update(complete_pose_keys=set(np)==set(nc)==set(op),stable_pose=not npu and not opu and npr==len(np),all_pose_words_match=not pose_diff,valid_pose_presence=all(v[0]in[0,1]and(not v[0]or children[k][1])for values,children in [(np,nc),(op,oc)]for k,v in values.items()))
 active=[k for k in keys if nc[k][1]];eligible=[k for k in keys if nc[k][0]];sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
 result=dict(passed=not a.partial and all(checks.values()),partial=a.partial,scope=__doc__,descriptor=descriptor,checks=checks,paired_rows=len(keys),eligible_rows=len(eligible),present_rows=len(active),active_primitive_values=len(active)*len(fields),first_present=active[0]if active else None,last_present=active[-1]if active else None,mismatch_rows=len(diff),first_mismatches=diff[:12],missing=len(nc.keys()-oc.keys()),extra=len(oc.keys()-nc.keys()),ambiguous_original=ou[:8],input_sha256={str(f):sha(f)for f in[a.native,a.original,a.build_report]},verifier_sha256=sha(Path(__file__)),limits=['Only the selected parent motion/member and primitive child slots. Missing/out-of-scope reference is not evidence of native object destruction.','Object identity, other child fields, complete original playback, actor/team comparison and pixels require separate gates.'])
 result.update(pose_rows=len(np.keys()&op.keys()),present_pose_rows=sum(v[0]for v in np.values()),pose_mismatches=len(pose_diff),first_pose_mismatches=pose_diff[:8])
 a.output.write_bytes((json.dumps(result,indent=2)+'\n').encode());print(json.dumps({k:result[k]for k in ['passed','partial','paired_rows','present_rows','mismatch_rows','pose_mismatches','first_mismatches']}));return 0 if a.partial or result['passed']else 1


if __name__=='__main__':raise SystemExit(main())
