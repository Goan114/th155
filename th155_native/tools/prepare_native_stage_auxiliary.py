"""Prepare every original stage's direct PAT/TAK and PAT texture dependencies.

PATs use the existing native pattern registry. TAK bytes and a path registry
are prepared for subsequent animation integration;this does not implement TAK.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path,PurePosixPath
import shutil
import struct
from actor_sprites import GameResources,texture_list
from closure import Closure
from pak_index import path_id
from pat_timing import Reader
from talk_resources import expression

ROOT=Path(__file__).resolve().parents[1]


def sha(path):
    with Path(path).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['game','base','output']:parser.add_argument('--'+name,type=Path,required=True)
    a=parser.parse_args();assert not a.output.exists()
    version=json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files']
    for name in ['th155.exe','th155.pak','th155b.pak']:assert sha(a.game/name)==version[name]['sha256']
    manifest=json.loads((a.base/'manifest.json').read_text('utf8'))
    def verify(row):
        name,pin=row;assert sha(a.base/name)==pin,'Base changed: '+name
    with ThreadPoolExecutor(max_workers=8)as pool:list(pool.map(verify,manifest.items()))
    resources=GameResources(a.game);patterns=set();takes=set();sources={};files={};patmap={};takmap={};stages={}
    for stage in range(100):
        path=f'data/script/background/bg{stage:02d}.nut'
        if path_id(path.encode('ascii'))not in resources.files:continue
        raw=resources.read(path);strings={v.decode('cp932')for _,literals,_ in Closure(raw).functions for v in literals if isinstance(v,bytes)}
        pats=sorted(p for p in strings if p.endswith('.pat'));taks=sorted(p for p in strings if p.endswith('.tak'));patterns.update(pats);takes.update(taks);stages[stage]=dict(patterns=pats,takes=taks)
    def read(path,name):
        raw=resources.read(path);files[name]=raw;sources[path]=dict(file=name,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest());return raw
    for index,path in enumerate(sorted(patterns)):
        name=f'native-stage-pattern-{index}.bin';raw=read(path,name);textures=texture_list(Reader(raw));table=bytearray(b'TH155A01'+struct.pack('<II',1,len(textures)))
        for kind,filename,clip in textures:
            if kind not in [0,1,128]:raise ValueError('Unsupported stage PAT texture kind: '+str(kind))
            source=filename if kind==128 else str(PurePosixPath(path).parent/filename);payload=resources.read(source);digest=hashlib.sha256(payload).hexdigest();stored='actor-image-'+digest+'.bin'
            if stored not in manifest:files[stored]=payload
            sources[source]=dict(file=stored,bytes=len(payload),sha256=digest);encoded=stored.encode('ascii');table+=struct.pack('<I',len(encoded))+encoded
        files[name+'.textures']=bytes(table);patmap[path]=name
    for index,path in enumerate(sorted(takes)):
        name=f'native-stage-take-{index}.bin';read(path,name);takmap[path]=name
    prior=(a.base/'native-ui-patterns.nut').read_bytes().rstrip();assert prior.startswith(b'return {')and prior.endswith(b'};')
    extra=expression(patmap).encode('ascii')[1:-1]
    files['native-ui-patterns.nut']=prior[:-2]+(b','if extra and prior[len(b'return {'):-2]else b'')+extra+b'};\n'
    files['native-stage-takes.nut']=('return '+expression(takmap)+';\n').encode('ascii')
    a.output.mkdir();changed=set(files)|{'manifest.json','stage-auxiliary-sources.json'}
    for p in a.base.iterdir():
        if not p.is_file()or p.name in changed:continue
        if p.name in ['system.dat','score.dat','config.ini']:shutil.copyfile(p,a.output/p.name)
        else:os.link(p,a.output/p.name)
    for name,raw in files.items():(a.output/name).write_bytes(raw);manifest[name]=hashlib.sha256(raw).hexdigest()
    (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf8')
    report=dict(scope=__doc__,stages=stages,pattern_registry=patmap,take_registry=takmap,sources=sources,base_manifest_sha256=sha(a.base/'manifest.json'),manifest_sha256=sha(a.output/'manifest.json'),verifier_sha256=sha(Path(__file__)),patterns=len(patterns),takes=len(takes),tak_runtime_implemented=False,original_state_or_pixels_compared=False)
    (a.output/'stage-auxiliary-sources.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8');print(json.dumps(dict(patterns=len(patterns),takes=len(takes),sources=len(sources))))


if __name__=='__main__':main()
