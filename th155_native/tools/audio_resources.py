"""Prepare byte-preserved retail SE PCM and typed sound/BGM table metadata."""
import hashlib
import io
import struct
import zlib

from talk_resources import expression,ROOT


def table(payload):
    packed,size=struct.unpack_from('<II',payload,5);raw=zlib.decompress(payload[13:])
    if payload[:5]!=b'TFCS\0'or len(payload)!=13+packed or len(raw)!=size:raise ValueError('unexpected audio CSV')
    stream=io.BytesIO(raw)
    def word():return struct.unpack('<I',stream.read(4))[0]
    rows=[[stream.read(word()).decode('cp932')for _ in range(word())]for _ in range(word())]
    if stream.read():raise ValueError('trailing audio CSV bytes')
    result={}
    for row in rows[2:]:
        if not row[0]:continue
        entry={}
        for name,kind,cell in zip(rows[0][1:],rows[1][1:],row[1:],strict=True):
            entry[name]=float(cell or 0)if kind=='float'else int(cell or 0)if kind=='integer'else cell=='true'if kind=='bool'else cell
        result[int(row[0])]=entry
    return result


def prepare(resources,characters=('reimu','marisa')):
    paths=['data/se/se.csv']+['data/se/'+name+'.csv' for name in characters]+['data/bgm/bgm.csv']
    tables={};sources={};files={};sounds={};missing=[]
    for path in paths:
        raw=resources.read(path);sources[path]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest());tables[path]=table(raw)
    for path in paths[:-1]:
        for entry in tables[path].values():
            name=entry['path']
            if not name or name in sounds or name in missing:continue
            try:raw=resources.read(name)
            except KeyError:missing.append(name);continue
            if raw[:5]!=b'TFWA\0':raise ValueError('unsupported SE audio encoding:'+name)
            fmt=struct.unpack_from('<HHIIHHHI',raw,5)
            tag,channels,rate,average,alignment,bits,extra,length=fmt
            if tag!=1 or channels not in [1,2]or rate==0 or bits not in [8,16,24,32]or extra!=0 or alignment!=channels*bits//8 or average!=rate*alignment or length!=len(raw)-27 or length%alignment:raise ValueError('unexpected SE PCM layout:'+name)
            file=f'/audio-se-{len(sounds)}.tfwa';files[file]=raw;sounds[name]=file
            sources[name]=dict(bytes=len(raw),pcm_bytes=length,rate=rate,channels=channels,bits=bits,sha256=hashlib.sha256(raw).hexdigest(),pcm_sha256=hashlib.sha256(raw[27:]).hexdigest())
    sound=resources.read('data/script/sound.nut');files['/audio-sound.bin']=sound
    sources['data/script/sound.nut']=dict(bytes=len(sound),sha256=hashlib.sha256(sound).hexdigest())
    files['/audio-files.nut']=('return '+expression(dict(tables=tables,files=sounds,missing=missing))+';').encode('ascii')
    files['/audio_host.nut']=(ROOT/'src/audio_host.nut').read_bytes()
    return files,dict(sources=sources,missing=missing,unique_sound_files=len(sounds),scope='SE PCM and original sound-script/table resources;BGM metadata only,no Ogg playback')
