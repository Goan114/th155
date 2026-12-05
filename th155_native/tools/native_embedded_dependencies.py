"""Prepare every PAT6 EFT dependency without claiming emitter support."""
import hashlib
import io
import json
import struct
import zlib
from pathlib import PurePosixPath

from PIL import Image
from actor_sprites import GameResources
from eft_info import texture_key
from pat_timing import Reader
from pak_index import path_id


def pat_bindings(directory):
    bindings = {}
    patterns = sorted(directory.glob('actor-pattern-*.bin'))
    for path in patterns:
        raw = path.read_bytes()
        for motion, takes in Reader(raw).parse().items():
            for take_index, take in enumerate(takes):
                reader = Reader(raw)
                reader.pos = take.offset + 9
                reader.keys()
                for layer in range(reader.number(1)):
                    kind = reader.number(1)
                    reader.read(8)
                    if kind == 6:
                        reader.read(64)
                        name = bytes(reader.read(reader.number(4))).decode('cp932').rstrip('\0')
                        if PurePosixPath(name).name != name:
                            raise ValueError('unexpected PAT6 resource name: ' + name)
                        parameters = reader.number(4)
                        bindings.setdefault(name, []).append(dict(pattern=path.name,
                            motion=motion, take=take_index, layer=layer, parameters=parameters))
                    else:
                        if kind == 7:
                            reader.read(4)
                        reader.read({0:78, 1:84, 2:86, 3:82, 7:14, 128:78}[kind] * reader.number(2))
    return patterns, bindings


def eft_envelope(raw):
    """Read self-sized records; unknown emitter bodies remain opaque."""
    if len(raw) < 36 or raw[:4] != b'eft$':
        raise ValueError('invalid EFT header')
    offset = raw[3]
    emitters = []
    for index in range(raw[4]):
        size, kind = struct.unpack_from('<HB', raw, offset)
        if size < 5 or offset + size > len(raw):
            raise ValueError('invalid EFT record envelope')
        emitters.append(dict(index=index, kind=kind, bytes=size, factory_flags=raw[offset+4],
            sha256=hashlib.sha256(raw[offset:offset+size]).hexdigest()))
        offset += size
    count = raw[offset]
    offset += 1
    textures = []
    for _ in range(count):
        end = raw.index(b'\0', offset)
        name = raw[offset:end].decode('cp932')
        path = PurePosixPath(name)
        if path.is_absolute() or '..' in path.parts or path.suffix != '.nhtex':
            raise ValueError('unexpected EFT texture path: ' + name)
        textures.append(name)
        offset = end + 1
    if offset != len(raw):
        raise ValueError('trailing EFT payload')
    if len(set(map(texture_key, textures))) != len(textures):
        raise ValueError('colliding EFT texture keys')
    return emitters, textures


