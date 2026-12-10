"""Compare complete bounded actor array words; opaque entries prove presence only."""
import argparse, hashlib, json
from pathlib import Path
from compare_script_state_audit import capture


def read_values(path, partial=False):
    text=path.read_text('ascii');lines=text.splitlines();rows={};ambiguous=[];records=0
    if text and not text.endswith('\n'):
        assert partial,'Truncated value-array record';lines=lines[:-1]
    for line in lines:
        v=line.split()
        if v[:1]!=['AUDIT_VALUES']:continue
        assert len(v)>=7 and len(v)==7+int(v[6])
        if int(v[1])<=0:continue
        key=(*map(int,v[1:4]),bytes.fromhex(v[4]).decode('ascii'))
        value=(int(v[5]),tuple(tuple(int(x,16)for x in item.split(':'))for item in v[7:]))
        assert value[0]in[0,1]and len(value[1])<=256 and (value[0]or not value[1])
        records+=1
        if key in rows and rows[key]!=value:ambiguous.append(key)
        rows[key]=value
    return rows,ambiguous,records


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['native','original','build-report','output']:p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--partial',action='store_true');a=p.parse_args()
    build=json.loads(a.build_report.read_text('utf8'));names=build['value_arrays'];assert names and len(names)==len(set(names))
    ns,n,_,_,ne=capture(a.native,a.partial);os,o,_,_,oe=capture(a.original,a.partial)
    nv,na,nr=read_values(a.native,a.partial);ov,oa,orr=read_values(a.original,a.partial)
    expected=lambda actors:{(*key,name)for key in actors for name in names}
    declared=lambda schemas,actors,values:all(key[:3]in actors and value[0]==int(key[3]in schemas[actors[key[:3]][-1]])for key,value in values.items())
    keys=nv.keys()&ov.keys();diff=[dict(key=k,native=nv[k],original=ov[k])for k in sorted(keys)if nv[k]!=ov[k]]
    checks=dict(nonempty=bool(keys),complete_native=set(nv)==expected(n),complete_original=set(ov)==expected(o),same_keys=nv.keys()==ov.keys(),
        native_declared=declared(ns,n,nv),original_declared=declared(os,o,ov),native_unique=nr==len(nv),original_stable=not oa,
        no_instrumentation_error=not ne and not oe,all_values_equal=not diff,
        normalized_values=all(t in[0x05000002,0x05000004,0x01000008,0x01000001,0xffffffff]and(t not in[0x01000001,0xffffffff]or bits==0)for v in list(nv.values())+list(ov.values())for t,bits in v[1]))
    sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
    result=dict(scope=__doc__,passed=not a.partial and all(checks.values()),partial=a.partial,checks=checks,names=names,paired_rows=len(keys),
        paired_words=sum(len(nv[k][1])for k in keys),opaque_presence_words=sum(t==0xffffffff for k in keys for t,b in nv[k][1]),mismatch_rows=len(diff),first_mismatches=diff[:8],
        input_sha256={str(f):sha(f)for f in[a.native,a.original,a.build_report]},verifier_sha256=sha(Path(__file__)),
        limits=['Exact numeric/null types and binary words, array lengths and slot presence; non-null references normalize to opaque presence only.',
                'No nested object content, function identity, persistent reference identity, destructor or pixel claim.'])
    a.output.write_text(json.dumps(result,indent=2)+'\n','utf8');print(json.dumps({k:result[k]for k in['passed','partial','paired_rows','paired_words','mismatch_rows','first_mismatches']}))
    return 0 if a.partial or result['passed']else 1


if __name__=='__main__':raise SystemExit(main())
