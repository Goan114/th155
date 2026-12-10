"""Audit the original constant SP_F dispatch and every prepared E3 literal reference."""
import argparse,hashlib,json,re
from pathlib import Path
from closure import Closure
from check_native_story_flow import ROOT,sha,write


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    op={int(v,16):k for k,v in re.findall(r'(_OP_\w+)\s*=\s*(0x[0-9a-fA-F]+)',(ROOT/'reference/SQUIRREL3/squirrel/sqopcodes.h').read_text())}
    source=a.assets/'actor-definition-170.bin';c=Closure(source.read_bytes());name,literals,code=c.functions[318]
    assert name==b'SP_F_Init'
    # Constant propagation over the unchanged original dispatch. Unknown
    # conditions explore both successors; calls invalidate their result only.
    todo=[(0,{})];seen=set();visited=set();created=set()
    while todo:
        pc,regs=todo.pop();key=(pc,tuple(sorted(regs.items())))
        if key in seen or pc>=len(code):continue
        seen.add(key);visited.add(pc);arg,kind,dst,rhs,flags=code[pc];kind=op[kind];successors=[pc+1]
        if kind=='_OP_RETURN':continue
        if kind=='_OP_LOADINT':regs[dst]=arg
        elif kind=='_OP_EQ':
            assert flags==0
            if arg in regs and rhs in regs:regs[dst]=int(regs[arg]==regs[rhs])
            else:regs.pop(dst,None)
        elif kind=='_OP_JMP':successors=[pc+1+arg]
        elif kind=='_OP_JZ':
            successors=[pc+1+arg]if dst in regs and not regs[dst]else[pc+1]if dst in regs else[pc+1,pc+1+arg]
        elif kind=='_OP_LINE':pass
        else:
            if kind=='_OP_CLOSURE':created.add(arg)
            if dst!=255:regs.pop(dst,None)
        todo.extend((n,dict(regs))for n in successors)
    start,end=c.function_ranges[318]
    children=[]
    for i,(lo,hi)in enumerate(c.function_ranges):
        if not(start<lo and hi<end):continue
        parents=[j for j,(p0,p1)in enumerate(c.function_ranges)if p0<lo and hi<p1]
        if max(parents,key=lambda j:c.function_ranges[j][0])==318:children.append(i)
    refs=[];count=0;inventory=hashlib.sha256()
    manifest=json.loads((a.assets/'manifest.json').read_text())
    for filename in sorted(manifest):
        if not filename.endswith('.bin'):continue
        path=a.assets/filename
        with path.open('rb')as f:
            if f.read(6)!=b'\xfa\xfaRIQS':continue
            data=b'\xfa\xfaRIQS'+f.read()
        count+=1;digest=hashlib.sha256(data).hexdigest();assert digest==manifest[filename]
        inventory.update((filename+':'+digest+'\n').encode())
        if b'SPShot_E3'not in data:continue
        for i,(n,lit,ins)in enumerate(Closure(data).functions):
            if b'SPShot_E3'in lit:refs.append(dict(file=filename,function=i,name=n.decode()if n else None))
    checks=dict(original_dispatch_constant=code[26]==(6,2,2,0,0),
        only_live_switch_branch=created=={1,2,5},E3_factory_closure_not_created=children[0]==319 and 0 not in created,
        E3_has_no_other_prepared_literal_caller=refs==[dict(file='actor-definition-170.bin',function=319,name=None),dict(file='actor-definition-174.bin',function=0,name='main')])
    result=dict(passed=all(checks.values()),scope=__doc__,checks=checks,source_sha256=sha(source),
        manifest_sha256=sha(a.assets/'manifest.json'),compiled_closures_scanned=count,compiled_inventory_sha256=inventory.hexdigest(),
        literal_references=refs,reachable_pcs=sorted(visited),created_child_indices=sorted(created),direct_child_functions=children,
        conclusion='SPShot_E3 is declared but its sole factory closure319 is inside the constant-dispatch case2; original SP_F_Init selects6. No public E3 gameplay witness required for this prepared1.21b tuple.',
        limits=['Static prepared-script analysis; dynamic string construction or external modification not disproved.','Not a forced component acceptance or an original full-process comparison.'],
        production_game_code_changed=False,verifier_sha256=sha(Path(__file__)))
    write(a.output,result);print(json.dumps(dict(passed=result['passed'],checks=checks,created=sorted(created),scripts=count)))
    return 0 if result['passed']else 1


if __name__=='__main__':raise SystemExit(main())