def native_texture(raw):
    """Keep original DDS mip chains; losslessly repackage PNG as BGRA TFBM."""
    if len(raw) < 48 or struct.unpack_from('<4Q', raw) != (32, 16, 32, len(raw)-48):
        raise ValueError('unsupported NHTEX envelope')
    payload = raw[48:]
    if payload[:4] == b'DDS ':
        if len(payload) < 128 or payload[84:88] not in (b'DXT1', b'DXT3', b'DXT5'):
            raise ValueError('unsupported NHTEX DDS payload')
        return payload, 'original DDS'
    if payload[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('unsupported NHTEX image payload')
    with Image.open(io.BytesIO(payload)) as image:
        image = image.convert('RGBA')
        width, height = image.size
        packed = zlib.compress(image.tobytes('raw', 'BGRA'))
    return b'TFBM\0' + struct.pack('<B4I', 32, width, height, width, len(packed)) + packed, 'lossless PNG to BGRA TFBM'


def material_metadata(directory, rows, unavailable=()):
    """Bind original descriptor fields;runtime gates emitter semantics separately."""
    filenames = sorted({t['prepared'] for row in rows for t in row['textures']})
    texture_ids = {name:i for i,name in enumerate(filenames)}
    global_textures={}
    for row in rows:
        for texture in row['textures']:
            value=texture_ids[texture['prepared']]
            if texture['key']in global_textures and global_textures[texture['key']]!=value:
                raise ValueError('conflicting global EFT texture key')
            global_textures[texture['key']]=value
    points, meshes, skipped = [], [], []
    ring_count=shine_count=spark_count=spiral_count=orb_count=0
    banks = []
    for atlas, row in enumerate(rows, 1000):
        banks.append((row['resource'],atlas))
        textures = {t['key']:texture_ids[t['prepared']] for t in row['textures']}
        raw = (directory/row['resource']).read_bytes()
        offset = 36
        for descriptor in row['emitters']:
            size = descriptor['bytes']
            block = raw[offset:offset+size]
            offset += size
            if block[4]&1:
                continue
            kind = descriptor['kind']
            if (kind,size) not in ((1,472),(2,284),(3,388),(4,288),(5,332),(7,320)):
                skipped.append(dict(resource=row['resource'],emitter=descriptor['index'],reason='unsupported emitter envelope'))
                continue
            technique = block[0xb0]
            key = struct.unpack_from('<I',block,8)[0]
            point_auxiliary=kind==1 and any(struct.unpack_from('<I',block,at)[0]for at in (0x3c,0x70)) and not block[0x5a]and not block[0x8e]
            masked_fallkick = row['resource']=='reimu_fallkick.eft' and kind==3 and key==3106983559 and struct.unpack_from('<I',block,0x3c)[0]==566997932
            if (technique not in (2,3,7) and not(kind in (1,2,4) and technique==4)) or (key and key not in textures and not masked_fallkick and not point_auxiliary) or struct.unpack_from('<4f',block,0xb4)!=(1.,1.,1.,1.):
                skipped.append(dict(resource=row['resource'],emitter=descriptor['index'],reason='unsupported material technique,key or tint'))
                continue
            blend = {2:1,3:2,4:3,7:6}[technique]
            texture = textures[key] if key in textures else 0xffffffff
            if kind in (2,3,4,5,7):
                auxiliary=[textures.get(struct.unpack_from('<I',block,offset)[0],0xffffffff) for offset in (0x3c,0x70)]
                meshes.append((atlas,descriptor['index'],texture,blend,*auxiliary))
                if kind==3:ring_count+=1
                elif kind==2:shine_count+=1
                elif kind==5:spiral_count+=1
                elif kind==4:orb_count+=1
                else:spark_count+=1
            elif not key and block[0x158]in(2,0x32) and block[0x159]==0x10 and block[0x15a]==1 and not block[0x26] and not any(struct.unpack_from('<I',block,a)[0]for a in(0x3c,0x70)):
                #Actual50f110 callback:three16-byte position/color vertices.
                #Geometry4 selects a dedicated untextured triangle shader path.
                points.append((atlas,descriptor['index'],0xffffffff,blend,4,0,1,*struct.unpack_from('<4f',block,12)))
            elif key and block[0x158] in (3,0x13,0x33) and block[0x26] in (0,1,2,3):
                if point_auxiliary:
                    texture=global_textures.get(key,0xffffffff)
                    auxiliary=[global_textures.get(struct.unpack_from('<I',block,offset)[0],0xffffffff)for offset in (0x3c,0x70)]
                    meshes.append((atlas,descriptor['index'],texture,blend,*auxiliary))
                geometry = 3 if block[0x158]==0x13 and block[0x159]>>4==2 else 2
                anchor = (block[0x15a]&15) | (16 if block[0x159]>>4 == 0 else 32 if block[0x159]>>4 == 2 else 0)
                interpolated = block[0x26]==2 or (block[0x26]==1 and block[0x2a]!=0)
                points.append((atlas,descriptor['index'],texture,blend,geometry,int(interpolated),anchor,*struct.unpack_from('<4f',block,12)))
            else:
                skipped.append(dict(resource=row['resource'],emitter=descriptor['index'],reason='unsupported point material layout'))
    out = io.BytesIO()
    def number(value):out.write(struct.pack('<I',value))
    def text(value):
        encoded = value.encode('cp932')
        number(len(encoded));out.write(encoded)
    unavailable=sorted(set(unavailable))
    out.write(b'TH155B03'if unavailable else b'TH155B02');number(len(banks))
    for name,atlas in banks:text(name);number(atlas)
    number(len(filenames))
    for filename in filenames:text(filename)
    number(len(points))
    for point in points:out.write(struct.pack('<7I4f',*point))
    number(len(meshes))
    for mesh in meshes:out.write(struct.pack('<6I',*mesh))
    if unavailable:
        number(len(unavailable))
        for name in unavailable:text(name)
    return out.getvalue(),dict(banks=len(banks),textures=len(filenames),point_materials=len(points),mesh_materials=len(meshes),ring_materials=ring_count,shine_materials=shine_count,spark_materials=spark_count,spiral_materials=spiral_count,orb_materials=orb_count,skipped=skipped)


def prepare_dependencies(directory, game, manifest):
    resources = GameResources(game)
    patterns, bindings = pat_bindings(directory)
    rows = []
    absent = []
    texture_rows = {}
    added_bytes = 0
    written = []

    def write(name, raw):
        nonlocal added_bytes
        path = directory / name
        digest = hashlib.sha256(raw).hexdigest()
        if path.exists():
            if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError('prepared dependency differs from original: ' + name)
        else:
            path.write_bytes(raw)
            added_bytes += len(raw)
            written.append(name)
        manifest[name] = digest
        return digest

    for name, uses in sorted(bindings.items()):
        original = 'data/effect/' + name
        if path_id(original.encode('cp932'))not in resources.files:
            # Preserve proven original absence. Retail disables both PAT6 key
            # gates for these names;never manufacture an EFT or a texture.
            absent.append(dict(resource=name,original=original,bindings=uses))
            continue
        raw = resources.read(original)
        emitters, textures = eft_envelope(raw)
        digest = write(name, raw)
        for texture in textures:
            source = 'data/effect/' + texture
            if source not in texture_rows:
                encoded = resources.read(source)
                payload, encoding = native_texture(encoded)
                filename = 'embedded-image-' + hashlib.sha256(payload).hexdigest() + '.bin'
                prepared_hash = write(filename, payload)
                texture_rows[source] = dict(original=source, original_sha256=hashlib.sha256(encoded).hexdigest(),
                    original_bytes=len(encoded), prepared=filename, prepared_sha256=prepared_hash,
                    prepared_bytes=len(payload), encoding=encoding)
        rows.append(dict(resource=name, original=original, sha256=digest, bindings=uses,
            emitters=emitters, textures=[dict(name=t, key=texture_key(t), source='data/effect/'+t,
                prepared=texture_rows['data/effect/'+t]['prepared']) for t in textures]))
    report = dict(scope='Dependency preparation only;does not enable or accept emitter kernels/materials/GPU output.',
        pattern_banks=len(patterns), resources=len(rows), bindings=sum(map(len, bindings.values())),
        unique_texture_sources=len(texture_rows), unique_prepared_textures=len({t['prepared'] for t in texture_rows.values()}),
        rows=rows, textures=list(texture_rows.values()),absent_original_dependencies=absent)
    write('embedded-dependencies.json', (json.dumps(report, ensure_ascii=False, indent=2)+'\n').encode('utf8'))
    metadata, materials = material_metadata(directory, rows,[r['resource']for r in absent])
    write('embedded-materials.bin', metadata)
    return dict(pattern_banks=report['pattern_banks'], resources=report['resources'], bindings=report['bindings'],
        unique_texture_sources=report['unique_texture_sources'], unique_prepared_textures=report['unique_prepared_textures'],
        added_bytes=added_bytes, written_files=written, materials=materials,absent_original_dependencies=absent,emitter_support_accepted=False)
