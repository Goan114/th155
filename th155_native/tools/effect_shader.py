"""Locate the pinned retail basic textured shader package without executing it."""
import hashlib
import json
import struct
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def read_va(image,address,size):
    pe=struct.unpack_from('<I',image,60)[0]
    if image[:2]!=b'MZ' or image[pe:pe+4]!=b'PE\0\0' or struct.unpack_from('<I',image,pe+52)[0]!=0x400000:
        raise ValueError('unexpected retail PE layout')
    count=struct.unpack_from('<H',image,pe+6)[0]
    sections=pe+24+struct.unpack_from('<H',image,pe+20)[0]
    rva=address-0x400000
    for n in range(count):
        va,raw_bytes,raw_offset=struct.unpack_from('<III',image,sections+40*n+12)
        if va<=rva and rva+size<=va+raw_bytes:
            return image[raw_offset+rva-va:raw_offset+rva-va+size]
    raise ValueError(f'retail address outside file-backed sections: {address:x}')


def basic_textured(reference,animated=False,technique=3):
    image=reference.read_bytes()
    version=json.loads((ROOT/'evidence/version.json').read_text('utf8'))
    if hashlib.sha256(image).hexdigest()!=version['files']['th155.exe']['sha256']:
        raise ValueError('unexpected retail shader executable')
    # 52187c initializes global 8dbd2c from package 82fae0. 514090 selects it
    # for a present texture with unit material color/contrast and no UV animation.
    # 4ea6c4 installs 7ee8b0 at the EFT world +a0. 50db30 takes
    # 50e0f0 when the texture descriptor enables three-frame interpolation;
    # that path submits 50f460 vertices and does not call the basic package.
    base=0x7ee8b0 if animated else 0x82fae0
    vs_offset,vs_size,ps_table_offset,ps_count=struct.unpack('<4Q',read_va(image,base,32))
    if vs_offset!=32 or ps_count!=6:
        raise ValueError('unexpected retail basic shader package')
    config=struct.unpack('<8I',read_va(image,0x89b060+technique*32,32))
    pixel_index=config[7]
    blend=struct.unpack('<I',read_va(image,0x849684+technique*4,4))[0]
    if technique not in (2,3,7) or pixel_index!=(2 if technique==7 else 0) or blend!=({2:1,3:2,7:6}[technique]) or \
       config[:4]!=((1,7,1,0) if technique==7 else (1,4,5 if technique==2 else 1,0)):
        raise ValueError('unexpected retail basic textured technique')
    entry=base+16+ps_table_offset+16*pixel_index
    ps_offset,ps_size=struct.unpack('<2Q',read_va(image,entry,16))
    codes=[read_va(image,base+vs_offset,vs_size),read_va(image,entry+ps_offset,ps_size)]
    for data in codes:
        if data[:4]!=b'DXBC' or struct.unpack_from('<I',data,24)[0]!=len(data):
            raise ValueError('unexpected retail DXBC envelope')
    return codes,{'package_va':f'0x{base:x}','package_global':'EFT world +0xa0' if animated else '0x8dbd2c',
                  'vertex_va':f'0x{base+vs_offset:x}','pixel_va':f'0x{entry+ps_offset:x}',
                  'pixel_index':pixel_index,'technique':technique,'blend':blend,
                  'vertex_sha256':hashlib.sha256(codes[0]).hexdigest(),
                  'pixel_sha256':hashlib.sha256(codes[1]).hexdigest()}


def ring_untextured(reference,textured=False):
    image=reference.read_bytes()
    version=json.loads((ROOT/'evidence/version.json').read_text('utf8'))
    if hashlib.sha256(image).hexdigest()!=version['files']['th155.exe']['sha256']:
        raise ValueError('unexpected retail shader executable')
    # 4ea043 installs package 8160c8 at EFT world+30. 4f2270 indexes
    # world+28 with render type 1 (untextured billboard ring).
    # Type 2 uses package 813608 installed at world+38 by 4ea0bf.
    base=0x813608 if textured else 0x8160c8
    vs_offset,vs_size,ps_table_offset,ps_count=struct.unpack('<4Q',read_va(image,base,32))
    config=struct.unpack('<8I',read_va(image,0x89b060+3*32,32))
    if vs_offset!=32 or ps_count!=6 or config[7]!=0 or struct.unpack('<I',read_va(image,0x849684+12,4))[0]!=2:
        raise ValueError('unexpected untextured ring technique')
    entry=base+16+ps_table_offset
    ps_offset,ps_size=struct.unpack('<2Q',read_va(image,entry,16))
    codes=[read_va(image,base+vs_offset,vs_size),read_va(image,entry+ps_offset,ps_size)]
    for code in codes:
        if code[:4]!=b'DXBC' or struct.unpack_from('<I',code,24)[0]!=len(code):raise ValueError('unexpected ring DXBC')
    return codes,{'package_va':hex(base),'package_global':'EFT world +0x38' if textured else 'EFT world +0x30','render_type':2 if textured else 1,
                  'vertex_va':hex(base+vs_offset),'pixel_va':hex(entry+ps_offset),
                  'pixel_index':0,'technique':3,'blend':2,
                  'vertex_sha256':hashlib.sha256(codes[0]).hexdigest(),
                  'pixel_sha256':hashlib.sha256(codes[1]).hexdigest()}


def basic_untextured(reference,technique=3):
    image=reference.read_bytes()
    version=json.loads((ROOT/'evidence/version.json').read_text('utf8'))
    if hashlib.sha256(image).hexdigest()!=version['files']['th155.exe']['sha256']:
        raise ValueError('unexpected retail shader executable')
    # 5217f9 loads 831068 into global 8dbd24. 514121..5141c2 selects
    # package zero for absent textures and unit material color/contrast.
    base=0x831068
    vs_offset,vs_size,table,count=struct.unpack('<4Q',read_va(image,base,32))
    config=struct.unpack('<8I',read_va(image,0x89b060+technique*32,32))
    blend=struct.unpack('<I',read_va(image,0x849684+4*technique,4))[0]
    if technique not in (2,3) or vs_offset!=32 or count!=6 or config[7]!=0 or blend!={2:1,3:2}[technique]:
        raise ValueError('unexpected untextured trajectory shader')
    entry=base+16+table;ps_offset,ps_size=struct.unpack('<2Q',read_va(image,entry,16))
    codes=[read_va(image,base+vs_offset,vs_size),read_va(image,entry+ps_offset,ps_size)]
    for code in codes:
        if code[:4]!=b'DXBC' or struct.unpack_from('<I',code,24)[0]!=len(code):raise ValueError('unexpected trajectory DXBC')
    return codes,{'package_va':hex(base),'package_global':'0x8dbd24','technique':technique,'blend':blend,'pixel_index':0,
                  'vertex_sha256':hashlib.sha256(codes[0]).hexdigest(),'pixel_sha256':hashlib.sha256(codes[1]).hexdigest()}
