"""Compare canonical actor-slot summaries; opaque references are not dereferenced."""
import argparse,hashlib,json
from pathlib import Path


def capture(path,partial=False):
    schemas={};rows={};ambiguous=[];records=0;errors=[];text=path.read_text('ascii',errors='strict');lines=text.splitlines()
    if text and not text.endswith('\n'):
        assert partial,'Truncated final audit record';lines=lines[:-1]
    for line in lines:
        w=line.split()
        if w[:1]==['AUDIT_ERROR']:errors.append(line)
        if w[:1]==['AUDIT_SCHEMA']:
            assert len(w)==3+int(w[2]);names=tuple(bytes.fromhex(x).decode('ascii')for x in w[3:])
            assert w[1]not in schemas or schemas[w[1]]==names;schemas[w[1]]=names
        if w[:1]==['AUDIT']:
            assert len(w)==10
            if int(w[1])<=0:continue
            key=tuple(map(int,w[1:4]));value=tuple(w[4:]);records+=1
            if key in rows and rows[key]!=value:ambiguous.append(key)
            rows[key]=value
    return schemas,rows,ambiguous,records,errors


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--native',type=Path,required=True);p.add_argument('--original',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--partial',action='store_true')
    a=p.parse_args();ns,n,na,nr,ne=capture(a.native,a.partial);os,o,oa,orr,oe=capture(a.original,a.partial);keys=sorted(n.keys()&o.keys());diff=[];schema_diff=[]
    for key in keys:
        if n[key]!=o[key]and len(diff)<12:diff.append(dict(key=key,native=n[key],original=o[key]))
    for key in keys:
        nh,oh=n[key][-1],o[key][-1]
        if nh!=oh and not any(d['native_hash']==nh and d['original_hash']==oh for d in schema_diff):
            schema_diff.append(dict(native_hash=nh,original_hash=oh,native_only=sorted(set(ns[nh])-set(os[oh])),original_only=sorted(set(os[oh])-set(ns[nh]))))
    missing=sorted(n.keys()-o.keys());extra=sorted(o.keys()-n.keys());equal=sum(n[k]==o[k]for k in keys)
    checks=dict(nonempty=bool(keys),same_schemas=not schema_diff,same_rows=equal==len(keys),unique_native=nr==len(n),stable_original=not oa,complete_key_set=not missing and not extra,no_instrumentation_error=not ne and not oe)
    result=dict(passed=not a.partial and all(checks.values()),scope=__doc__,checks=checks,partial=a.partial,native_rows=len(n),original_rows=len(o),paired_rows=len(keys),equal_rows=equal,mismatch_rows=len(keys)-equal,
        first_mismatches=diff,schema_differences=schema_diff,missing_rows=len(missing),extra_rows=len(extra),missing=missing[:8],extra=extra[:8],ambiguous_original=oa[:8],
        fields_by_schema={h:len(v)for h,v in ns.items()},paired_field_slots=sum(int(n[k][0])for k in keys),instrumentation_errors=ne+oe,hash_algorithm='FNV-1a64 canonical field name/type/value stream; references normalize to opaque, null and numeric types retained',
        input_sha256={str(f):hashlib.sha256(f.read_bytes()).hexdigest()for f in [a.native,a.original]},verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        limits=['Digest equality is not a byte-by-byte field dump or proof for opaque object/table contents.','Exact original actor/team comparisons and native observer transparency are separate required gates.'])
    a.output.write_bytes((json.dumps(result,indent=2)+'\n').encode());print(json.dumps({k:result[k]for k in ['passed','partial','paired_rows','mismatch_rows','schema_differences','first_mismatches']}));return 0 if a.partial or result['passed']else 1
if __name__=='__main__':raise SystemExit(main())
