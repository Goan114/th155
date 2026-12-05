"""Prepare selected original talk JSON as byte-preserving VM data expressions."""
import argparse
import hashlib
import json
from pathlib import Path,PurePosixPath
import csv

from actor_sprites import GameResources
from extract_closure import extract

ROOT=Path(__file__).resolve().parents[1]
ANIMATIONS=('data/event/balloon/balloon.pat',
            'data/event/pic/reimu/face.pat','data/event/pic/reimu/face_r.pat',
            'data/event/pic/marisa/face.pat','data/event/pic/marisa/face_r.pat',
            'data/event/pic/kasen/face.pat','data/event/pic/koishi/face.pat',
            'data/system/pause/pause.pat','data/system/config/config.pat','data/system/title/title.pat',
            'data/system/key_config/key_config.pat','data/system/music_room/music_room.pat')
ACTOR_SHA='0d400df6c5b9f22e46ec3f87d08750c40c506d5be4cc0dae14aa74fb881d14e8'
MISSING_TALK_IMAGES=('data/event/pic/kasen/name.png',)


def expression(value):
    if value is None:return 'null'
    if isinstance(value,bool):return 'true' if value else 'false'
    if isinstance(value,str):
        # Source strings cannot contain raw CP932 trail byte0x5c: the lexer
        # would treat it as an escape. Hex escapes preserve every original byte.
        return '"'+''.join('\\x%02x'%b for b in value.encode('cp932'))+'"'
    if isinstance(value,list):return '['+','.join(map(expression,value))+']'
    if isinstance(value,dict):return '{'+','.join('['+expression(k)+']='+expression(v) for k,v in value.items())+'}'
    if isinstance(value,int):return str(value if value<0x80000000 else value-0x100000000)
    if isinstance(value,float):return repr(value)
    raise TypeError(type(value))


def prepare(resources):
    actor=resources.read('data/script/actor.nut')
    if hashlib.sha256(actor).hexdigest()!=ACTOR_SHA:raise ValueError('original actor closure differs')
    # The original parent sets byID=false. The adapter supplies both arguments,
    # so the extracted closure never reads an unbound default value.
    files={'/animation-loader.bin':extract(actor,'LoadAnimationData',explicit_arguments=True)}
    mapping={};originals={}
    for i,path in enumerate(ANIMATIONS):
        raw=resources.read(path);data=json.loads(raw.decode('cp932'))
        filename=f'/talk-animation-{i}.nut';mapping[path]=filename
        files[filename]=('return '+expression(data)+';').encode('ascii')
        originals[path]=dict(sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw),takes=len(data['take']))
    files['/talk-animation-files.nut']=('return '+expression(mapping)+';').encode('ascii')
    files['/talk_resources.nut']=(ROOT/'src/talk_resources.nut').read_bytes()
    return files,originals


