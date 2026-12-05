"""Add original dialogue portrait definitions and their available image files."""
import argparse,hashlib,json,os,shutil
from pathlib import Path,PurePosixPath
from actor_sprites import GameResources,bitmap,image_url
from native_visuals import maximum_atlas,write_visuals
from talk_resources import ROOT,expression,MISSING_TALK_IMAGES

def sha(p):
 with p.open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def extend(original,statements):return b'local data=(function(){'+original+b'})();\n'+statements+b'\nreturn data;\n'
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['game','base','output']:p.add_argument('--'+n,type=Path,required=True)
 p.add_argument('--character',action='append');a=p.parse_args();characters=a.character or ['kasen','koishi'];version=json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files'];assert all(sha(a.game/n)==version[n]['sha256']for n in ['th155.exe','th155.pak','th155b.pak'])
 manifest=json.loads((a.base/'manifest.json').read_text('utf8'));assert all(sha(a.base/n)==h for n,h in manifest.items());atlases=[]
 for path in a.base.glob('*.bin'):
  with path.open('rb')as stream:magic=stream.read(8)
  if magic==b'TH155V02':atlases.append(maximum_atlas(path))
 atlas=1+max(atlases);resources=GameResources(a.game);files={};sources={};definitions={};textures={};images=[];missing=[]
 def read(path):
  raw=resources.read(path);sources[path]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest());return raw
 for name in characters:
  path=f'data/event/pic/{name}/face.pat';raw=read(path);data=json.loads(raw.decode('cp932'));stored=f'story-portrait-{name}.nut';files[stored]=('return '+expression(data)+';').encode('ascii');definitions[path]='/'+stored
  for take in data['take']:
   if take['is_child']or not take['layer']:continue
   for layer in take['layer']:
    for element in layer['element']:
     texture=str(PurePosixPath(path).parent/element['name'])
     if texture in textures or texture in missing:continue
     try:payload=read(texture)
     except KeyError:
      if texture not in MISSING_TALK_IMAGES:raise
      missing.append(texture);continue
     image=bitmap(payload,None);textures[texture]=[atlas,len(images),*image.size];images.append(image_url(image))
 files['talk-animation-files.nut']=extend((a.base/'talk-animation-files.nut').read_bytes(),''.join('data['+expression(k)+'] <- '+expression(v)+';\n'for k,v in definitions.items()).encode('ascii'))
 files['talk-textures.nut']=extend((a.base/'talk-textures.nut').read_bytes(),''.join('data['+expression(k)+'] <- '+expression(v)+';\n'for k,v in textures.items()).encode('ascii'))
 a.output.mkdir();replaced=set(files)|{'manifest.json','visuals.json','story-portraits.bin','system.dat','score.dat','config.ini'}
 for path in a.base.iterdir():
  if path.is_file()and path.name not in replaced:os.link(path,a.output/path.name)
 for name in ['system.dat','score.dat','config.ini']:
  if(a.base/name).exists():shutil.copyfile(a.base/name,a.output/name)
 for name,data in files.items():(a.output/name).write_bytes(data);manifest[name]=hashlib.sha256(data).hexdigest()
 visual=write_visuals([dict(images=images)],dict(textures=[],meshes=[]),a.output/'story-portraits.bin',supplemental=True,first_atlas=atlas);manifest['story-portraits.bin']=sha(a.output/'story-portraits.bin')
 graphics=json.loads((a.base/'visuals.json').read_text('utf8'));graphics['story_portraits']=visual;(a.output/'visuals.json').write_text(json.dumps(graphics,indent=2)+'\n','utf8')
 if 'visuals.json'in manifest:manifest['visuals.json']=sha(a.output/'visuals.json')
 (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf8');assert all(sha(a.output/n)==h for n,h in manifest.items())
 report=dict(passed=True,base=str(a.base),assets=str(a.output),base_manifest_sha256=sha(a.base/'manifest.json'),assets_manifest_sha256=sha(a.output/'manifest.json'),files_verified=len(manifest),sources=sources,definitions=definitions,textures=textures,missing_original_images=missing,missing_texture_failure_contract_accepted=False,visuals=visual,original_GPU_state_supplied=False,full_story_accepted=False)
 (a.output/'story-portrait-sources.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps({k:report[k]for k in ['passed','assets_manifest_sha256','files_verified','missing_original_images','visuals']}))
if __name__=='__main__':main()
