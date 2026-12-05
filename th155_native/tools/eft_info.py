"""Inspect retail point/ring EFT records and PNG/BC1 NHTEX assets."""
import argparse
import hashlib
import io
import json
import struct
from pathlib import Path, PurePosixPath

from PIL import Image
from actor_sprites import GameResources


def texture_key(name):
    # 0x517da0 ASCII-uppercase, then 0x57e570 FNV-1 (multiply before XOR).
    # This is distinct from the archive's normalized and negated FNV-1a ID.
    value=0x811c9dc5
    for byte in name.encode('cp932'):
        if 97<=byte<=122:
            byte-=32
        value=((value*0x1000193)&0xffffffff)^byte
    return value


def point_materials(resources,path,indices=(1,3)):
    payload=resources.read(path)
    layout=parse(payload)
    textures={texture_key(name):name for name in layout['textures']}
    if len(textures)!=len(layout['textures']):
        raise ValueError('colliding EFT texture keys')
    for row in layout['emitters']:
        if row['kind']!=1:continue
        if struct.unpack_from('<I',payload,row['offset']+8)[0] not in textures:
            raise ValueError('EFT emitter texture key absent from its footer')
    materials={}
    images={}
    for index in indices:
        offset=layout['emitters'][index]['offset']
        block=payload[offset:offset+472]
        recovery=path=='data/effect/recover.eft'
        aura=path=='data/effect/hyoui_aura.eft'
        star=path=='data/effect/stun_star.eft' and index==0
        dash=path=='data/effect/dashLine.eft' and index==0
        round_ko=path=='data/effect/round_ko.eft'
        team_break=path=='data/effect/kanzen_hyoui.eft'
        round_text=path in tuple('data/effect/round_'+str(n)+'_long.eft' for n in range(1,6)) or path in ('data/effect/round_fight.eft','data/effect/round_timeup.eft','data/effect/round_draw.eft')
        flower=path=='data/effect/kanzen_hyouiB.eft' and index in (0,1,4)
        cursor=path in ('data/effect/cursor_flower_A.eft','data/effect/cursor_flower_B.eft')
        pick=path in ('data/effect/chara_pick_1p.eft','data/effect/chara_pick_2p.eft')
        hit=path in ('data/effect/hit_spark_low.eft','data/effect/hit_spark_mid.eft','data/effect/hit_spark_high.eft','data/effect/hit_spark_front.eft','data/effect/hit_spark_upper.eft','data/effect/hit_spark_under.eft')
        graze=path=='data/effect/graze_petal.eft' and index==0
        if hit:
            directional=path.endswith(('hit_spark_upper.eft','hit_spark_under.eft'))
            allowed=(0,1,3) if path.endswith('hit_spark_low.eft') else (0,1,3,5) if directional else (0,1,3,4)
            if index not in allowed:raise ValueError('unsupported hit quad material')
            geometry=bytes((0x33,0x10,2)) if directional and index==5 else bytes((3,0x10,0x91 if index==0 and path.endswith('hit_spark_under.eft') else 0x61 if index==1 and path.endswith('hit_spark_mid.eft') else 1))
        else:
            geometry=bytes((0x33,0x10,0x41 if index==0 else 1)) if flower and index!=1 else bytes((3,0x10,1)) if index==2 or recovery or flower or aura or star else bytes((0x13,0,1))
        sheet=bytes((3,2,1,0,0,0)) if hit else bytes((3,2,2,0,1,0)) if flower or aura else bytes((2,2,2,2,1,0))
        sheet_ok=not block[0x26] or ((hit or flower or aura or index==0) and block[0x26:0x2c]==sheet)
        if dash:geometry=bytes((0x13,0x20,1))
        if round_ko:geometry=bytes((3,0x10,1))
        if team_break:geometry=bytes((3,0x10,1))
        if cursor:geometry=bytes((3,0,1))
        if pick:geometry=bytes((0x13,0,1))if index==1 else bytes((3,0x10,1))
        if graze:geometry=bytes((3,0x10,2));sheet_ok=block[0x26:0x2c]==bytes((3,2,2,0,0,0))
        if round_text:geometry=bytes((3,0x10,0x71 if path.endswith('round_1_long.eft') and index==0 else 0x21 if path.endswith('round_2_long.eft') and index==0 else 1))
        technique=7 if (aura and index==0) or dash else 2 if flower or star else 3
        if round_ko:technique=(2,3,7,2,2,3)[index]
        if round_text:technique=block[0xb0]
        if team_break:technique=2 if index<2 else 3
        if team_break:sheet_ok=not block[0x26] or block[0x26:0x2c]==bytes((3,2,2,0,1,0))
        if cursor:sheet_ok=block[0x26:0x2c]==bytes((3,2,2,0,1,0));technique=2
        if pick:sheet_ok=not block[0x26]or block[0x26:0x2c]==bytes((3,2,2,0,1,0));technique=3
        if (index not in (0,1,2,3) and not flower and not round_ko and not round_text and not (hit and index in allowed)) or block[0x158:0x15b]!=geometry or block[0xb0]!=technique or (round_text and technique not in (2,3,7)) or (block[0xec]&8 and not (aura or star)) or \
           not sheet_ok or \
           struct.unpack_from('<4f',block,0xb4)!=(1.,1.,1.,1.):
            raise ValueError('unsupported muzzle quad material')
        name=textures[struct.unpack_from('<I',block,8)[0]]
        resource=str(PurePosixPath(path).parent/name)
        if resource not in images:
            images[resource]=nhtex_image(resources.read(resource))
        materials[str(index)]={'resource':resource,'uv':list(struct.unpack_from('<4f',block,12)),
                               'technique':technique,'blend':6 if technique==7 else 1 if flower or star else 2}
        if recovery or (path=='data/effect/kanzen_hyouiB.eft' and index==2):
            materials[str(index)].update(geometry='billboard',animated=False)
        elif flower or aura or hit or star:materials[str(index)].update(geometry='rotated',animated=False)
        if hit:materials[str(index)]['anchor']=block[0x15a]&15
        if dash:materials[str(index)].update(geometry='trailing',animated=False)
        if round_ko:materials[str(index)].update(geometry='billboard',animated=False,blend=6 if technique==7 else 1 if technique==2 else 2)
        if round_text:
            rotated=block[0xf0]==0x10 or struct.unpack_from('<I',block,0xec)[0]==0x60340
            materials[str(index)].update(geometry='rotated' if rotated else 'billboard',animated=False,anchor=block[0x15a]&15,blend=6 if technique==7 else 1 if technique==2 else 2)
        if team_break:materials[str(index)].update(geometry='rotated' if index<2 else 'billboard',animated=False,blend=1 if technique==2 else 2)
        if cursor:materials[str(index)].update(geometry='rotated',animated=False,blend=1,anchor=17)
        if pick:materials[str(index)].update(geometry='rotated'if index==1 else'billboard',animated=False,blend=2,anchor=1)
        if graze:materials[str(index)].update(geometry='rotated',animated=False,blend=2,anchor=2)
    return materials,images


