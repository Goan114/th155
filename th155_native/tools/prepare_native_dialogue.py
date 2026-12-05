"""Add raw STORY command text; runtime C++ parses it without exported rows."""
import argparse,hashlib,json,os,shutil,struct,zlib
from pathlib import Path
from actor_sprites import GameResources
from closure import Closure
from talk_resources import ROOT,expression

def sha(path):
 with path.open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def stage_rows(raw):
 assert raw[:5]==b'TFCS\0'
 packed,size=struct.unpack_from('<II',raw,5);data=zlib.decompress(raw[13:]);assert len(raw)==13+packed and len(data)==size
 at=0
 def word():
  nonlocal at
  n,=struct.unpack_from('<I',data,at);at+=4;return n
 rows=[]
 for _ in range(word()):
  row=[]
  for _ in range(word()):
   length=word();row.append(data[at:at+length]);at+=length
  rows.append(row)
 assert at==len(data)
 return rows

def dialogue_sources(resources):
 literals=Closure(resources.read('data/system/select/script/story_select_action.nut')).functions[0][1]
 names=literals[literals.index(b'story_list_base')+1:literals.index(b'slave_list')]
 paths={}
 for name in names:
  name=name.decode('ascii');rows=stage_rows(resources.read(f'data/story/stage_list/{name}.csv'))
  # scene/story.CreateStage usesstory.stage+1,not the selector's repeated
  # presentation stage number. Reimu's fourth row still needsstage4.pl.
  for ordinal,row in enumerate((r for r in rows[2:]if r[0]),1):
   path=f'data/event/script/{name}/stage{ordinal}.pl'
   paths[path]=resources.read(path)
 return paths

def prepare(resources):
 sources=dialogue_sources(resources);files={};mapping={};pins={}
 for index,(path,raw)in enumerate(sources.items()):
  name=f'native-dialogue-{index}.pl';files[name]=raw;mapping[path]='/'+name;pins[path]=dict(file=name,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
 files['native-dialogue-files.nut']=('return '+expression(mapping)+';').encode('ascii')
 files['story_scene_host.nut']=(ROOT/'src/story_scene_host.nut').read_bytes()
 return files,pins

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['game','base','output']:p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();version=json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files']
 assert all(sha(a.game/n)==version[n]['sha256']for n in ['th155.exe','th155.pak','th155b.pak'])
 manifest=json.loads((a.base/'manifest.json').read_text('utf8'));assert all(sha(a.base/n)==h for n,h in manifest.items())
 files,pins=prepare(GameResources(a.game))
 a.output.mkdir()
 for source in a.base.iterdir():
  if source.is_file()and source.name not in set(files)|{'manifest.json','system.dat','score.dat','config.ini'}:os.link(source,a.output/source.name)
 for name in ['system.dat','score.dat','config.ini']:
  if(a.base/name).exists():shutil.copyfile(a.base/name,a.output/name)
 for name,data in files.items():(a.output/name).write_bytes(data);manifest[name]=hashlib.sha256(data).hexdigest()
 (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf8');assert all(sha(a.output/n)==h for n,h in manifest.items())
 report=dict(passed=True,base=str(a.base),assets=str(a.output),base_manifest_sha256=sha(a.base/'manifest.json'),assets_manifest_sha256=sha(a.output/'manifest.json'),files_verified=len(manifest),sources=pins,raw_dialogue_files=len(pins),raw_dialogue_bytes=sum(v['bytes']for v in pins.values()),runtime_text_parsing=True,original_resource_language_routing_accepted=False)
 (a.output/'native-dialogue-sources.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps(report))
if __name__=='__main__':main()
