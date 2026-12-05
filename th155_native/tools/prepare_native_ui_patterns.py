"""Add original HUD PATs/compressed texture sources for runtime C++ loading."""
import argparse,hashlib,json,os,shutil,struct
from pathlib import Path,PurePosixPath
from actor_sprites import GameResources,texture_list
from pat_timing import Reader
from talk_resources import expression
ROOT=Path(__file__).resolve().parents[1]
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['game','base','output']:p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();version=json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files'];assert all(sha(a.game/n)==version[n]['sha256']for n in ['th155.exe','th155.pak','th155b.pak'])
 manifest=json.loads((a.base/'manifest.json').read_text('utf8'));assert all(sha(a.base/n)==h for n,h in manifest.items());resources=GameResources(a.game);files={};paths={};sources={};new_bytes=0
 for index,name in enumerate(['gauge','gauge_sp','combo']):
  path=f'data/actor/status/{name}.pat';raw=resources.read(path);pattern=f'native-ui-pattern-{index}.bin';files[pattern]=raw;paths[path]=pattern;sources[path]=dict(file=pattern,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
  textures=texture_list(Reader(raw));table=bytearray(b'TH155A01'+struct.pack('<II',1,len(textures)))
  for kind,filename,clip in textures:
   assert kind in [0,1,128];resource=filename if kind==128 else str(PurePosixPath(path).parent/filename);payload=resources.read(resource);digest=hashlib.sha256(payload).hexdigest();stored='actor-image-'+digest+'.bin'
   if stored not in manifest and stored not in files:files[stored]=payload;new_bytes+=len(payload)
   sources[resource]=dict(file=stored,bytes=len(payload),sha256=digest);encoded=stored.encode('ascii');table+=struct.pack('<I',len(encoded))+encoded
  files[pattern+'.textures']=bytes(table)
 files['native-ui-patterns.nut']=('return '+expression(paths)+';').encode('ascii')
 for name in ['select_host.nut','ui_render.nut']:files[name]=(ROOT/'src'/name).read_bytes()
 a.output.mkdir()
 for source in a.base.iterdir():
  if source.is_file()and source.name not in set(files)|{'manifest.json','system.dat','score.dat','config.ini'}:os.link(source,a.output/source.name)
 for n in ['system.dat','score.dat','config.ini']:
  if(a.base/n).exists():shutil.copyfile(a.base/n,a.output/n)
 for n,data in files.items():(a.output/n).write_bytes(data);manifest[n]=hashlib.sha256(data).hexdigest()
 (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf8');assert all(sha(a.output/n)==h for n,h in manifest.items())
 report=dict(passed=True,base=str(a.base),assets=str(a.output),base_manifest_sha256=sha(a.base/'manifest.json'),assets_manifest_sha256=sha(a.output/'manifest.json'),files_verified=len(manifest),sources=sources,new_compressed_texture_bytes=new_bytes,raw_PAT_bytes=sum(sources[p]['bytes']for p in paths),original_gpu_state_supplied=False,source_decoding_at_runtime=True)
 (a.output/'native-ui-pattern-sources.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps(report))
if __name__=='__main__':main()