def runtime(resources,atlas):
    from actor_sprites import bitmap,image_url
    files,originals=prepare(resources);mapping={}
    with (ROOT/'evidence/scripts.tsv').open(encoding='utf8') as stream:catalog=list(csv.DictReader(stream,delimiter='\t'))
    for name in ('talk','talk_command','talk_image','talk_character','talk_text','talk_balloon','talk_subtitle','talk_command_ex','talk_generate'):
        path='data/script/talk/'+name+'.nut';data=resources.read(path);digest=hashlib.sha256(data).hexdigest()
        row,=[r for r in catalog if r['path']==path and r['sha256']==digest]
        filename='/'+row['id']+'.bin';files[filename]=data;mapping[path]=filename
    files['/talk-script-files.nut']=('return '+expression(mapping)+';').encode('ascii')
    textures={};images=[]
    for path in ANIMATIONS:
        for take in json.loads(resources.read(path).decode('cp932'))['take']:
            if not take['layer'] or take['is_child']:continue
            name=str(PurePosixPath(path).parent/take['layer'][0]['element'][0]['name'])
            if name in textures:continue
            try:raw=resources.read(name)
            except KeyError:
                if name not in MISSING_TALK_IMAGES:raise
                continue
            image=bitmap(raw,None)
            textures[name]=[atlas,len(images),*image.size];images.append(image_url(image))
    files['/talk-textures.nut']=('return '+expression(textures)+';').encode('ascii')
    files['/talk_host.nut']=(ROOT/'src/talk_host.nut').read_bytes()
    for name,path in [('086d0345','data/script/loop.nut'),('ce73305a','data/script/replay.nut')]:
        data=resources.read(path)
        if not any(row['path']==path and row['sha256']==hashlib.sha256(data).hexdigest() for row in catalog):raise ValueError('session closure differs')
        files['/'+name+'.bin']=data
    files['/battle-end.bin']=extract(resources.read('data/script/battle/battle.nut'),'End')
    for name in ['session_host','replay_host']:files['/'+name+'.nut']=(ROOT/'src'/(name+'.nut')).read_bytes()
    settings=dict(save_mode=1,metadata=dict(game_mode=1,master_name=['reimu','marisa'],slave_name=['marisa','reimu'],
        master_color=[0,1],slave_color=[0,1],spell=[0,0],mode=[0,0],player_name=['',''],background_id=1,bgm_id=101,difficulty=0,seed=9534))
    files['/native-session.nut']=('return '+expression(settings)+';').encode('ascii')
    menu=dict(scripts={},csv={},textures={})
    for name in ['BeginAnime','EndAnime']:
        files['/menu-'+name+'.bin']=extract(resources.read('data/script/menu.nut'),name)
    files['/menu-EndAnimeDelayed.bin']=extract(resources.read('data/script/menu.nut'),'EndAnimeDelayed',explicit_arguments=True)
    files['/menu-anime-task.bin']=extract(resources.read('data/script/menu.nut'),'Update',required_literals=('anime',))
    files['/graphics-create-sprite.bin']=extract(resources.read('data/script/graphics.nut'),'CreateSprite')
    for name in ['GetUpdaterVersion','GetVersionString']:
        files['/title-'+name+'.bin']=extract(resources.read('data/script/version.nut'),name)
    for path in ['data/system/component/menu_common.nut','data/system/component/cursor.nut',
                 'data/system/help/help.nut','data/system/cursor/cursor.nut','data/system/dialog/dialog.nut',
                 'data/system/pause/pause.nut','data/system/pause/pause_animation.nut','data/system/back/back.nut',
                 'data/system/component/ui_base.nut','data/system/config/config.nut','data/system/config/config_animation.nut',
                 'data/script/config.nut','data/system/title/title.nut','data/system/title/title_animation.nut','data/system/title/op.nut',
                 'data/system/key_config/key_config.nut','data/system/key_config/key_config_animation.nut',
                 'data/system/music_room/music_room.nut','data/system/music_room/music_room_animation.nut',
                 'data/system/replay_select/replay_select.nut','data/system/replay_select/replay_select_view.nut']:
        data=resources.read(path);digest=hashlib.sha256(data).hexdigest()
        row,=[r for r in catalog if r['path']==path and r['sha256']==digest]
        filename='/'+row['id']+'.bin';files[filename]=data;menu['scripts'][path]=filename
    import struct,zlib
    for index,path in enumerate(['data/system/component/item.csv','data/system/help/item.csv','data/system/pause/item.csv','data/system/config/item.csv']):
        payload=resources.read(path);packed,size=struct.unpack_from('<II',payload,5);data=zlib.decompress(payload[13:])
        if payload[:5]!=b'TFCS\0' or len(payload)!=13+packed or len(data)!=size:raise ValueError('unexpected menu CSV')
        filename=f'/menu-csv-{index}.bin';files[filename]=data;menu['csv'][path]=filename
    for path in ['data/system/dialog/mini_window.png','data/system/cursor/cursor.png','data/system/cursor/back.png','data/system/help/help.png','data/system/pause/pause.png',
                 'data/system/back/config_back2.png','data/system/back/config_front.png','data/system/config/config.png',
                 'data/system/title/title_back.png','data/system/title/title_logo_2.png','data/system/title/title_object_1.png','data/system/title/title_text.png',
                 'data/system/key_config/parts.png','data/system/key_config/parts_en.png','data/system/key_config/config_moji1.png',
                 'data/system/key_config/config_pad1.png','data/system/key_config/config_pad1_en.png',
                 'data/system/key_config/config_pad2.png','data/system/key_config/config_pad2_en.png',
                 'data/system/replay_select/replay_object.png']:
        image=bitmap(resources.read(path),None);menu['textures'][path]=[atlas,len(images),*image.size];images.append(image_url(image))
    from eft_info import point_materials
    menu['effects']=[];points={};petal_slots={}
    for index,name in enumerate(['cursor_flower_A','cursor_flower_B']):
        path='data/effect/'+name+'.eft';filename='/'+name+'.eft';files[filename]=resources.read(path)
        materials,petals=point_materials(resources,path,(0,))
        for resource,image in petals.items():
            if resource not in petal_slots:petal_slots[resource]=len(images);images.append(image_url(image))
        material=materials['0'];material['image']=petal_slots[material['resource']];points[str(index)]=material
        menu['effects'].append([filename,atlas,index])
    files['/menu-files.nut']=('return '+expression(menu)+';').encode('ascii')
    files['/menu_host.nut']=(ROOT/'src/menu_host.nut').read_bytes()
    from prepare_native_effect_mask import prepare as prepare_effect_mask
    mask_files,_=prepare_effect_mask(resources)
    files.update({'/'+name:raw for name,raw in mask_files.items()})
    files['/config_host.nut']=(ROOT/'src/config_host.nut').read_bytes()
    files['/title_host.nut']=(ROOT/'src/title_host.nut').read_bytes()
    import configparser
    ini=configparser.RawConfigParser();ini.read_string((resources.game/'config.ini').read_bytes().decode('cp932'))
    files['/title-profile.nut']=('return '+expression(dict(updater_version=ini.getint('updater','version'),offline_newest_version=-1))+';').encode('ascii')
    return files,{'images':images,'points':points}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('game',type=Path);p.add_argument('output',type=Path);args=p.parse_args()
    files,originals=prepare(GameResources(args.game));args.output.mkdir(parents=True,exist_ok=True)
    for name,data in files.items():(args.output/name.lstrip('/')).write_bytes(data)
    (args.output/'manifest.json').write_text(json.dumps({k.lstrip('/'):hashlib.sha256(v).hexdigest() for k,v in files.items()},indent=2)+'\n','utf8')
    (args.output/'originals.json').write_text(json.dumps(originals,indent=2)+'\n','utf8')
    print(f'Prepared{len(originals)} original talk animations;{sum(v["takes"] for v in originals.values())} takes')
