"""Prepare raw numeric STORY PATs,compressed images and original actor APIs."""
import argparse,hashlib,json,os,shutil,struct
from pathlib import Path,PurePosixPath
from actor_sprites import GameResources,texture_list
from extract_closure import extract
from pat_timing import Reader
from talk_resources import ROOT,expression
FIRST=('data/actor/story_title/reimu/title.pat','data/actor/story_name/marisa/name.pat','data/actor/story_name/koishi/name2.pat')
def sha(p):
 with p.open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def prepare(resources,paths=FIRST,absent_patterns=()):
 files={};patterns={};sources={};methods={}
 actor=resources.read('data/script/actor.nut')
 for name in ['AddStoryEffect','SetStoryEffect','SetEffectLight','SetEffect']:
  stored='story-effect-api-'+name+'.bin';files[stored]=extract(actor,name,explicit_arguments=True);methods[name]='/'+stored
 for index,path in enumerate(paths):
  raw=resources.read(path);name=f'story-effect-pattern-{index}.bin';files[name]=raw;patterns[path]=name;sources[path]=dict(file=name,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
  textures=texture_list(Reader(raw));table=bytearray(b'TH155A01'+struct.pack('<II',1,len(textures)))
  for kind,texture,clip in textures:
   assert kind in [0,1,128];resource=texture if kind==128 else str(PurePosixPath(path).parent/texture);payload=resources.read(resource);digest=hashlib.sha256(payload).hexdigest();stored='actor-image-'+digest+'.bin';files[stored]=payload;sources[resource]=dict(file=stored,bytes=len(payload),sha256=digest)
   encoded=stored.encode('ascii');table+=struct.pack('<I',len(encoded))+encoded
  files[name+'.textures']=bytes(table)
 files['native-story-effects.nut']=('return '+expression(dict(patterns=patterns,methods=methods,absent_patterns=sorted(set(absent_patterns))))+';').encode('ascii')
 files['actor_definition_host.nut']=(ROOT/'src/actor_definition_host.nut').read_bytes()
 return files,sources
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['game','base','output']:p.add_argument('--'+n,type=Path,required=True)
 p.add_argument('--pattern',action='append');a=p.parse_args();version=json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files'];assert all(sha(a.game/n)==version[n]['sha256']for n in ['th155.exe','th155.pak','th155b.pak'])
 manifest=json.loads((a.base/'manifest.json').read_text('utf8'));assert all(sha(a.base/n)==h for n,h in manifest.items())
 files,sources=prepare(GameResources(a.game),a.pattern or FIRST);a.output.mkdir();added_bytes=0
 for path in a.base.iterdir():
  if path.is_file()and path.name not in set(files)|{'manifest.json','system.dat','score.dat','config.ini'}:os.link(path,a.output/path.name)
 for name in ['system.dat','score.dat','config.ini']:
  if(a.base/name).exists():shutil.copyfile(a.base/name,a.output/name)
 for name,data in files.items():
  digest=hashlib.sha256(data).hexdigest()
  if manifest.get(name)==digest:os.link(a.base/name,a.output/name)
  else:(a.output/name).write_bytes(data);added_bytes+=len(data)
  manifest[name]=digest
 (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf8');assert all(sha(a.output/n)==h for n,h in manifest.items())
 report=dict(passed=True,base=str(a.base),assets=str(a.output),base_manifest_sha256=sha(a.base/'manifest.json'),assets_manifest_sha256=sha(a.output/'manifest.json'),files_verified=len(manifest),sources=sources,pattern_files=len(a.pattern or FIRST),added_source_bytes=added_bytes,raw_runtime_PAT_loading=True,captured_animation_state_supplied=False,full_story_accepted=False)
 (a.output/'native-story-effect-sources.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps(report))
if __name__=='__main__':main()
