"""Compare selected declared primitive actor fields by exact type and raw words."""
import argparse,collections,hashlib,json,struct
from pathlib import Path
from compare_script_state_audit import capture


def watched(path,partial):
 text=path.read_text('ascii');lines=text.splitlines();rows={};ambiguous=[];records=0
 if text and not text.endswith('\n'):
  assert partial,'Truncated watch record';lines=lines[:-1]
 for line in lines:
  c=line.split()
  if c[:1]!=['AUDIT_WATCH']:continue
  assert len(c)==7
  if int(c[1])<=0:continue
  key=(*map(int,c[1:4]),bytes.fromhex(c[4]).decode('ascii'));value=(int(c[5],16),int(c[6],16));records+=1
  if key in rows and rows[key]!=value:ambiguous.append(key)
  rows[key]=value
 return rows,ambiguous,records


def number(value):
 kind,bits=value
 if kind==0x05000002:return bits if bits<0x80000000 else bits-0x100000000
 if kind==0x01000008:return bool(bits)
 if kind==0x05000004:return struct.unpack('<f',struct.pack('<I',bits))[0]
 return None


def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['native','original','output']:p.add_argument('--'+name,type=Path,required=True)
 p.add_argument('--field',action='append',required=True);p.add_argument('--partial',action='store_true');a=p.parse_args();fields=set(a.field)
 ns,n,_,_,ne=capture(a.native,a.partial);os,o,_,_,oe=capture(a.original,a.partial)
 nw,na,nr=watched(a.native,a.partial);ow,oa,orr=watched(a.original,a.partial)
 expected=lambda schemas,rows:{(*key,name)for key,value in rows.items()for name in fields if name in schemas[value[-1]]}
 nk,ok=expected(ns,n),expected(os,o);keys=sorted(nw.keys()&ow.keys());diff=[dict(key=k,native=nw[k],original=ow[k])for k in keys if nw[k]!=ow[k]]
 checks=dict(nonempty=bool(keys),all_requested_fields_observed={k[3]for k in keys}==fields,complete_native_declared_watch=set(nw)==nk,complete_original_declared_watch=set(ow)==ok,
  same_complete_key_set=nk==ok and set(nw)==set(ow),unique_native=nr==len(nw),stable_original=not oa,no_instrumentation_error=not ne and not oe,only_primitive_types=all(v[0]in[0x05000002,0x05000004,0x01000008,0x01000001]for v in list(nw.values())+list(ow.values())),all_type_and_raw_words_match=not diff)
 groups=collections.defaultdict(list)
 for key in sorted(nw):groups[key[1:]].append((key[0],nw[key]))
 summary=[]
 for (side,role,name),values in sorted(groups.items()):
  numbers=[number(v)for _,v in values];deltas=[b-a for a,b in zip(numbers,numbers[1:])if a is not None and b is not None];transitions=[dict(count=c,type=f'{v[0]:08x}',bits=f'{v[1]:08x}',value=number(v))for (c,v),(_,old)in zip(values[1:],values)if v!=old]
  summary.append(dict(side=side,role=role,field=name,samples=len(values),types=sorted({f'{v[0]:08x}'for _,v in values}),distinct_values=len({v for _,v in values}),minimum=min(v for v in numbers if v is not None)if any(v is not None for v in numbers)else None,maximum=max(v for v in numbers if v is not None)if any(v is not None for v in numbers)else None,first=numbers[0],last=numbers[-1],increases=sum(d>0 for d in deltas),decreases=sum(d<0 for d in deltas),largest_increase=max(deltas,default=0),largest_decrease=min(deltas,default=0),transition_count=len(transitions),first_transitions=transitions[:12]))
 sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
 result=dict(passed=not a.partial and all(checks.values()),partial=a.partial,scope=__doc__,checks=checks,fields=sorted(fields),paired_values=len(keys),mismatch_values=len(diff),first_mismatches=diff[:12],missing=len(nw.keys()-ow.keys()),extra=len(ow.keys()-nw.keys()),ambiguous_original=oa[:8],summary=summary,input_sha256={str(f):sha(f)for f in[a.native,a.original]},verifier_sha256=sha(Path(__file__)),limits=['Selected declared primitive slots only. Other fields, referenced object contents, child lifetimes and pixels require separate evidence.','Full natural original completion and actor/team comparison remain separate gates.'])
 a.output.write_bytes((json.dumps(result,indent=2)+'\n').encode());print(json.dumps({k:result[k]for k in ['passed','partial','paired_values','mismatch_values','first_mismatches']}));return 0 if a.partial or result['passed']else 1


if __name__=='__main__':raise SystemExit(main())
