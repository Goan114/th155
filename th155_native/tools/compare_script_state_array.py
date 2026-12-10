"""Compare ordered actor weak-reference arrays and tracked group membership/poses."""
import argparse,hashlib,json
from pathlib import Path
from compare_script_state_audit import capture


def read_array(path,partial):
 schemas,actors,_,_,errors=capture(path,partial);arrays={};children={};duplicates=[];records=[0,0]
 text=path.read_text('ascii');lines=text.splitlines()
 if text and not text.endswith('\n'):assert partial;lines=lines[:-1]
 for line in lines:
  w=line.split()
  if w[:1]==['AUDIT_ARRAY']:
   assert len(w)==6+int(w[5]);key=tuple(map(int,w[1:4]));value=(int(w[4]),tuple(map(int,w[6:])));target=arrays;index=0
  elif w[:1]==['AUDIT_ARRAY_CHILD']:
   assert len(w)>=11;key=tuple(map(int,w[1:5]));value=tuple(map(int,w[5:9]))+tuple(int(s,16)for s in w[9:11])+tuple(tuple(int(v,16)for v in s.split(':'))for s in w[11:]);target=children;index=1
  else:continue
  if key[0]<=0:continue
  records[index]+=1
  if key in target and target[key]!=value:duplicates.append((index,key))
  target[key]=value
 return dict(schemas=schemas,actors=actors,arrays=arrays,children=children,ambiguous=duplicates,records=records,errors=errors)


def structure(data,member):
 known={};expected=set();valid=True
 for key,(declared,ids)in sorted(data['arrays'].items()):
  actor=data['actors'].get(key)
  if actor is None:valid=False;continue
  valid &= declared==int(member in data['schemas'][actor[-1]])
  valid &= bool(declared)or not ids
  group=known.setdefault(key[1:],set())
  for value in ids:
   if value:group.add(value)
  valid &= group==set(range(1,max(group,default=0)+1))
  expected.update((*key,value)for value in group)
 return valid and set(data['arrays'])==set(data['actors'])and set(data['children'])==expected


def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['native','original','build-report','output']:p.add_argument('--'+name,type=Path,required=True)
 p.add_argument('--partial',action='store_true');a=p.parse_args();build=json.loads(a.build_report.read_text('utf8'));member=build['array_watch'];assert member
 n=read_array(a.native,a.partial);o=read_array(a.original,a.partial);keys=n['arrays'].keys()&o['arrays'].keys();child_keys=n['children'].keys()&o['children'].keys()
 array_diff=[dict(key=k,native=n['arrays'][k],original=o['arrays'][k])for k in sorted(keys)if n['arrays'][k]!=o['arrays'][k]]
 child_diff=[dict(key=k,native=n['children'][k],original=o['children'][k])for k in sorted(child_keys)if n['children'][k]!=o['children'][k]]
 checks=dict(nonempty_actual_children=bool(keys)and bool(child_keys),native_structure=structure(n,member),original_structure=structure(o,member),
  unique_native=n['records']==[len(n['arrays']),len(n['children'])],stable_original=not o['ambiguous'],same_parent_keys=n['arrays'].keys()==o['arrays'].keys(),
  same_child_keys=n['children'].keys()==o['children'].keys(),all_array_entries_equal=not array_diff,all_child_values_equal=not child_diff,
  no_instrumentation_error=not n['errors']and not o['errors'],child_field_count=all(len(s)==6+len(build.get('array_fields',[]))for data in [n,o]for s in data['children'].values()),
  primitive_child_fields=all(t in [0x05000002,0x05000004,0x01000008,0x01000001]for data in [n,o]for s in data['children'].values()for t,v in s[6:]),
  detached_pose_zero=all(s[0]or(not any(s[1:6])and all(v==(0x01000001,0)for v in s[6:]))for data in [n,o]for s in data['children'].values()))
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 result=dict(scope=__doc__,passed=not a.partial and all(checks.values()),partial=a.partial,checks=checks,member=member,parent_rows=len(keys),declared_array_rows=sum(n['arrays'][k][0]for k in keys),
  maximum_array_length=max((len(n['arrays'][k][1])for k in keys),default=0),child_rows=len(child_keys),attached_child_rows=sum(n['children'][k][0]for k in child_keys),
  array_mismatches=len(array_diff),child_mismatches=len(child_diff),first_array_mismatches=array_diff[:8],first_child_mismatches=child_diff[:8],
  child_fields=['group_attached','motion','take','key','x_binary32','y_binary32']+build.get('array_fields',[]),errors=n['errors']+o['errors'],
  input_sha256={str(f):sha(f)for f in [a.native,a.original,a.build_report]},verifier_sha256=sha(Path(__file__)),
  identity='Local ordinal assigned on first observation in parent array, preserving position; no address equality across processes.',
  limits=['Track references are weak in native, plain observer-owned addresses in original; no strong script references survive a sample.',
   'A child is read only while its original owning group cache still contains the same actor/script binding; absence is terminal for that track.',
   'Group removal is not proof of native or Squirrel object destructor timing. Whole-character behavior and pixels are separate requirements.'])
 a.output.write_text(json.dumps(result,indent=2)+'\n','utf8');print(json.dumps({k:result[k]for k in ['passed','partial','parent_rows','child_rows','array_mismatches','child_mismatches','first_array_mismatches','first_child_mismatches']}));return 0 if a.partial or result['passed']else 1


if __name__=='__main__':raise SystemExit(main())
