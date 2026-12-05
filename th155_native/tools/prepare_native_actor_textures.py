"""Share existing runtime assets and add original compressed actor image files.

Only source indexing happens here. Runtime C++ decodes palettes,bitmaps and
clips;no generated sprite frames or captured GPU state are supplied.
"""
import argparse,hashlib,json,os,struct,shutil
from pathlib import Path,PurePosixPath
from actor_sprites import GameResources,texture_list
from pat_timing import Reader
from closure import Closure
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--game',type=Path,required=True);p.add_argument('--base',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    version=json.loads((ROOT/'evidence/version.json').read_text())['files']
    for name in ['th155.exe','th155.pak','th155b.pak']:
        with (a.game/name).open('rb')as f:assert hashlib.file_digest(f,'sha256').hexdigest()==version[name]['sha256']
    manifest=json.loads((a.base/'manifest.json').read_text());assert all(sha(a.base/n)==h for n,h in manifest.items())
    resources=GameResources(a.game);sources={};added={};tables={};total=0
    literals=Closure(resources.read('data/script/name.nut')).functions[0][1]
    names=[name.decode('ascii')for name in literals[1:literals.index(b'character_name_b')]]+['common','effect']
    for name in names:
        path=f'data/actor/{name}/{name}.pat';raw=resources.read(path);digest=hashlib.sha256(raw).hexdigest();pattern=next(n for n,h in manifest.items()if h==digest);assert (a.base/pattern).read_bytes()==raw
        textures=texture_list(Reader(raw));table=bytearray(b'TH155A01'+struct.pack('<II',1,len(textures)))
        for kind,filename,clip in textures:
            assert kind in (0,1,128)
            resource=filename if kind==128 else str(PurePosixPath(path).parent/filename)
            if resource not in sources:
                payload=resources.read(resource);h=hashlib.sha256(payload).hexdigest();stored='actor-image-'+h+'.bin'
                if stored not in added:added[stored]=payload;total+=len(payload)
                sources[resource]=dict(sha256=h,bytes=len(payload),file=stored,header=payload[:5].hex())
            stored=sources[resource]['file']
            encoded=stored.encode('ascii');table.extend(struct.pack('<I',len(encoded)));table.extend(encoded)
        tables[pattern+'.textures']=bytes(table)
    added.update(tables);a.output.mkdir()
    replaced=set(added)|{'manifest.json','system.dat','score.dat','config.ini','actor-image-sources.json'}
    for source in a.base.iterdir():
        if source.is_file()and source.name not in replaced:os.link(source,a.output/source.name)
    for name,data in added.items():
        digest=hashlib.sha256(data).hexdigest()
        if manifest.get(name)==digest:os.link(a.base/name,a.output/name)
        else:(a.output/name).write_bytes(data)
        manifest[name]=digest
    for name in ['system.dat','score.dat','config.ini']:
        if(a.base/name).exists():shutil.copyfile(a.base/name,a.output/name)
    (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf8')
    report=dict(scope=__doc__,base_manifest_sha256=sha(a.base/'manifest.json'),manifest_sha256=sha(a.output/'manifest.json'),source_resources=len(sources),unique_source_files=len(added)-len(tables),new_original_image_bytes=total,pattern_tables={n:hashlib.sha256(b).hexdigest()for n,b in tables.items()},sources=sources,original_gpu_state_supplied=False,source_decoding_at_runtime=True)
    (a.output/'actor-image-sources.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8')
    assert all(sha(a.output/n)==h for n,h in manifest.items());print(json.dumps({k:report[k]for k in ['source_resources','unique_source_files','new_original_image_bytes']}))
if __name__=='__main__':main()
