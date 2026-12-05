"""Serialize calibrated model/sprite data for the Windows renderer (private assets)."""
import base64
import hashlib
import io
import json
import struct

from PIL import Image


def write_visuals(art,scene,path,*,supplemental=False,first_atlas=0):
    textures=[];texture_ids={};images=[];frames=[];point_materials=[];trails=[];circles=[];ring_texture=None;dash_texture=None
    def texture(url):
        compressed=isinstance(url,dict)
        key=hashlib.sha256((json.dumps(url,sort_keys=True) if compressed else url).encode('ascii')).digest()
        if key not in texture_ids:
            if compressed:
                texture_data=(url['width'],url['height'],url['format'],base64.b64decode(url['pixels']))
            else:
                image=Image.open(io.BytesIO(base64.b64decode(url.split(',',1)[1]))).convert('RGBA')
                texture_data=(*image.size,28,image.tobytes())
            texture_ids[key]=len(textures);textures.append(texture_data)
        return texture_ids[key]
    for atlas,entry in enumerate(art,first_atlas):
        ids=[texture(url) for url in entry['images']]
        images.extend((atlas,index,tid) for index,tid in enumerate(ids))
        if 'ringImage' in entry:ring_texture=ids[entry['ringImage']]
        if atlas==20:dash_texture=ids[0]
        for emitter,material in entry.get('points',{}).items():
            emitter=int(emitter)
            geometry=material.get('geometry','billboard' if emitter==2 else 'directional')
            point_materials.append((atlas,emitter,ids[material['image']],material['blend'],
                                    ['directional','billboard','rotated','trailing'].index(geometry),
                                    int(material.get('animated',emitter==0)),material.get('anchor',1),*material['uv']))
        for identity,trail in entry.get('trails',{}).items():
            motion,take=map(int,identity.split('/'))
            for bank,mapping in enumerate(entry['banks']):
                layers=[]
                for layer in trail['layers']:
                    slot,u,v,w,h,argb=layer['keys'][0]
                    layers.append((ids[mapping[slot]],u,v,w,h,argb))
                trails.append((atlas,bank,motion,take,layers))
        if atlas in (5,23):
            for identity,layers in entry.get('dynamic',{}).items():
                motion,take=map(int,identity.split('/'))
                if atlas==5 and (motion,take)!=(1010,0):continue
                if atlas==23 and (motion!=42 or take not in (2,3)):continue
                if len(layers)!=1:raise ValueError('unsupported common charge circle layer count')
                for key,record in enumerate(layers[0]['keys']):
                    inner,outer,segments=record['parameters']
                    if segments<=0:raise ValueError('unsupported charge circle geometry')
                    slot=record['texture'][0]
                    for bank,mapping in enumerate(entry['banks']):
                        circles.append((atlas,motion,take,key,bank,ids[mapping[slot]],segments,layers[0]['blend'],record['argb'],*record['matrix']))
        for motion,takes in entry.get('frames',{}).items():
            for take,keys in enumerate(takes):
                for key,layers in enumerate(keys):
                    for bank,mapping in enumerate(entry['banks']):
                        frames.append((atlas,int(motion),take,key,bank,
                                       [(ids[mapping[layer[0]]],*layer[1:]) for layer in layers]))
    stage_ids=[texture(url)if url is not None else 0xffffffff for url in scene['textures']]
    with path.open('wb') as out:
        def numbers(fmt,*values):out.write(struct.pack('<'+fmt,*values))
        out.write(b'TH155V02');numbers('I',len(textures))
        for width,height,format,pixels in textures:
            numbers('4I',width,height,format,len(pixels));out.write(pixels)
        numbers('I',len(images))
        for row in images:numbers('III',*row)
        numbers('I',len(frames))
        for atlas,motion,take,key,bank,layers in frames:
            numbers('6I',atlas,motion,take,key,bank,len(layers))
            for layer in layers:
                tid,sx,sy,w,h,a,b,c,d,x,y,argb,blend,*skew=layer
                skew=skew or [0,0]
                numbers('I10fII2f',tid,sx,sy,w,h,a,b,c,d,x,y,argb,blend,*skew)
        # ModelController 560050 / insertion comparator 561440 compares the
        # original std::string bytes at template+50, not decoded Unicode names.
        meshes=sorted(scene['meshes'],key=lambda m:m['name'].encode('cp932'))
        numbers('I',len(meshes))
        for mesh in meshes:
            positions=base64.b64decode(mesh['positions']);uv=base64.b64decode(mesh['uv'])
            indices=base64.b64decode(mesh['indices'])
            numbers('16f',*mesh['matrix'])
            numbers('II',len(positions)//12,len(indices)//2)
            out.write(positions);out.write(uv);out.write(indices)
            numbers('I',len(mesh['batches']))
            for first,count,slot in mesh['batches']:numbers('III',first,count,stage_ids[slot])
    if supplemental:
        return dict(file=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                    bytes=path.stat().st_size,textures=len(textures),sprite_frames=len(frames),
                    first_atlas=first_atlas,atlases=len(art),format_version=2)
    effect_path=path.with_name('effects.bin')
    with effect_path.open('wb') as out:
        def numbers(fmt,*values):out.write(struct.pack('<'+fmt,*values))
        out.write(b'TH155E01');numbers('I',len(point_materials))
        for row in point_materials:numbers('7I4f',*row)
        numbers('I',len(trails))
        for atlas,bank,motion,take,layers in trails:
            numbers('5I',atlas,bank,motion,take,len(layers))
            for layer in layers:numbers('I4fI',*layer)
        numbers('II',ring_texture,dash_texture)
    circle_path=path.with_name('circles.bin')
    with circle_path.open('wb') as out:
        out.write(b'TH155C01');out.write(struct.pack('<I',len(circles)))
        for row in circles:out.write(struct.pack('<9I16f',*row))
    return dict(file=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                bytes=path.stat().st_size,textures=len(textures),sprite_frames=len(frames),meshes=len(meshes),
                format_version=2,
                stage_compressed_textures=[dict(texture=stage_ids[i],**{k:v for k,v in row.items() if k!='pixels'})
                                           for i,row in enumerate(scene['textures']) if isinstance(row,dict)],
                mesh_order='ascending CP932 name bytes (retail ModelController sort)',
                effects_file=effect_path.name,effects_sha256=hashlib.sha256(effect_path.read_bytes()).hexdigest(),
                circles_file=circle_path.name,circles_sha256=hashlib.sha256(circle_path.read_bytes()).hexdigest(),circle_frames=len(circles),
                point_materials=len(point_materials),trail_frames=len(trails),
                source='Effective local PAKs via the calibrated shared sprite/model decoders')


def maximum_atlas(path):
    with path.open('rb')as stream:
        if stream.read(8)!=b'TH155V02':raise ValueError('unsupported native visual format')
        count,=struct.unpack('<I',stream.read(4))
        for _ in range(count):
            width,height,fmt,size=struct.unpack('<4I',stream.read(16));stream.seek(size,1)
        count,=struct.unpack('<I',stream.read(4))
        return max(row[0]for row in struct.iter_unpack('<3I',stream.read(12*count)))
