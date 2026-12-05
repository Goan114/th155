"""Prepare the unchanged retail story selector and its two language resources."""
import hashlib
import json
from pathlib import PurePosixPath
import struct
import zlib

from actor_sprites import bitmap,image_url
from closure import Closure
from talk_resources import expression


def prepare(resources,atlas):
    files={};sources={};scripts={};textures={};tables={};images=[]
    def read(path):
        raw=resources.read(path);sources[path]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest());return raw
    names=['story_select_action','story_select_animation','animation_story_character','animation_story_title','animation_stage_title']
    for name in names:
        path='data/system/select/script/'+name+'.nut';filename='/story-'+name+'.bin'
        scripts[path]=filename;files[filename]=read(path)
    files['/story-stage-api.bin']=read('data/script/stage.nut')
    literals=Closure(files['/story-story_select_action.bin']).functions[0][1]
    characters=[n.decode('ascii') for n in literals[literals.index(b'story_list_base')+1:literals.index(b'slave_list')]]
    for i,name in enumerate(characters):
        path='data/story/stage_list/'+name+'.csv';raw=read(path)
        size,decoded=struct.unpack_from('<II',raw,5);content=zlib.decompress(raw[13:])
        assert raw[:5]==b'TFCS\0' and len(raw)==13+size and len(content)==decoded
        filename='/story-stages-'+str(i)+'.bin';tables[path]=filename;files[filename]=content
    path='data/system/select/story_pic/story_pic.pat';pictures=json.loads(read(path).decode('cp932'))
    files['/story-pictures.nut']=('return '+expression(pictures)+';').encode('ascii')
    def texture(path):
        if path in textures:return
        image=bitmap(read(path),None);textures[path]=[atlas,len(images),*image.size];images.append(image_url(image))
    for take in pictures['take']:
        for layer in take['layer']:
            for element in layer['element']:texture(str(PurePosixPath(path).parent/element['name']))
    for name in characters:
        for lang in ['', 'en_']:
            for stem in ['name','title','stage']:texture('data/system/select/story_title/'+stem+'_'+lang+name+'.png')
    data=dict(scripts=scripts,textures=textures,csv=tables,portraits=path)
    files['/story-select-data.nut']=('return '+expression(data)+';').encode('ascii')
    return files,[dict(images=images)],sources