def parse(data):
    # 0x4ec5c0 copies the header size encoded in magic[3], then header[4] records.
    if data[:4]!=b"eft$" or len(data)<36:
        raise ValueError("expected a 36-byte retail EFT header")
    offset=data[3]
    emitters=[]
    for _ in range(data[4]):
        if offset+4>len(data):
            raise ValueError("truncated EFT record header")
        size,kind=struct.unpack_from("<HB",data,offset)
        # Factory 4eac60: kind 1 allocates 1d8, kind 3 allocates 184.
        # Their common envelope is shared; their payload layouts are not.
        # Kind 7's descriptor constructor 4fdfa0 sets size=140h and kind=7;
        # its emitter constructor 4fe0c0 uses descriptor+164h and 150h slots.
        # Parsing its envelope does not imply support in the point renderer.
        # Kind 5: descriptor factory 4ead41/4f9e50, tEftSpiral emitter
        # 4ebb90/4f9fa0. Envelope support does not enable its renderer.
        # Kind2 tEftShine:4eacba calls descriptor constructor4f4bd0,
        # which writes size11ch and kind2. Envelope support is not rendering.
        # Kind4 tEftOrb:descriptor4f8130 writes120h;emitter4f81f0.
        if (kind,size) not in ((1,472),(2,284),(3,388),(4,288),(5,332),(7,320)) or offset+size>len(data):
            raise ValueError("unsupported or truncated EFT emitter")
        block=data[offset:offset+size]
        # 0x4eac75 allocates 0x1d8, 0x4ede4e allocates +0xdc 0x210-byte particles.
        row={"offset":offset,"bytes":size,"kind":kind,
             "sha256":hashlib.sha256(block).hexdigest()}
        if kind==1:row['capacity']=struct.unpack_from("<H",block,0xdc)[0]
        elif kind==3:row['segments']=block[0xe0]
        elif kind in (5,7):row['capacity']=struct.unpack_from('<H',block,0xdc)[0]
        emitters.append(row)
        offset+=size
    if offset>=len(data):
        raise ValueError("missing EFT texture table")
    texture_count=data[offset]
    offset+=1
    textures=[]
    for _ in range(texture_count):
        end=data.find(b"\0",offset)
        if end<0:
            raise ValueError("unterminated EFT texture name")
        name=data[offset:end].decode("cp932")
        path=PurePosixPath(name)
        if path.is_absolute() or ".." in path.parts or path.suffix!=".nhtex":
            raise ValueError("unexpected EFT texture path")
        textures.append(name)
        offset=end+1
    if offset!=len(data):
        raise ValueError("trailing EFT data")
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),
            "header_bytes":data[3],"header_scalars_at_0x14":list(struct.unpack_from("<4f",data,20)),
            "emitters":emitters,"textures":textures}


