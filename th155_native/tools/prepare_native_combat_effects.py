"""Prepare independent direct-hit EFT world adapters without a substitute battle."""
import argparse,hashlib,json,os,shutil,struct
from pathlib import Path
from actor_sprites import GameResources
from talk_resources import ROOT
from eft_info import point_materials
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['game','base','output']:p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();pins=json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files'];assert all(sha(a.game/n)==pins[n]['sha256'] for n in ['th155.exe','th155.pak','th155b.pak'])
 manifest=json.loads((a.base/'manifest.json').read_text('utf8'));assert all(sha(a.base/n)==h for n,h in manifest.items())
 files={n:(ROOT/'src'/n).read_bytes() for n in ['boot_host.nut','menu_host.nut','ui_render.nut','effect_camera_host.nut','combat_effect_host.nut']}
 resources=GameResources(a.game)
 for suffix in ['low','mid','high','upper','front','under']:
  name='hit_spark_'+suffix+'.eft';files[name]=resources.read('data/effect/'+name)
 files['graze_petal.eft']=resources.read('data/effect/graze_petal.eft')
 materials,images=point_materials(resources,'data/effect/graze_petal.eft',(0,))
 assert len(images)==1 and set(materials)=={'0'}
 image=next(iter(images.values())).convert('RGBA');pixels=image.tobytes();material=materials['0']
 # Append a texture-only bank. Atlas18's existing sprite/image mappings stay
 # intact;its previously unused point-material namespace receives emitter0.
 files['combat-extra.bin']=b'TH155V02'+struct.pack('<5I',1,image.width,image.height,28,len(pixels))+pixels+struct.pack('<3I',0,0,0)
 files['combat-points.bin']=b'TH155P01'+struct.pack('<I7I4f',1,18,0,0,material['blend'],2,0,material['anchor'],*material['uv'])
 a.output.mkdir();added=0
 for q in a.base.iterdir():
  if q.is_file() and q.name not in set(files)|{'manifest.json','system.dat','score.dat','config.ini'}:os.link(q,a.output/q.name)
 for n in ['system.dat','score.dat','config.ini']:
  if(a.base/n).exists():shutil.copyfile(a.base/n,a.output/n)
 for n,data in files.items():
  digest=hashlib.sha256(data).hexdigest()
  if manifest.get(n)==digest:os.link(a.base/n,a.output/n)
  else:(a.output/n).write_bytes(data);added+=len(data)
  manifest[n]=digest
 (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf8');assert all(sha(a.output/n)==h for n,h in manifest.items())
 report=dict(passed=True,assets=str(a.output),assets_manifest_sha256=sha(a.output/'manifest.json'),base_manifest_sha256=sha(a.base/'manifest.json'),files_verified=len(manifest),changed_source_bytes=added,original_raw_EFT_files=7,graze_texture_resource=next(iter(images)),graze_texture_size=list(image.size),files={n:sha(a.output/n) for n in files},large_payload_shared=True,full_story_accepted=False)
 (a.output/'native-combat-effect-sources.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps(report))
if __name__=='__main__':main()
