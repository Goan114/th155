"""Append original Yukari/type1 staffroll resources without duplicating existing ending banks."""
import argparse,hashlib,io,json,os,re,shutil,struct,sys,zlib
from pathlib import Path,PurePosixPath
from PIL import Image
from actor_sprites import GameResources,bitmap,image_url
from eft_info import parse,texture_key,nhtex_image
from native_visuals import write_visuals,maximum_atlas
from talk_resources import ROOT,expression
from audio_resources import table
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['game','base','output']:p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();assert not a.output.exists();assert a.output.resolve().is_relative_to(ROOT.resolve())
 pins=json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files'];assert all(sha(a.game/n)==pins[n]['sha256']for n in ['th155.exe','th155.pak','th155b.pak'])
 manifest=json.loads((a.base/'manifest.json').read_text('utf8'));assert all(sha(a.base/n)==h for n,h in manifest.items())
 original=GameResources(a.game);sources={}
 def read(path):
  raw=original.read(path);sources[path]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest());return raw
 for name in ['ed','staffroll']:assert read('data/system/ed/'+name+'.nut')==(a.base/('ending-'+name+'.bin')).read_bytes()
 previous=json.loads((a.base/'ending-ui.json').read_text('utf8'));assert sha(a.base/'ending-ui.bin')==previous['visuals']['sha256']
 files={};event_path='data/event/script/yukari/ed.pl';event=read(event_path);files['ending-type1-yukari.pl']=event
 images=set()
 for line in event.decode('cp932').splitlines():
  if line.lstrip().startswith('#'):continue
  for path in re.findall(r'data/[^"\r\n,]+\.png',line):
   images.add(path)
   if ',ImageFileLocal,'in line:images.add(path[:-4]+'_en.png')
 prefix='data/system/ed/staffpic/'
 images.update(prefix+f'staffpic{i}.png'for i in range(6))
 images.update(prefix+f'staffmoji{i}{lang}.png'for i in range(12)for lang in ['','_en'])
 images.update(prefix+n+'.png'for n in ['staffwaku','staffbg','sakura'])
 images.difference_update(previous['sources'])
 for lang in ['','_en']:
  raw=read('data/system/ed/staffroll'+lang+'.csv');assert zlib.decompress(raw[13:])==(a.base/('ending-staffroll'+lang+'.csv.bin')).read_bytes()
 eft_path='data/effect/staff_blossum.eft';eft=read(eft_path);layout=parse(eft);assert len(layout['emitters'])==2 and all(e['kind']==1 and e['bytes']==472 for e in layout['emitters'])
 assert layout['textures']==['Texture/Effect/petal_0000.nhtex'];texture_path=str(PurePosixPath(eft_path).parent/layout['textures'][0]);petal=nhtex_image(read(texture_path))
 title_path='data/effect/title_back_petal.eft';title_eft=read(title_path);title_layout=parse(title_eft)
 assert len(title_layout['emitters'])==1 and title_layout['emitters'][0]['kind']==1 and title_layout['emitters'][0]['bytes']==472
 assert title_layout['textures']==['Texture/Effect/graze_petal.nhtex']
 title_petal=nhtex_image(read(str(PurePosixPath(title_path).parent/title_layout['textures'][0])))
 row=table(read('data/bgm/bgm.csv'))[508];track=json.loads((a.base/'music-room.json').read_text('utf8'))['decoded_tracks']['508'];ogg=read(row['path'])
 assert row['path']==track['path']and len(ogg)==track['ogg_bytes']and hashlib.sha256(ogg).hexdigest()==track['ogg_sha256']
 pcm=(a.base/'music-508.pcm').read_bytes()
 assert pcm[:4]==b'TMBG'and struct.unpack_from('<5I',pcm,4)==tuple(track[k]for k in ['rate','channels','frames','loop_start_sample','loop_end_sample'])and hashlib.sha256(pcm[24:]).hexdigest()==track['pcm_sha256']
 assert any(expression(row['path'])+op+expression('/music-508.pcm')in(a.base/'music-files.nut').read_text('ascii')for op in['] <- ',']='])
 atlases=[]
 for file in a.base.glob('*.bin'):
  with file.open('rb')as f:magic=f.read(8)
  if magic==b'TH155V02':
   try:atlases.append(maximum_atlas(file))
   except ValueError as e:
    if str(e)!='max() arg is an empty sequence':raise
 atlas=max(atlases)+1;art=[];textures={}
 for path in sorted(images):
  raw=read(path);image=Image.open(io.BytesIO(raw)).convert('RGBA')if raw.startswith(b'\x89PNG')else bitmap(raw,None)
  textures[path]=[atlas,len(art),*image.size];art.append(image_url(image))
 petal_index=len(art);art.append(image_url(petal.convert('RGBA')))
 title_petal_index=len(art);art.append(image_url(title_petal.convert('RGBA')))
 files['ending-staff-blossum.eft']=eft
 files['ending-title-back-petal.eft']=title_eft
 data=dict(events={event_path:'/ending-type1-yukari.pl'},textures=textures,scenarios=['yukari'],staffroll_types=[1],
  effects={20:dict(file='/ending-staff-blossum.eft',atlas=atlas,emitters=[[0,0],[1,1]]),21:dict(file='/ending-title-back-petal.eft',atlas=atlas,emitters=[[0,2]])})
 files['ending-type1-data.nut']=('return '+expression(data)+';').encode('ascii')
 for name in ['ending_host.nut','menu_host.nut']:files[name]=(ROOT/'src'/name).read_bytes()
 a.output.mkdir();replaced=set(files)|{'manifest.json','ending-type1.bin','ending-type1-points.bin','ending-type1.json'}
 for source in a.base.iterdir():
  if not source.is_file()or source.name in replaced:continue
  if source.name in ['system.dat','score.dat','config.ini']:shutil.copyfile(source,a.output/source.name)
  else:os.link(source,a.output/source.name)
 visual=write_visuals([dict(images=art)],dict(textures=[],meshes=[]),a.output/'ending-type1.bin',supplemental=True,first_atlas=atlas)
 with(a.output/'ending-type1.bin').open('rb')as f:
  assert f.read(8)==b'TH155V02';count=struct.unpack('<I',f.read(4))[0]
  for _ in range(count):w,h,fmt,size=struct.unpack('<4I',f.read(16));f.seek(size,1)
  count=struct.unpack('<I',f.read(4))[0];mapping={(a,b):c for a,b,c in struct.iter_unpack('<3I',f.read(count*12))}
 points=[]
 for index,e in enumerate(layout['emitters']):
  block=eft[e['offset']:e['offset']+472]
  # Retail animation mode3 selects discrete sheet frames in EffectPoint;
  # only mode2,or mode1 with interpolation,needs the dual-frame shader.
  assert block[0x158:0x15b]==bytes([3,0x10,1])and block[0xb0]==2 and struct.unpack_from('<I',block,8)[0]==texture_key(layout['textures'][0])and block[0x26]==3
  points.append((atlas,index,mapping[atlas,petal_index],1,2,0,1,*struct.unpack_from('<4f',block,12)))
 block=title_eft[36:508]
 assert block[0x158:0x15b]==bytes([3,0,0x61])and block[0xb0]==7 and block[0x26]==3 and struct.unpack_from('<I',block,8)[0]==texture_key(title_layout['textures'][0])
 points.append((atlas,2,mapping[atlas,title_petal_index],6,2,0,17,*struct.unpack_from('<4f',block,12)))
 files['ending-type1-points.bin']=b'TH155P01'+struct.pack('<I',len(points))+b''.join(struct.pack('<7I4f',*row)for row in points)
 for name,raw in files.items():(a.output/name).write_bytes(raw);manifest[name]=hashlib.sha256(raw).hexdigest()
 manifest['ending-type1.bin']=sha(a.output/'ending-type1.bin');(a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf8')
 report=dict(passed=True,scope=__doc__,base=str(a.base),base_manifest_sha256=sha(a.base/'manifest.json'),manifest_sha256=sha(a.output/'manifest.json'),sources=sources,visuals=visual,
  ending_bank_reused=sha(a.output/'ending-ui.bin')==sha(a.base/'ending-ui.bin'),staffroll_module_unchanged=True,staffroll_end_ms=96179,staffroll_bgm=508,
  textures=textures,effect=dict(id=20,path=eft_path,atlas=atlas,emitters=layout['emitters'],material_rows=points,petal_image_index=petal_index),scenarios=['yukari'],staffroll_types=[1],
  output_files={n:manifest[n]for n in [*files,'ending-type1.bin']},original_states_compared=False,pixels_compared=False,natural_story_completion=False)
 report['title_return_effect']=dict(id=21,path=title_path,layout=title_layout)
 report['bgm_contract']=dict(original_row=row,decoded=track,prepared_sha256=sha(a.base/'music-508.pcm'))
 (a.output/'ending-type1.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps(dict(passed=True,atlas=atlas,new_images=len(art),bytes=visual['bytes'],reused_ending_bank=report['ending_bank_reused'])))
if __name__=='__main__':raise SystemExit(main())
