"""Discover read-only menu-state addresses for an isolated Present capture.

The diagnostic DLL reads these addresses at both Present boundaries. This
script does not modify the original VM; the request files are private outputs.
"""
import argparse
import errno
import hashlib
import json
from pathlib import Path
import time

from idle_observer import Battle,EXE,ARRAY,TABLE,INTEGER,BOOL
from observe_result_message import global_table

FLOAT=0x05000004
INSTANCE=0x0a008000
CONTROLLERS=(0x845e10,0x846258)
CHILDREN=(b'frame_parts',b'parts',b'frame',b'back',b'mask',b'face',b'name',b'obj',
    b'actor',b'cursor_up',b'cursor_down',b'icon',b'device')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--addresses',type=Path,default=Path('/game/draw-capture-addresses.txt'))
    args=p.parse_args()
    if args.output.exists():raise ValueError('choose a fresh metadata output')
    g=Battle();menu=None
    for attempt in range(30):
        g.refresh_regions()
        try:menu=global_table(g,b'menu',{b'character_select',b'title',b'cursor'});break
        except OSError as error:
            if error.errno!=errno.EIO:raise
            time.sleep(.05)
    if menu is None:raise ValueError('menu heap changed throughout lookup')
    selection=g.fields(menu[b'character_select'][1]);anime=g.fields(selection[b'anime'][1])
    fields=[];seen=set()
    def word(label,address,tag,kind,path):
        fields.append(dict(label=label,address=address,tag=tag,kind=kind,path=path))
    def numeric_members(members,kind,path):
        for key,(tag,value,node)in sorted(members.items()):
            if tag in [INTEGER,FLOAT,BOOL]:
                name=key.decode('ascii');target=path+[name]
                word(kind+'/'+'/'.join(map(str,target)),node+4,tag,kind,target)
    def visit(tag,pointer,path,depth):
        if pointer in seen or depth<0:return
        if tag==INSTANCE:
            native=g.pair(pointer+0x20)[0]
            if native and g.pair(native)[0]in CONTROLLERS:
                for name,offset in [('motion',0x1c),('take',0x20),('key',0x24),('raw',0x134),('phase',0x138)]:
                    word('native/'+'/'.join(map(str,path))+'/'+name,native+offset,INTEGER,'native',path+[name])
            elif native==0:numeric_members({k:g.pair(node)+(node,)for k,node in g.instance_fields(tag,pointer).items()},'script',path)
        elif tag==ARRAY:
            seen.add(pointer);begin,n=g.pair(pointer+0x18)
            for i in range(n):visit(*g.pair(begin+8*i),path+[i],depth-1)
        elif tag==TABLE:
            seen.add(pointer);members=g.fields(pointer);numeric_members(members,'script',path)
            for key in CHILDREN:
                if key in members:visit(*g.pair(members[key][2]),path+[key.decode()],depth-1)
    numeric_members(selection,'selection',[])
    for name in ['parts','data']:visit(*g.pair(anime[name.encode()][2]),[name],6)
    start,n=g.pair(selection[b't'][1]+0x18)
    for i in range(n):
        members=g.fields(g.pair(start+8*i)[1]);numeric_members(members,'selection',['t',i])
        for key in [b'cursor_master',b'cursor_slave',b'cursor_spell',b'cursor_color_master',b'cursor_color_slave',b'cursor_center',b'cursor_center_slave']:
            tag,value=g.pair(members[key][2]);m={k:g.pair(node)+(node,)for k,node in g.instance_fields(tag,value).items()}
            numeric_members(m,'selection',['t',i,key.decode()])
    labels=[f['label']for f in fields]
    if len(labels)!=len(set(labels)):raise ValueError('duplicate state label')
    args.addresses.write_text(''.join(f'{f["label"]} {f["address"]:08x}\n'for f in fields),'ascii')
    result=dict(original_exe_sha256=EXE,discovery_read_only=True,original_dll_instrumented_capture=True,
        fields=fields,field_count=len(fields),selection_count_at_discovery=g.integer(selection[b'count'][2]),
        address_file_sha256=hashlib.sha256(args.addresses.read_bytes()).hexdigest(),
        observer_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    args.output.write_text(json.dumps(result,indent=2)+'\n','utf8')
    print('Prepared',len(fields),'read-only Present fields',flush=True)


if __name__=='__main__':main()
