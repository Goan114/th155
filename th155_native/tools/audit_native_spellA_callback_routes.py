"""Inventory every effective original PAK closure for SpellA callback/reset routes.

This is a literal-reference audit, not a proof about arbitrary computed names.
It explicitly reports missing prepared closures and preserves special-grab limits.
"""
import argparse,hashlib,json
from pathlib import Path
from actor_sprites import GameResources
from pak_index import decode,MAGIC,path_id
from closure import Closure
from prepare_resources import get_plan
from check_native_story_flow import ROOT,sha,write


QUERIES=[b'event_getAttack',b'GetDamageReset',b'GetGuardReset',b'KnockBackSetValue',b'DamageGrab_Common',
         b'hitAction',b'guardAction',b'PlayerhitAction_Normal',b'PlayerhitAction_Boss',b'KnockBackTarget']


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['game','assets','output']:p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();resources=GameResources(a.game);plan=get_plan();manifest=json.loads((a.assets/'manifest.json').read_text())
    pins=json.loads((ROOT/'evidence/version.json').read_text())['files']
    assert all(sha(a.game/name)==pins[name]['sha256']for name in ['th155.exe','th155.pak','th155b.pak'])
    prepared=set(manifest.values());names={h:n for n,h in plan['raw'].items()};sources=[];refs={q.decode():[]for q in QUERIES};missing=[];path_names={}
    streams={p:None for p,_,_,_ in resources.files.values()}
    streams={p:p.open('rb')for p in streams}
    try:
        for rid,(archive,offset,size,key)in sorted(resources.files.items()):
            f=streams[archive];f.seek(offset)
            if decode(f.read(min(size,6)),key)!=MAGIC:continue
            f.seek(offset);raw=decode(f.read(size),key);digest=hashlib.sha256(raw).hexdigest();source=names.get(digest,f'{rid:08x}')
            row=dict(id=f'{rid:08x}',path=source,archive=archive.name,bytes=len(raw),sha256=digest,prepared=digest in prepared)
            sources.append(row)
            if not row['prepared']:missing.append(row)
            c=Closure(raw)
            for i,(name,literals,code)in enumerate(c.functions):
                for value in literals:
                    if isinstance(value,bytes)and value.lower().endswith(b'.nut'):
                        try:path_names[path_id(value)]=value.decode('cp932')
                        except(UnicodeDecodeError,ValueError):pass
                for q in QUERIES:
                    if q not in literals:continue
                    literal=literals.index(q);uses=[]
                    for pc,(arg,op,dst,rhs,extra)in enumerate(code):
                        if op in[1,8,9]and arg==literal:uses.append(dict(pc=pc,opcode=op))
                        elif op==4 and(arg==literal or extra==literal):uses.append(dict(pc=pc,opcode=op))
                    refs[q.decode()].append(dict(source=source,id=f'{rid:08x}',function=i,name=name.decode()if name else None,uses=uses))
    finally:
        for stream in streams.values():stream.close()
    literal_reads=[r for r in refs['event_getAttack']if any(u['opcode']in[8,9]for u in r['uses'])]
    exe=(a.game/'th155.exe').read_bytes();native_names={q.decode():dict(ascii=exe.find(q),utf16=exe.find(q.decode().encode('utf-16-le')))for q in QUERIES}
    for row in sources:
        if int(row['id'],16)in path_names:row['path']=path_names[int(row['id'],16)]
    for rows in refs.values():
        for row in rows:
            if int(row['id'],16)in path_names:row['source']=path_names[int(row['id'],16)]
    result=dict(scope=__doc__,compiled_resources=len(sources),unique_compiled_payloads=len({s['sha256']for s in sources}),
        compiled_bytes=sum(s['bytes']for s in sources),effective_resources=len(resources.files),missing_prepared=missing,
        all_effective_compiled_prepared=not missing,sources=sources,references=refs,direct_callback_literal_reads=literal_reads,
        EXE_sha256=sha(a.game/'th155.exe'),PAK_sha256={p.name:sha(p)for p in streams},manifest_sha256=sha(a.assets/'manifest.json'),
        EXE_literal_offsets=native_names,observer_sha256=sha(Path(__file__)),
        original_modified=False,callback_branch_closed=False,
        limits=['Literal references only; computed property names and indirect call aliases are not excluded.',
                'A special grab lock is not itself a call to GetDamageReset. Reachability must follow the actual public hit/callback route.',
                'No new physical input or original-process run is supplied by this source inventory.'])
    write(a.output,result)
    print(json.dumps({k:result[k]for k in ['compiled_resources','unique_compiled_payloads','compiled_bytes','effective_resources','all_effective_compiled_prepared','direct_callback_literal_reads']}))


if __name__=='__main__':main()
