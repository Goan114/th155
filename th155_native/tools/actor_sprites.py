"""Read the PAT's 2D sprite layers and only the local TFBM textures those keys use."""
import base64
import hashlib
import io
import struct
import zlib
from pathlib import PurePosixPath

from PIL import Image
from pak_index import decode, path_id, read_index
from pat_timing import Reader, PAT_SHA


class GameResources:
    def __init__(self, game):
        self.game = game
        self.files = {}
        for name in ("th155.pak", "th155b.pak"):
            path = game / name
            with path.open("rb") as f:
                start, entries, _ = read_index(f)
            for rid, (off, size, key) in entries.items():
                self.files[rid] = (path, start+off, size, key)

    def read(self, name):
        return self.read_id(path_id(name.encode("cp932")))

    def read_id(self, resource_id):
        path, off, size, key = self.files[resource_id]
        with path.open("rb") as f:
            f.seek(off)
            raw = f.read(size)
        if len(raw) != size:
            raise ValueError(f"short resource {resource_id:08x} in {path.name}")
        return decode(raw, key)


def rgba5551(pixels):
    return bytes(channel for (word,) in struct.iter_unpack("<H", pixels)
                 for channel in (((word >> 10 & 31) * 255 + 15) // 31,
                                 ((word >> 5 & 31) * 255 + 15) // 31,
                                 ((word & 31) * 255 + 15) // 31,
                                 255 if word & 0x8000 else 0))


