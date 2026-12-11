"""Audit the current selectable Kokoro spell contract, not a charge implementation.

The live pilot's nonzero-charge requirement is intentionally retained as failed.
This audit checks the original table/call sites and existing observations instead.
"""
import argparse,contextlib,hashlib,io,json,struct
from pathlib import Path
from actor_sprites import GameResources
from pak_index import decode
from closure import Closure
from compare_script_state_watch import watched,number

ROOT=Path(__file__).resolve().parents[1]
def digest(raw):return hashlib.sha256(raw).hexdigest()
def sha(p):return digest(p.read_bytes())

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--game',type=Path,default=Path(r'D:\Touhou-project\Game\th155-1.21b'))
    p.add_argument('--assets',type=Path,default=ROOT/'build/prepared-resources')
    p.add_argument('--producer',type=Path,default=ROOT/'artifacts/kokoro-spell-charge-pilot')
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    resources=GameResources(a.game)
    csv=resources.read('data/spell/kokoro.csv')
    import zlib
    stream=io.BytesIO(zlib.decompress(csv[13:]));word=lambda:struct.unpack('<I',stream.read(4))[0]
    rows=[[stream.read(word())for _ in range(word())]for _ in range(word())]
    assert rows[0]==[b'key',b'id',b'name',b'init',b'func',b'sp']and not stream.read()
    cards=[dict(index=i,id=int(row[1]),init=row[3].decode('ascii'),func=row[4].decode('ascii'),sp=int(row[5]))for i,row in enumerate(rows[2:])]
    reads=[];definitions=[];compiled=[]
    with contextlib.ExitStack()as opened:
        handles={path:opened.enter_context(path.open('rb'))for path in {v[0]for v in resources.files.values()}}
        for rid,(path,off,size,key)in resources.files.items():
            f=handles[path];f.seek(off)
            if decode(f.read(min(size,6)),key)!=b'\xfa\xfaRIQS':continue
            f.seek(off);raw=decode(f.read(size),key);compiled.append((rid,digest(raw)))
            c=Closure(raw)
            for index,(name,literals,ops)in enumerate(c.functions):
                if name==b'Spell_A_Func':definitions.append(dict(id=f'{rid:08x}',function=index,sha256=digest(raw)))
                for pc,op in enumerate(ops):
                    if op[1]in[8,9]and 0<=op[0]<len(literals)and literals[op[0]]==b'Spell_A_Func':reads.append(dict(id=f'{rid:08x}',function=index,pc=pc,opcode=op[1]))
    plan=json.loads((a.producer/'plan.json').read_text('utf8'));pilot=json.loads((a.producer/'report.json').read_text('utf8'))
    states=json.loads((a.producer/'states.json').read_text('utf8'));events=json.loads((a.producer/'events.json').read_text('utf8'))
    live=[s for s in states if 'kokoro'in s];active=[s for s in live if s['teams'][1]['spell_active']]
    transitions=[];before=-1
    for s in active:
        current=s['kokoro']['emotion']
        if current!=before:transitions.append(dict(frame=s['frame'],count=s['count'],before=before,after=current));before=current
    historical={};historical_files=[]
    for file,retail in [('artifacts/kokoro-emotion-native/audit.txt',False),('artifacts/kokoro-emotion-original/retail-replay-state.tsv',True)]:
        path=ROOT/file;values,ambiguous,_=watched(path,retail)
        rows=[number(v)for(c,s,r,f),v in values.items()if(s,r,f)==(1,0,'spellA_Charge')]
        historical[file]=dict(samples=len(rows),values=sorted(set(rows)),ambiguous=len(ambiguous));historical_files.append(path)
    sources={}
    for original,file in [('kokoro_init','actor-definition-181.bin'),('kokoro','actor-definition-182.bin'),('kokoro_base','actor-definition-183.bin'),('kokoro_shot','actor-definition-186.bin')]:
        raw=resources.read('data/actor/'+original+'.nut');sources[original]=dict(original_sha256=digest(raw),prepared_sha256=sha(a.assets/file),file=file)
    checks=dict(current_first_card_has_no_charge_callback=cards[0]==dict(index=0,id=1000,init='Spell_A_Init',func='',sp=1200),
                old_charge_function_retained=len(definitions)==1,
                no_direct_call_or_property_read=not reads,
                original_actor_scripts_byte_exact=all(v['original_sha256']==v['prepared_sha256']for v in sources.values()),
                live_pilot_bound=sha(a.producer/'plan.json')==pilot['plan_sha256']and sha(a.producer/'physical.bin')==pilot['physical_sha256']and sha(a.producer/'observer.nut')==plan['observer_sha256'],
                current_build_and_resources=plan['driver_sha256']==sha(ROOT/'bin/th155-input.exe')and plan['manifest_sha256']==sha(a.assets/'manifest.json'),
                source_only_physical_inputs=plan['keyboard_and_physical_pad']and not plan['actor_device_or_outcome_writes'],
                original_failed_target_retained=pilot['passed']==False and pilot['checks']['actual_nonzero_spell_charge']==False,
                live_flow_other_checks_pass=all(v for k,v in pilot['checks'].items()if k!='actual_nonzero_spell_charge'),
                three_changes_during_declaration=[v['after']for v in transitions]==[2,0,1],
                first_spell_cast=any(s['teams'][1]['motion']==4000 for s in active),
                first_card_cost_and_character=bool(active)and all(s['teams'][1]['master']=='kokoro'and s['teams'][1]['sp_max']==1200 for s in active),
                zero_charge_and_absent_aura=bool(active)and all(s['kokoro']['charge']==0 and s['kokoro']['aura']is None for s in live),
                historical_original_and_native_zero=all(v['samples']==1328 and v['values']==[0]and v['ambiguous']==0 for v in historical.values()))
    refs=[a.producer/n for n in ['plan.json','report.json','states.json','events.json','observer.nut','physical.bin','controller-candidate.diff']]+historical_files
    files=[f for f in a.producer.rglob('*')if f.is_file()]
    result=dict(passed=all(checks.values()),completed=2 if all(checks.values())else 1,total=2,percentage=100 if all(checks.values())else 50,scope=__doc__,checks=checks,cards=cards,
                conclusion='Do not implement nonzero Spell_A_Func charging for the current first-card declaration: original func is empty, no direct closure reads were found, and the natural native pilot retains zero charge/no aura. This does not prove arbitrary computed calls impossible.',
                compiled_resources=len(compiled),compiled_inventory_sha256=digest(json.dumps(sorted(compiled)).encode()),charge_function_definitions=definitions,direct_reads=reads,
                transitions=transitions,spell_frames=[s['frame']for s in active if s['teams'][1]['motion']==4000],historical_zero_observations=historical,source_pins=sources,spell_table_sha256=digest(csv),
                producer_plan=plan,verifier_sha256=sha(Path(__file__)),references={str(f.resolve().relative_to(ROOT)).replace('\\','/'):sha(f)for f in refs},
                limits=['A version/source audit plus one native natural declaration/skill/cast flow and reused original observations; not a new original full replay or full Kokoro acceptance.','Literal call/read search does not exclude arbitrary computed names, external scripts or modified spell tables.','Historical original observations cover ordinary emotions, not this new spell flow; no pixel/GPU comparison is claimed.'],
                game_implementation_modified=False,game_fix_candidates=0,verifier_correction='Rejected an invented nonzero-charge target after checking the effective original spell table; no candidate game edit was made.',
                footprint=dict(files=len(files),bytes=sum(f.stat().st_size for f in files),full_resource_banks_copied=0,frame_images=0))
    a.output.write_bytes((json.dumps(result,indent=2)+'\n').encode('utf8'))
    print(json.dumps(dict(passed=result['passed'],completed=result['completed'],total=2,checks=checks,compiled_resources=len(compiled),footprint=result['footprint'])))
    return 0 if result['passed']else 1
if __name__=='__main__':raise SystemExit(main())
