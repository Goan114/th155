"""Inspect literal call arguments for two guarded local APIs; no runtime claim."""
import argparse,hashlib,json,struct
from pathlib import Path
from closure import Closure

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--assets',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 seen=set();rows=[];scripts=0
 for path in sorted(a.assets.glob('*.bin')):
  with path.open('rb')as f:signature=f.read(6)
  if signature!=b'\xfa\xfaRIQS':continue
  raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
  if digest in seen:continue
  seen.add(digest);scripts+=1
  if b'FadeBackground'not in raw and b'EnumFile'not in raw:continue
  for index,(name,literals,ops)in enumerate(Closure(raw).functions):
   for pc,(literal,code,dst,receiver,env)in enumerate(ops):
    if code!=8 or literals[literal]not in [b'FadeBackground',b'EnumFile']:continue
    method=literals[literal].decode();arg=env+2;value='unresolved'
    ends=[j for j in range(pc+1,len(ops))if ops[j][1]==6 and ops[j][0]==dst and ops[j][3]==env]
    if ends:
     end=ends[0]
     for op in ops[pc+1:end]:
      n,c,d,b,e=op
      if c==24 and d<=arg<d+n:value=None
      elif d==arg and c==3:value=struct.unpack('<f',struct.pack('<I',n&0xffffffff))[0]
      elif d==arg and c==2:value=n
      elif d==arg and c in [1,4,9,10,26,32]:value='unresolved'
    else:end=None
    rows.append(dict(file=path.name,sha256=digest,function=index,name=name.decode('ascii')if name else None,
     method=method,pc=pc,call_pc=end,argument_register=arg,argument=value,
     guard_accepts=end is not None and(value==1.0 if method=='FadeBackground'else value is None)))
 grouped={name:[r for r in rows if r['method']==name]for name in ['FadeBackground','EnumFile']}
 checks={name:bool(entries)and all(r['guard_accepts']for r in entries)for name,entries in grouped.items()}
 result=dict(scope=__doc__,passed=all(checks.values()),compiled_scripts_unique=scripts,calls=rows,checks=checks,
  completed=sum(checks.values()),total=2,manifest_sha256=sha(a.assets/'manifest.json'),verifier_sha256=sha(Path(__file__)),
  production_code_changed=False,limits=['Only prepared serialized scripts and direct literal method calls. Aliases and dynamically built names are not excluded.',
   'A call-site inventory does not prove runtime coverage or that the same-named method belongs to the guarded adapter.'])
 with a.output.open('x',encoding='utf8')as f:f.write(json.dumps(result,indent=2)+'\n')
 print(json.dumps(result));return 0 if result['passed']else 1

if __name__=='__main__':raise SystemExit(main())
