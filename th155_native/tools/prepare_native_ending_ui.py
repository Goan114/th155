"""Prepare retained nonbattle endings with type0/type2 staffroll UI.

No battle initialization, natural story completion, renderer acceptance or
effect20 support is implied. All mutable/unmanifested files are private copies.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import struct
import zlib

from PIL import Image
from actor_sprites import GameResources,bitmap,image_url
from audio_resources import table
from closure import Closure
from extract_closure import extract
from native_visuals import maximum_atlas,write_visuals
from pak_index import path_id
from talk_resources import ROOT,expression


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for n in ['game','base','output']:
        parser.add_argument('--'+n,type=Path,required=True)
    parser.add_argument('--scenarios',nargs='+',default=['reimu','marisa'],
        choices=['reimu','marisa','nitori','mamizou','miko','futo','udonge','usami','tenshi','jyoon'],
        help='Explicit resource boundary; yukari/type1 effect20 remains unsupported')
    args=parser.parse_args()
    game,base,output=(getattr(args,n).resolve()for n in ['game','base','output'])
    if output.exists()or not output.is_relative_to(ROOT.resolve()):
        raise ValueError('output must be a fresh independent worktree directory')
    if output.is_relative_to(base)or base.is_relative_to(output)or output.is_relative_to(game):
        raise ValueError('base/game/output paths cannot be nested')
    version=json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files']
    originals={n:dict(bytes=(game/n).stat().st_size,sha256=sha(game/n))
               for n in ['th155.exe','th155.pak','th155b.pak']}
    if any(v['sha256']!=version[n]['sha256']for n,v in originals.items()):
        raise ValueError('original EXE/PAK version differs')
    manifest_pin=sha(base/'manifest.json')
    manifest=json.loads((base/'manifest.json').read_text('utf8'))
    for n,pin in manifest.items():
        rel=Path(n)
        if rel.is_absolute()or rel.drive or '..'in rel.parts or not(base/rel).resolve().is_relative_to(base):
            raise ValueError('unsafe base manifest path: '+n)
        if sha(base/rel)!=pin:raise ValueError('base resource differs: '+n)
    resources=GameResources(game)
    files,sources,scripts,csv,events,textures={},{},{},{},{},{}
    def read(path):
        raw=resources.read(path)
        pack,offset,size,_=resources.files[path_id(path.encode('cp932'))]
        sources[path]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),archive=pack.name,offset=offset)
        return raw
    for n,pin in [('ed','474a9243096c9a5cec17f04b150366b4fb3479a33d279f7f06f1a6533cabf55c'),
                  ('staffroll','051ab551423c83847f2c72af391ae801e142b587e615773defbf07da7ca70edc')]:
        path='data/system/ed/'+n+'.nut';raw=read(path)
        if hashlib.sha256(raw).hexdigest()!=pin:raise ValueError('retail ending closure differs')
        files['ending-'+n+'.bin']=raw;scripts[path]='/ending-'+n+'.bin'
    battle=read('data/script/battle/battle.nut')
    for name in ['AddTask','DeleteTask']:
        files['ending-battle-'+name+'.bin']=extract(battle,name)
    original_input=read('data/script/input.nut')
    if sha(base/'player-input-module.bin')!=hashlib.sha256(original_input).hexdigest():
        raise ValueError('prepared player input module is not the effective retail input.nut')
    images=set(['data/system/ed/ed_back.png','data/system/ed/ed_message.png','data/system/title/title_logo_2.png'])
    scenarios=list(dict.fromkeys(args.scenarios))
    staffroll_types=[0,2]if 'jyoon'in scenarios else[0]
    if 2 in staffroll_types:
        images.update('data/system/ed/staffpic/ex_'+n+'.png'for n in ['yukari','tenshi','udon','marisa','reimu'])
    type2_contract=None
    if 2 in staffroll_types:
        # The base already owns the decoded original full track509. Check its
        # source, route and PCM instead of re-decoding or substituting music.
        row=table(read('data/bgm/bgm.csv'))[509]
        track=json.loads((base/'music-room.json').read_text('utf-8'))['decoded_tracks']['509']
        ogg=read(row['path'])
        if row['path']!=track['path']or len(ogg)!=track['ogg_bytes']or hashlib.sha256(ogg).hexdigest()!=track['ogg_sha256']:
            raise ValueError('type2 BGM509 original source differs')
        try:read(row['path'][:-4]+'.sfl')
        except KeyError:pass
        else:raise ValueError('type2 BGM509 expected original one-shot EOF without SFPL')
        pcm=(base/'music-509.pcm').read_bytes()
        expected=(track['rate'],track['channels'],track['frames'],track['loop_start_sample'],track['loop_end_sample'])
        if pcm[:4]!=b'TMBG'or struct.unpack_from('<5I',pcm,4)!=expected or len(pcm)!=24+track['frames']*4 or hashlib.sha256(pcm[24:]).hexdigest()!=track['pcm_sha256']:
            raise ValueError('type2 BGM509 prepared PCM differs')
        routes=[expression(row['path'])+operator+expression('/music-509.pcm')for operator in ['] <- ',']=']]
        if not any(route in (base/'music-files.nut').read_text('ascii')for route in routes):
            raise ValueError('type2 BGM509 original path route absent')
        functions=[];closure=Closure(files['ending-staffroll.bin'])
        for index in [1,3,4,7,11]:
            name,literals,ops=closure.functions[index]
            functions.append(dict(index=index,name=name.decode('ascii'),instruction_count=len(ops),
                instructions_sha256=hashlib.sha256(b''.join(struct.pack('<i4B',*op)for op in ops)).hexdigest(),
                outer_count=closure.outer_counts[index],default_count=closure.default_counts[index],
                literals=[v.decode('cp932')if isinstance(v,bytes)else v for v in literals]))
        type2_contract=dict(staffroll_type=2,setup='SetupC',original_end_ms=92050,bgm_id=509,
            bgm=dict(original_row=row,decoded=track,prepared_file='music-509.pcm',prepared_sha256=sha(base/'music-509.pcm')),
            retained_functions=functions,rotate_images=['data/system/ed/staffpic/ex_'+n+'.png'for n in ['yukari','tenshi','udon','marisa','reimu']],
            rotate_float_bits=['3b449ba6','40490fd8'],original_module_unchanged=True,
            clock_or_seed_or_skip_modified=False,type1_effect20_connected=False)
    for name in scenarios:
        path='data/event/script/'+name+'/ed.pl';raw=read(path)
        files['ending-event-'+name+'.pl']=raw;events[path]='/ending-event-'+name+'.pl'
        for line in raw.decode('cp932').splitlines():
            if line.lstrip().startswith('#'):continue
            for path in re.findall(r'data/[^"\r\n,]+\.png',line):
                images.add(path)
                if ',ImageFileLocal,'in line:images.add(path[:-4]+'_en.png')
    for path in ['data/system/ed/staffroll.csv','data/system/ed/staffroll_en.csv']:
        raw=read(path);packed,size=struct.unpack_from('<II',raw,5)
        decoded=zlib.decompress(raw[13:])
        if raw[:5]!=b'TFCS\0'or len(raw)!=13+packed or len(decoded)!=size:raise ValueError('invalid ending CSV')
        name='ending-'+Path(path).name+'.bin';files[name]=decoded;csv[path]='/'+name
    atlases=[]
    for candidate in base.glob('*.bin'):
        with candidate.open('rb')as f:magic=f.read(8)
        if magic!=b'TH155V02':continue
        try:atlases.append(maximum_atlas(candidate))
        except ValueError as e:
            if str(e)!='max() arg is an empty sequence':raise
    atlas=max(atlases)+1;art=[]
    for path in sorted(images):
        raw=read(path)
        image=Image.open(io.BytesIO(raw)).convert('RGBA')if raw.startswith(b'\x89PNG\r\n\x1a\n')else bitmap(raw,None)
        if type2_contract is not None and path in type2_contract['rotate_images']and image.size!=(1024,1024):
            raise ValueError('type2 rotation image dimensions differ')
        textures[path]=[atlas,len(art),*image.size];art.append(image_url(image))
    files['ending-data.nut']=('return '+expression(dict(scripts=scripts,csv=csv,events=events,
        textures=textures,scenarios=scenarios,staffroll_types=staffroll_types))+';').encode('ascii')
    for n in ['ending_host','session_host','player_input_host']:
        files[n+'.nut']=(ROOT/'src'/(n+'.nut')).read_bytes()
    replaced=set(files)|{'manifest.json','visuals.json','ending-ui.bin','ending-ui.json'}
    output.mkdir();copied=[];linked=[];directories=0
    for source in base.rglob('*'):
        rel=source.relative_to(base);target=output/rel;name=rel.as_posix()
        if source.is_dir():target.mkdir(parents=True,exist_ok=True);directories+=1;continue
        if name in replaced:continue
        target.parent.mkdir(parents=True,exist_ok=True)
        private=(name not in manifest or source.suffix.lower()in{'.dat','.ini','.cfg','.rep','.rpy','.mcr','.log'}
            or any(p.lower()in{'prefs','replay','save','savedata','logs','log','macro','mcr'}for p in rel.parts))
        if private:shutil.copyfile(source,target);copied.append(name)
        else:os.link(source,target);linked.append(name)
    visual=write_visuals([dict(images=art)],dict(textures=[],meshes=[]),output/'ending-ui.bin',
                         supplemental=True,first_atlas=atlas)
    for n,raw in files.items():(output/n).write_bytes(raw);manifest[n]=hashlib.sha256(raw).hexdigest()
    manifest['ending-ui.bin']=sha(output/'ending-ui.bin')
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf8')
    graphics=json.loads((base/'visuals.json').read_text('utf8'));graphics['ending_ui']=visual
    (output/'visuals.json').write_text(json.dumps(graphics,indent=2)+'\n','utf8')
    if any(sha(output/n)!=pin for n,pin in manifest.items()):raise ValueError('prepared manifest mismatch')
    report=dict(passed=True,base=str(base),output=str(output),original_files=originals,sources=sources,
        preparer_sha256=sha(Path(__file__)),base_manifest_sha256=manifest_pin,manifest_sha256=sha(output/'manifest.json'),
        resource_count=len(manifest),visuals=visual,scenarios=scenarios,staffroll_types=staffroll_types,events_unchanged=True,
        mutable_files_copied=copied,immutable_shared_count=len(linked),empty_directories_preserved=directories,
        type2_contract=type2_contract,type1_effect20_connected=False,natural_story_completion=False,pixels_compared=False,
        runtime_contract='optional ending_host installer after select/config; renderer.initialize loads ending-ui.bin; no battle.Create/Update')
    (output/'ending-ui.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
    print(json.dumps({k:report[k]for k in ['passed','manifest_sha256','resource_count','scenarios']}))


if __name__=='__main__':main()