def bc1_image(data, *, mesa=False):
    if len(data)<128 or data[:4]!=b'DDS ' or struct.unpack_from('<I',data,4)[0]!=124 or data[84:88]!=b'DXT1':
        raise ValueError('expected legacy BC1 DDS')
    height,width=struct.unpack_from('<2I',data,12)
    blocks_x,blocks_y=(width+3)//4,(height+3)//4
    if not 0<width<=4096 or not 0<height<=4096 or len(data)!=128+blocks_x*blocks_y*8:
        raise ValueError('unexpected BC1 DDS geometry/payload')
    pixels=bytearray(width*height*4)
    last_weight=170 if mesa else 171
    for by in range(blocks_y):
        for bx in range(blocks_x):
            first,last,indices=struct.unpack_from('<HHI',data,128+8*(by*blocks_x+bx))
            colors=[]
            for value in (first,last):
                r,g,b=value>>11,(value>>5)&63,value&31
                colors.append(((r<<3)|(r>>2),(g<<2)|(g>>4),(b<<3)|(b>>2),255))
            a,b=colors
            if first>last:
                # Calibrated against original DXBC sampling an actual BC1 SRV
                # on WARP. Pillow's /3 palette differs in 6056 atlas channels.
                colors.extend([tuple((171*a[n]+85*b[n])>>8 for n in range(3))+(255,),
                               tuple(a[n]+(((b[n]-a[n])*last_weight)>>8) for n in range(3))+(255,)])
            else:colors.extend([tuple((a[n]+b[n]+int(mesa))//2 for n in range(3))+(255,),(0,0,0,0)])
            for i in range(16):
                x,y=bx*4+i%4,by*4+i//4
                if x<width and y<height:
                    offset=(y*width+x)*4
                    pixels[offset:offset+4]=bytes(colors[(indices>>(2*i))&3])
    return Image.frombytes('RGBA',(width,height),bytes(pixels))


def bc3_image(data, *, mesa=False):
    if len(data)<128 or data[:4]!=b'DDS ' or struct.unpack_from('<I',data,4)[0]!=124 or data[84:88]!=b'DXT5':
        raise ValueError('expected legacy BC3 DDS')
    height,width=struct.unpack_from('<2I',data,12)
    blocks_x,blocks_y=(width+3)//4,(height+3)//4
    if not 0<width<=4096 or not 0<height<=4096 or len(data)!=128+blocks_x*blocks_y*16:
        raise ValueError('unexpected BC3 DDS geometry/payload')
    pixels=bytearray(width*height*4)
    last_weight=170 if mesa else 171
    for by in range(blocks_y):
        for bx in range(blocks_x):
            offset=128+16*(by*blocks_x+bx)
            first,last=data[offset:offset+2];alpha=[first,last]
            # Alpha rounding and the 171/85 color weights below are calibrated
            # against retail DXBC sampling the original compressed texture on WARP.
            if mesa:
                steps=7 if first>last else 5
                alpha.extend(first+(((last-first)*(255*i//steps))>>8) for i in range(1,steps))
                if steps==5:alpha.extend((0,255))
            elif first>last:alpha.extend(((7-i)*first+i*last+3)//7 for i in range(1,7))
            else:alpha.extend(((5-i)*first+i*last+2)//5 for i in range(1,5));alpha.extend((0,255))
            indices=int.from_bytes(data[offset+2:offset+8],'little')
            c0,c1,color_indices=struct.unpack_from('<HHI',data,offset+8)
            colors=[]
            for value in (c0,c1):
                r,g,b=value>>11,(value>>5)&63,value&31
                colors.append(((r<<3)|(r>>2),(g<<2)|(g>>4),(b<<3)|(b>>2)))
            a,b=colors
            colors.extend([tuple((171*a[n]+85*b[n])>>8 for n in range(3)),
                           tuple(a[n]+(((b[n]-a[n])*last_weight)>>8) for n in range(3))])
            for i in range(16):
                x,y=bx*4+i%4,by*4+i//4
                if x<width and y<height:
                    out=(y*width+x)*4
                    pixels[out:out+4]=bytes((*colors[(color_indices>>(2*i))&3],alpha[(indices>>(3*i))&7]))
    return Image.frombytes('RGBA',(width,height),bytes(pixels))


def nhtex_image(data):
    if len(data)<48 or struct.unpack_from("<4Q",data)!=(32,16,32,len(data)-48):
        raise ValueError("unsupported NHTEX envelope")
    if data[48:56]!=b"\x89PNG\r\n\x1a\n" and data[48:52]!=b"DDS ":
        raise ValueError("expected NHTEX embedded PNG or DDS")
    if data[48:52]==b'DDS ':return bc3_image(data[48:]) if data[132:136]==b'DXT5' else bc1_image(data[48:])
    image=Image.open(io.BytesIO(data[48:]))
    image.load()
    return image.convert("RGBA")


def describe(resources,path):
    result=parse(resources.read(path))
    result["resource"]=path
    textures=[]
    for name in result["textures"]:
        resource=str(PurePosixPath(path).parent/name)
        payload=resources.read(resource)
        image=nhtex_image(payload)
        textures.append({"resource":resource,"bytes":len(payload),
                         "sha256":hashlib.sha256(payload).hexdigest(),"image_size":list(image.size)})
    result["textures"]=textures
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("resource")
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    result=describe(GameResources(args.game),args.resource)
    with args.output.open("x",encoding="utf8") as out:
        out.write(json.dumps(result,indent=2)+"\n")
    print(f"{len(result['emitters'])} emitters, {len(result['textures'])} embedded-PNG textures")
