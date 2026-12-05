"""Append the two retail OP textures without renumbering existing visual data."""
import hashlib
from pathlib import Path
import shutil
import struct
import zlib
from actor_sprites import bitmap
from talk_resources import expression,ROOT
from eft_info import point_materials


def prepare(resources,visuals,loading=False):
    paths=['data/system/title/op_000.png','data/system/title/op_001.png'];images=[];sources={}
    for path in paths:
        raw=resources.read(path);image=bitmap(raw,None).convert('RGBA');images.append(image)
        sources[path]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),width=image.width,height=image.height)
    point_images={};effects={};materials=[];files={}
    for side in range(2):
        path=f'data/effect/chara_pick_{side+1}p.eft';raw=resources.read(path);filename=f'/boot-pick-{side+1}.eft';files[filename]=raw
        sources[path]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
        points,textures=point_materials(resources,path,(0,1,2))
        for resource,image in textures.items():
            if resource not in point_images:
                point_images[resource]=len(images);images.append(image.convert('RGBA'))
                data=resources.read(resource);sources[resource]=dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
        for index in range(3):materials.append((side*3+index,point_images[points[str(index)]['resource']],points[str(index)]))
        effects[10+side]=dict(file=filename,emitters=[[index,side*3+index]for index in range(3)])
    logo_path='data/system/boot/boot.png'
    if loading:
        from extract_closure import extract
        logo=resources.read(logo_path)
        images.append(bitmap(logo,None).convert('RGBA'))
        actor=resources.read('data/script/actor.nut')
        scene=resources.read('data/system/boot/boot.nut')
        files['/loading-actor-init.bin']=extract(actor,'Initialize')
        files['/loading-scene.bin']=scene
        files['/loading_host.nut']=(ROOT/'src/loading_host.nut').read_bytes()
        for path,raw in [(logo_path,logo),('data/script/actor.nut',actor),('data/system/boot/boot.nut',scene)]:
            sources[path]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    temporary=visuals.with_suffix('.boot.tmp');textures={}
    with visuals.open('rb')as old,temporary.open('wb')as out:
        if old.read(8)!=b'TH155V02':raise ValueError('startup textures require native visuals version2')
        count,=struct.unpack('<I',old.read(4));texture_begin=old.tell()
        for _ in range(count):
            width,height,format,size=struct.unpack('<4I',old.read(16));old.seek(size,1)
        texture_end=old.tell();entries,=struct.unpack('<I',old.read(4));mapping=old.read(entries*12)
        atlas=1+max(a for a,b,c in struct.iter_unpack('<3I',mapping));tail=old.tell()
        out.write(b'TH155V02'+struct.pack('<I',count+len(images)));old.seek(texture_begin)
        remaining=texture_end-texture_begin
        while remaining:
            raw=old.read(min(1048576,remaining))
            if not raw:raise ValueError('truncated original visual textures')
            out.write(raw);remaining-=len(raw)
        for image in images:
            raw=image.tobytes();out.write(struct.pack('<4I',image.width,image.height,28,len(raw)));out.write(raw)
        out.write(struct.pack('<I',entries+len(images)));out.write(mapping)
        for index,image in enumerate(images):
            if loading and index==len(images)-1:
                out.write(struct.pack('<3I',atlas,2,count+index))
                textures[logo_path]=[atlas,2,*image.size]
            else:
                out.write(struct.pack('<3I',atlas if index<2 else atlas+1,index if index<2 else index-2,count+index))
        for index,path in enumerate(paths):textures[path]=[atlas,index,*images[index].size]
        old.seek(tail);shutil.copyfileobj(old,out)
    temporary.replace(visuals)
    effect_path=visuals.with_name('effects.bin');temporary=effect_path.with_suffix('.boot.tmp')
    with effect_path.open('rb')as old,temporary.open('wb')as out:
        if old.read(8)!=b'TH155E01':raise ValueError('startup particles require native effect materials')
        n,=struct.unpack('<I',old.read(4));out.write(b'TH155E01'+struct.pack('<I',n+len(materials)));out.write(old.read(n*44))
        for emitter,image,material in materials:
            out.write(struct.pack('<7I4f',atlas+1,emitter,count+image,material['blend'],
                ['directional','billboard','rotated','trailing'].index(material['geometry']),0,material['anchor'],*material['uv']))
        shutil.copyfileobj(old,out)
    temporary.replace(effect_path)
    for entry in effects.values():entry['atlas']=atlas+1
    csv_path='data/system/ed/staffroll.csv';raw=resources.read(csv_path);packed,size=struct.unpack_from('<II',raw,5);data=zlib.decompress(raw[13:])
    if raw[:5]!=b'TFCS\0' or len(raw)!=packed+13 or len(data)!=size:raise ValueError('unexpected OP staffroll CSV')
    sources[csv_path]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    raw=resources.read('data/script/initialize.nut')
    sources['data/script/initialize.nut']=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),scope='startup srand(timeGetTime) contract;full multi-mode module not executed')
    registry=dict(textures=textures,csv={csv_path:'/boot-staffroll.bin'},effects=effects)
    if loading:registry['loading']='/loading_host.nut'
    files.update({'/boot-staffroll.bin':data,'/boot_host.nut':(ROOT/'src/boot_host.nut').read_bytes(),
           '/boot-files.nut':('return '+expression(registry)+';').encode('ascii')})
    return files,dict(sources=sources,texture_atlas=atlas,point_atlas=atlas+1,added_textures=len(images),added_point_materials=len(materials),base_texture_ids_preserved=True,
        effects_sha256=hashlib.sha256(effect_path.read_bytes()).hexdigest(),
        visual_sha256=hashlib.sha256(visuals.read_bytes()).hexdigest(),visual_bytes=visuals.stat().st_size)