def bitmap(payload, palette):
    if payload[:4] == b"DDS ":
        from eft_info import bc1_image
        return bc1_image(payload)
    if payload[:5] != b"TFBM\0":
        raise ValueError("expected TFBM v0")
    bpp, w, h, stride, size = struct.unpack_from("<B4I", payload, 5)
    if bpp not in (8,16,24,32) or not 0<w<=stride or h==0 or size != len(payload)-22:
        raise ValueError("unexpected TFBM geometry")
    pixels = zlib.decompress(payload[22:])
    row_bytes = stride * (4 if bpp >= 24 else bpp // 8)
    if len(pixels) != row_bytes * h:
        raise ValueError("unexpected TFBM payload length")
    if bpp==8:
        img = Image.frombytes("P",(w,h),pixels,"raw","P",stride)
        img.putpalette(palette,"BGRA")
        return img.convert("RGBA")
    if bpp==16:
        return Image.frombytes("RGBA",(w,h),rgba5551(pixels),"raw","RGBA",stride*4)
    return Image.frombytes("RGBA",(w,h),pixels,"raw","BGRA",row_bytes)


def image_url(img):
    stream=io.BytesIO()
    img.save(stream,format="PNG")
    return "data:image/png;base64,"+base64.b64encode(stream.getvalue()).decode()


def texture_list(reader):
    if reader.number(1)!=17:
        raise ValueError("expected PAT v17")
    reader.read(5*reader.number(1))
    if reader.number(1)!=1:
        raise ValueError("expected one character texture bank")
    reader.read(1)
    textures=[]
    for _ in range(reader.number(2)):
        kind=reader.number(1)
        if kind in (0,1,4,128):
            name=bytes(reader.read(reader.number(4))).decode("cp932")
            clip=struct.unpack("<4H",reader.read(8)) if kind==1 else None
            if kind==4: reader.read(16)
            textures.append((kind,name,clip))
        elif kind==2:
            reader.read(18)
            reader.read(reader.number(4))
            textures.append(None)
        elif kind==7:
            reader.read(1)
            textures.append(None)
        else:
            raise ValueError(f"unexpected texture kind {kind}")
    return textures


def sprites(resources, character, requested, palette_ids, *, take_limits=None, native=False):
    directory = PurePosixPath("data/actor") / character
    data = resources.read(str(directory/(character+".pat")))
    if hashlib.sha256(data).hexdigest()!=PAT_SHA[character]:
        raise ValueError(f"unexpected {character} PAT")
    palettes=[]
    for number in palette_ids:
        palette=resources.read(str(directory/f"palette{number:03d}.bmp"))
        if palette[:5]!=b"TFPA\0" or struct.unpack_from("<I",palette,5)[0]!=len(palette)-9:
            raise ValueError("unexpected character palette")
        colors=zlib.decompress(palette[9:])
        if len(colors)!=1536:
            raise ValueError("unexpected palette length")
        # Stock actor colors follow the first 256 A1R5G5B5 entries in TFPA v0.
        bgra=bytearray()
        for (pixel,) in struct.iter_unpack("<H",colors[:512]):
            for shift in (0,5,10):
                component=(pixel>>shift)&31
                bgra.append((component<<3)|(component>>2))
            bgra.append(255 if pixel&0x8000 else 0)
        palettes.append(bytes(bgra))
    return sprite_layers(resources, directory, data, requested, palettes, take_limits=take_limits, native=native)


def sprite_layers(resources, directory, data, requested, palettes, *, take_limit=None, take_limits=None, native=False):
    banks=[[] for _ in palettes]
    r=Reader(data)
    textures=texture_list(r)
    motions=Reader(data).parse()
    images, image_ids, frames, trails, effects, dynamic=[],{},{},{},{},{}

    def texture(idx,x,y):
        kind,name,clip=textures[idx]
        if kind not in (0,1,128):
            raise ValueError(f"unsupported texture {name}")
        identity=(name,clip) if native else name
        if identity not in image_ids:
            image_ids[identity]=len(image_ids)
            payload=resources.read(name if kind==128 else str(directory/name))
            for side,colors in enumerate(palettes):
                if side and payload[5]!=8:
                    banks[side].append(banks[0][-1])
                    continue
                banks[side].append(len(images))
                if native and payload[:5]==b'TFBM\0' and payload[5] in (8,16):
                    bpp,w,h,stride,_=struct.unpack_from('<B4I',payload,5)
                    pixels=zlib.decompress(payload[22:])
                    if bpp==8:
                        palette=[((colors[i+2]>>3)<<10)|((colors[i+1]>>3)<<5)|(colors[i]>>3)|
                                 (0x8000 if colors[i+3] else 0) for i in range(0,1024,4)]
                        words=[palette[pixels[y*stride+x]] for y in range(h) for x in range(w)]
                    else:words=[struct.unpack_from('<H',pixels,(y*stride+x)*2)[0] for y in range(h) for x in range(w)]
                    if clip:
                        left,top,width,height=clip
                        # Retail kind-1 textures include the end texel of the
                        # PAT clip, and submit UVs relative to this small image.
                        words=[words[y*w+x] if 0<=x<w and 0<=y<h else 0
                               for y in range(top,top+height+1) for x in range(left,left+width+1)]
                        w,h=width+1,height+1
                    pixels=struct.pack('<'+'H'*len(words),*words)
                    images.append(dict(width=w,height=h,format=86,pixels=base64.b64encode(pixels).decode('ascii')))
                else:
                    img=bitmap(payload,colors)
                    if native and clip:img=img.crop((clip[0],clip[1],clip[0]+clip[2]+1,clip[1]+clip[3]+1))
                    images.append(image_url(img))
        if clip and not native: x+=clip[0]; y+=clip[1]
        return image_ids[identity],x,y
    for motion in requested:
        frames[motion]=[]
        limit=(take_limits or {}).get(motion,take_limit)
        for take_index,take in enumerate(motions[motion][:limit]):
            r.pos=take.offset+9
            keys=r.keys()
            layers=[[] for _ in keys]
            for _ in range(r.number(1)):
                kind=r.number(1)
                header=r.read(8)
                blend=header[4]
                if kind==6:
                    matrix=list(struct.unpack('<16f',r.read(64)))
                    reference=bytes(r.read(r.number(4))).decode('cp932').rstrip('\0')
                    parameters=r.number(4)
                    effects.setdefault(f'{motion}/{take_index}',[]).append(
                        {'matrix':matrix,'resource':reference,'parameters':parameters,'blend':blend})
                    continue
                if kind==7:
                    radius,length=r.number(2),r.number(2)
                    records=[]
                    count=r.number(2)
                    if count!=len(keys):
                        raise ValueError("trail key count differs")
                    for _ in range(count):
                        argb,idx,x,y,w,h=struct.unpack("<I5h",r.read(14))
                        records.append([*texture(idx,x,y),w,h,argb])
                    layer={"radius":radius,"length":length,"keys":records}
                    trail=trails.setdefault(f"{motion}/{take_index}",{**layer,"layers":[]})
                    trail["layers"].append(layer)
                    continue
                count=r.number(2)
                if kind==1:
                    records=[]
                    if count!=len(keys):raise ValueError('dynamic layer key count differs')
                    for _ in range(count):
                        *matrix,argb,idx,x,y,w,h=struct.unpack('<16fI5h',r.read(78))
                        parameters=list(struct.unpack('<3h',r.read(6)))
                        records.append({'texture':[*texture(idx,x,y),w,h],'matrix':matrix,
                                        'argb':argb,'parameters':parameters})
                    dynamic.setdefault(f'{motion}/{take_index}',[]).append({'blend':blend,'keys':records})
                    continue
                if kind not in (0,3) or count!=len(keys):
                    raise ValueError(f"unsupported sprite layer {directory}/{motion}: {kind}, {count}")
                for layer in layers:
                    *matrix,argb,idx,x,y,w,h=struct.unpack("<16fI5h",r.read(78))
                    skew=struct.unpack('<2h',r.read(4)) if kind==3 else ()
                    if idx<0 or w==0 or h==0: continue
                    layer.append([*texture(idx,x,y),w,h,*(matrix[i] for i in (0,1,4,5,12,13)),argb,blend,*skew])
            frames[motion].append(layers)
    result={"images":images,"banks":banks,"frames":frames,"trails":trails,"effects":effects}
    if dynamic:result['dynamic']=dynamic
    return result
