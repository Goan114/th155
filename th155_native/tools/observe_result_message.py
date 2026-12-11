"""Read original result command bytes, rate tables and CRT state without calls/writes."""
import argparse
import errno
import hashlib
import json
from pathlib import Path
import struct
import time

from actor_sprites import GameResources
from idle_observer import Battle,EXE,STRING,TABLE,ARRAY


def global_table(game,name,required,return_address=False,root_only=False):
    if root_only:
        # Pinned EXE 40d6c0 stores the main VM at 8dace4. sq_pushroottable
        # 584496 reads its object at +30. Avoid whole-heap searches when an
        # early-start observer explicitly asks for a global root member.
        vm=game.pair(0x8dace4)[0]
        if not vm:raise ValueError('main VM not initialized')
        kind,root=game.pair(vm+0x30)
        if kind!=TABLE:raise ValueError('main VM root type differs')
        kind,pointer,_=game.fields(root)[name]
        if kind!=TABLE:raise ValueError('requested root member is not a table')
        fields=game.fields(pointer)
        if not required<=fields.keys():raise ValueError('root member is not initialized')
        return (pointer,fields)if return_address else fields
    candidates={}
    for text in game.find(name+b'\0'):
        if game.pair(text-8)[0]!=len(name):continue
        for reference in game.find(struct.pack('<II',STRING,text-0x1c)):
            tag,pointer=game.pair(reference-8)
            if tag!=TABLE or pointer in candidates:continue
            fields=game.fields(pointer)
            if required<=fields.keys():candidates[pointer]=fields
    if len(candidates)!=1:raise ValueError(f'expected one original {name!r} table,found{len(candidates)}')
    return next(iter(candidates.items()))if return_address else next(iter(candidates.values()))


def wire(game,tag,value):
    result=struct.pack('<I',tag)
    if tag==0x01000001:return result
    if tag in (0x05000002,0x05000004,0x01000008):return result+struct.pack('<I',value)
    if tag==STRING:
        length=game.pair(value+0x14)[0]
        if length>65536:raise ValueError('unexpected original result string length')
        return result+struct.pack('<I',length)+game.read(value+0x1c,length)
    if tag==ARRAY:
        begin,count=game.pair(value+0x18)
        if count>4096:raise ValueError('unexpected original result array length')
        return result+struct.pack('<I',count)+b''.join(wire(game,*game.pair(begin+8*i)) for i in range(count))
    raise ValueError(f'unsupported original result field type {tag:x}')


def rate_wire(game,field):
    tag,array,_=field
    if tag!=ARRAY:raise ValueError('original win_rate is not an array')
    begin,count=game.pair(array+0x18);result=struct.pack('<II',ARRAY,count)
    for i in range(count):
        tag,table=game.pair(begin+8*i)
        if tag!=TABLE:raise ValueError('original win_rate entry is not a table')
        fields=game.fields(table);result+=struct.pack('<II',ARRAY,3)
        for key in (b'target',b'cond',b'rate'):result+=wire(game,*game.pair(fields[key][2]))
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('output',type=Path)
    parser.add_argument('--counts',default='6262,6263,6264,6562,6563,6564,6753,6812')
    parser.add_argument('--timeout',type=int,default=600);args=parser.parse_args()
    if args.output.exists():parser.error('choose fresh output')
    wanted=list(map(int,args.counts.split(',')));deadline=time.monotonic()+args.timeout;game=battle=None
    while time.monotonic()<deadline and battle is None:
        try:
            if game is None:game=Battle()
            battle=game.locate(0,1)
        except OSError as error:
            if error.errno!=errno.EIO:raise
        except ValueError as error:
            if str(error)!='expected one game, found 0':raise
        if battle is None:time.sleep(.1)
    if battle is None:raise ValueError('original battle not found')
    game.refresh_regions()
    talk=global_table(game,b'talk',{b'command_line',b'win_rate',b'is_active'})
    config=global_table(game,b'config',{b'lang',b'graphics'})
    ids=global_table(game,b'character_id',{b'reimu',b'marisa',b'jyoon'})
    rate_fields=game.fields(talk[b'win_rate'][1]);rates={name.decode():rate_wire(game,rate_fields[name]).hex() for name in (b'marisa',b'reimu')}
    for name in (b'marisa',b'reimu'):
        if rate_wire(game,rate_fields[name]).hex()!=rates[name.decode()]:raise ValueError('original rate data changed')
    contexts=[p for p in game.find(struct.pack('<I',0x7d0c50)) if p%4==0 and game.pair(p+0x350)[0]&1 and game.pair(p+0x18)[0]!=1]
    if len(contexts)!=1:raise ValueError('original CRT context is ambiguous')
    context=contexts[0];clock=battle[b'count'][2];rows=[];messages={};retries=0
    print('original config.lang',game.integer(config[b'lang'][2]),'rate tables',list(rates),flush=True)
    for target in wanted:
        while time.monotonic()<deadline:
            tick=game.integer(clock)
            if tick<target:time.sleep(.0005);continue
            if tick>target:raise ValueError(f'missed original result count{target},found{tick}')
            state=game.pair(context+0x18)[0];data=wire(game,*game.pair(talk[b'command_line'][2]));again=wire(game,*game.pair(talk[b'command_line'][2]))
            if data!=again or state!=game.pair(context+0x18)[0] or tick!=game.integer(clock):retries+=1;continue
            digest=hashlib.sha256(data).hexdigest();messages[digest]=data.hex();rows.append([tick,state,digest]);break
        else:raise ValueError('original result observation timed out')
    resources=GameResources(Path('/game'))
    result=dict(exe_sha256=EXE,replay_sha256=hashlib.sha256(Path('/game/replay/phase1.rep').read_bytes()).hexdigest(),
        observer_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),config_lang=game.integer(config[b'lang'][2]),
        character_ids={name.decode():game.integer(field[2]) for name,field in ids.items()},rates=rates,rows=rows,messages=messages,retries=retries,
        resources={path:hashlib.sha256(resources.read(path)).hexdigest() for path in ['data/script/name.nut','data/script/talk/talk_generate.nut',
            *['data/win/'+kind+'/'+name+'.csv' for kind in ['rate','message'] for name in ['marisa','reimu']]]},scope=__doc__.strip())
    args.output.write_text(json.dumps(result,indent=2)+'\n','utf8');print('saved',len(rows),'original result samples',flush=True)
