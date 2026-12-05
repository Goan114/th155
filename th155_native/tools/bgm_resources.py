"""Prepare selected retail Ogg tracks and their RIFF SFPL loop regions.

Decoding is an offline build step. The native executable needs no codec or
FFmpeg installation. This does not establish bit equality with retail Vorbis.
"""
import hashlib
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

from audio_resources import table
from talk_resources import expression


def loop_region(raw):
    if raw[:4]!=b'RIFF' or raw[8:12]!=b'SFPL' or struct.unpack_from('<I',raw,4)[0]+8!=len(raw):
        raise ValueError('invalid SFPL file')
    def chunks(begin,end):
        while begin<end:
            name,size=struct.unpack_from('<4sI',raw,begin);start=begin+8;finish=start+size
            if finish>end:raise ValueError('truncated SFPL chunk')
            yield name,start,finish
            begin=finish+(size&1)
        if begin!=end:raise ValueError('invalid SFPL padding')
    cues={};lengths={}
    for name,start,end in chunks(12,len(raw)):
        if name==b'cue ':
            count,=struct.unpack_from('<I',raw,start)
            if end-start!=4+count*24:raise ValueError('invalid SFPL cues')
            for offset in range(start+4,end,24):
                key,position,kind,chunk,block,sample=struct.unpack_from('<II4sIII',raw,offset)
                if kind!=b'data' or chunk or block or position!=sample:raise ValueError('unsupported SFPL cue')
                cues[key]=sample
        elif name==b'LIST' and raw[start:start+4]==b'adtl':
            for kind,a,b in chunks(start+4,end):
                if kind==b'ltxt':
                    key,length,purpose=struct.unpack_from('<II4s',raw,a)
                    if purpose==b'rgn ':lengths[key]=length
    regions=[(cues[key],cues[key]+length)for key,length in lengths.items()if key in cues]
    if len(regions)!=1 or regions[0][0]>=regions[0][1]:raise ValueError('expected one nonempty SFPL loop region')
    return regions[0]


def prepare(resources,ids=(101,501,502,503,504,601),ffmpeg=None):
    executable=Path(ffmpeg or shutil.which('ffmpeg') or '')
    if not executable.is_file():raise ValueError('FFmpeg is required only to prepare BGM assets')
    version=subprocess.run([str(executable),'-version'],capture_output=True,check=True).stdout.splitlines()[0].decode('utf8')
    rows=table(resources.read('data/bgm/bgm.csv'));files={};mapping={};tracks={}
    with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]/'artifacts')as directory:
        folder=Path(directory)
        for key in ids:
            path=rows[key]['path'];ogg=resources.read(path)
            try:sfl=resources.read(path[:-4]+'.sfl')
            except KeyError:sfl=None
            start,end=loop_region(sfl)if sfl is not None else (0,None)
            if ogg[:4]!=b'OggS':raise ValueError('expected retail Ogg stream')
            identification=ogg.index(b'\x01vorbis')+7
            if struct.unpack_from('<IBI',ogg,identification)!=(0,2,44100):raise ValueError('expected retail stereo 44100Hz Vorbis')
            source=folder/'input.ogg';output=folder/'output.pcm';source.write_bytes(ogg)
            subprocess.run([str(executable),'-v','error','-y','-i',str(source),'-map','0:a:0','-ac','2','-ar','44100',
                            '-c:a','pcm_s16le','-f','s16le',str(output)],check=True)
            pcm=output.read_bytes()
            # No SFPL:retail's decoder reaches EOF and pads the streaming ring
            # with silence. A preview is not a whole-file loop.
            if end is None:end=0
            if len(pcm)%4 or end>len(pcm)//4:raise ValueError('loop extends beyond decoded stereo PCM')
            virtual=f'/music-{key}.pcm';files[virtual]=b'TMBG'+struct.pack('<5I',44100,2,len(pcm)//4,start,end)+pcm
            mapping[path]=virtual
            tracks[key]=dict(path=path,ogg_bytes=len(ogg),ogg_sha256=hashlib.sha256(ogg).hexdigest(),
                sfl_sha256=hashlib.sha256(sfl).hexdigest()if sfl is not None else None,loop_kind='sfpl'if sfl is not None else 'one_shot_eof',loop_start_sample=start,loop_end_sample=end,
                rate=44100,channels=2,frames=len(pcm)//4,pcm_sha256=hashlib.sha256(pcm).hexdigest())
    files['/music-files.nut']=('return '+expression(mapping)+';').encode('ascii')
    return files,dict(tracks=tracks,decoder=dict(version=version,executable_sha256=hashlib.sha256(executable.read_bytes()).hexdigest()),
        scope='selected tracks;offline FFmpeg decode;retail SFPL loop positions;retail decoder PCM equality unverified')
