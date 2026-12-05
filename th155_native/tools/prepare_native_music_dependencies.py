"""Prepare every original BGM CSV dependency without changing menu scripts.

Reuse verified immutable PCM files before decoding missing tracks. Preserve
original SFPL loops;offline Vorbis decoding does not claim retail PCM equality.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
from actor_sprites import GameResources
from audio_resources import table
from bgm_resources import prepare,loop_region
from talk_resources import expression

ROOT=Path(__file__).resolve().parents[1]


def sha(path):
    with Path(path).open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['game','base','reuse','output']:parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();assert not args.output.exists()
    version=json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files']
    for name in ['th155.exe','th155.pak','th155b.pak']:assert sha(args.game/name)==version[name]['sha256']
    manifest=json.loads((args.base/'manifest.json').read_text('utf8'))
    def verify(row):
        name,pin=row;assert sha(args.base/name)==pin,'Base asset changed: '+name
    with ThreadPoolExecutor(max_workers=8)as pool:list(pool.map(verify,manifest.items()))
    reuse_manifest=json.loads((args.reuse/'manifest.json').read_text('utf8'))
    resources=GameResources(args.game);csv=resources.read('data/bgm/bgm.csv');rows=table(csv)
    args.output.mkdir();changed={'music-files.nut','manifest.json','music-dependencies.json'}
    for path in args.base.iterdir():
        if not path.is_file()or path.name in changed:continue
        if path.name in ['system.dat','score.dat','config.ini']:shutil.copyfile(path,args.output/path.name)
        else:os.link(path,args.output/path.name)
    mapping={};tracks=[];decoded=[];reused=[]
    for key,row in rows.items():
        path=row['path'];ogg=resources.read(path);assert ogg[:4]==b'OggS'
        try:sfl=resources.read(path[:-4]+'.sfl')
        except KeyError:sfl=None
        start,end=loop_region(sfl)if sfl is not None else(0,0)
        name=f'music-{key}.pcm';target=args.output/name
        if target.exists():source='base'
        elif name in reuse_manifest and(args.reuse/name).exists():
            assert sha(args.reuse/name)==reuse_manifest[name],'Reusable PCM changed: '+name
            os.link(args.reuse/name,target);source='reuse';reused.append(key)
        else:
            files,_=prepare(resources,ids=(key,));target.write_bytes(files['/'+name]);source='decode';decoded.append(key)
        with target.open('rb')as stream:header=stream.read(24)
        magic,rate,channels,frames,begin,finish=struct.unpack('<4s5I',header)
        assert magic==b'TMBG'and rate==44100 and channels==2 and frames>0
        assert target.stat().st_size==24+frames*4 and(begin,finish)==(start,end)
        manifest[name]=sha(target);mapping[path]='/'+name
        tracks.append(dict(id=key,path=path,file=name,source=source,frames=frames,loop_start=start,loop_end=end,ogg_sha256=hashlib.sha256(ogg).hexdigest(),sfl_sha256=hashlib.sha256(sfl).hexdigest()if sfl else None,sha256=manifest[name]))
        print(key,source,flush=True)
    raw=('return '+expression(mapping)+';\n').encode('ascii');(args.output/'music-files.nut').write_bytes(raw);manifest['music-files.nut']=hashlib.sha256(raw).hexdigest()
    (args.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf8')
    report=dict(scope=__doc__,tracks=tracks,total=len(rows),decoded=decoded,reused=reused,original_csv_sha256=hashlib.sha256(csv).hexdigest(),base_manifest_sha256=sha(args.base/'manifest.json'),manifest_sha256=sha(args.output/'manifest.json'),verifier_sha256=sha(Path(__file__)),menu_scripts_changed=False,original_game_changed=False,retail_decoder_pcm_compared=False)
    (args.output/'music-dependencies.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8')
    print(json.dumps(dict(total=len(rows),decoded=len(decoded),reused=len(reused))))


if __name__=='__main__':main()
