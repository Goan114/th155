"""Inspect bounded direct effect.Create sites; this is not dynamic EFT acceptance."""
import argparse,hashlib,json
from pathlib import Path
from closure import Closure


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect(assets):
 scripts=0;candidates=0;calls={};unresolved=[]
 for path in sorted(assets.glob('*.bin')):
  with path.open('rb')as stream:signature=stream.read(6)
  if signature!=b'\xfa\xfaRIQS':continue
  scripts+=1;raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
  for index,(name,literals,ops)in enumerate(Closure(raw).functions):
   if b'effect'not in literals or b'Create'not in literals:continue
   for pc,op in enumerate(ops):
    literal,opcode,dst,receiver,env=op
    if opcode!=8 or literals[literal]!=b'Create':continue
    candidates+=1
    # Require the literal receiver immediately before the prepared call.
    previous=ops[pc-1]
    if previous[1]!=9 or previous[2]!=receiver or literals[previous[0]]!=b'effect':
     unresolved.append(dict(file=path.name,function=index,pc=pc,reason='receiver'));continue
    matches=[i for i in range(pc+1,min(pc+33,len(ops)))if ops[i][1]==6 and ops[i][0]==dst and ops[i][3]==env]
    if not matches:
     unresolved.append(dict(file=path.name,function=index,pc=pc,reason='call'));continue
    end=matches[0];arg=env+3;value='unknown';null_pc=None;bounded=True
    for i in range(pc+1,end):
     a,code,d,b,c=ops[i]
     if code==0:continue
     if code not in [1,2,3,4,9,10,17,24,25,26,32]:bounded=False;break
     writes=[d]
     if code==24:writes=list(range(d,d+a))
     if code==4:writes.append(b)
     if arg in writes:
      value='null'if code==24 else'unknown';null_pc=i if code==24 else None
    row=dict(file=path.name,sha256=digest,function=index,name=name.decode('ascii')if name else None,create_pc=pc,call_pc=end,
     environment_register=env,third_argument_register=arg,last_null_write_pc=null_pc,third_argument=value)
    if not bounded or ops[end][4]!=7 or value!='null':unresolved.append(row)
    calls.setdefault((digest,index,pc),row)
 return scripts,candidates,list(calls.values()),unresolved


def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--assets',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 scripts,candidates,calls,unresolved=inspect(a.assets)
 host=Path(__file__).resolve().parents[1]/'src/combat_effect_host.nut'
 result=dict(scope=__doc__,passed=bool(calls)and not unresolved,compiled_scripts_scanned=scripts,literal_candidates=candidates,
  unique_direct_calls=len(calls),all_third_arguments_null=bool(calls)and not unresolved,calls=calls,unresolved=unresolved,
  conclusion='The non-null combat EFT guard is not exercised by these direct call sites; retain it and prioritize proven runtime gaps.',
  game_implementation_modified=False,limits=['Dynamically constructed names, aliases without both literals, and unprepared scripts are not excluded.',
   'UI and combat receivers share the effect name; this inventory does not claim all sites execute the combat host.'],
  host_sha256=sha(host),manifest_sha256=sha(a.assets/'manifest.json'),verifier_sha256=sha(Path(__file__)))
 a.output.write_text(json.dumps(result,indent=2)+'\n','utf8')
 print(json.dumps({k:result[k]for k in ['passed','compiled_scripts_scanned','literal_candidates','unique_direct_calls']}));return 0 if result['passed']else 1


if __name__=='__main__':raise SystemExit(main())
