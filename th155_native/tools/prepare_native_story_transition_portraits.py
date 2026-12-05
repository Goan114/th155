"""Append missing STORY JSON portraits while retaining all existing portrait atlas/image aliases."""
import argparse,hashlib,json,os,re,shutil,struct
from pathlib import Path,PurePosixPath
from actor_sprites import GameResources,bitmap
from prepare_native_dialogue import dialogue_sources
from talk_resources import ROOT,expression
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def strings(path):
 text=re.sub(r'\\x([0-9a-fA-F]{2})',lambda m:chr(int(m[1],16)),path.read_text('ascii'))
 return set(re.findall(r'\["([^"\r\n]+)"\]',text))
def extend(raw,values):
 return b'local data=(function(){'+raw+b'})();\n'+''.join('data['+expression(k)+'] <- '+expression(v)+';\n'for k,v in values.items()).encode('ascii')+b'return data;\n'
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['game','base','output']:p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();assert not a.output.exists()and a.output.resolve().is_relative_to(ROOT.resolve())
 pins=json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files'];assert all(sha(a.game/n)==pins[n]['sha256']for n in ['th155.exe','th155.pak','th155b.pak'])
 manifest=json.loads((a.base/'manifest.json').read_text('utf8'));assert all(sha(a.base/n)==h for n,h in manifest.items())
 g=GameResources(a.game);known=strings(a.base/'talk-animation-files.nut');known_images=strings(a.base/'talk-textures.nut');wanted=set()
 for raw in dialogue_sources(g).values():
  for line in raw.decode('cp932').splitlines():
   if line.lstrip().startswith('#')or ',LoadImageDef,'not in line:continue
   wanted.update(re.findall(r'data/[^,\s"\r\n]+\.pat',line))
 files={};definitions={};textures={};sources={};missing=[];payloads=[];ids={};image_rows=[]
 # New images can share the existing supplementary file without changing its
 # old atlas49 or texture IDs. The reader accepts multiple atlas IDs per bank.
 from native_visuals import maximum_atlas
 atlases=[]
 for path in a.base.glob('*.bin'):
  with path.open('rb')as f:magic=f.read(8)
  if magic==b'TH155V02':
   try:atlases.append(maximum_atlas(path))
   except ValueError as e:
    if str(e)!='max() arg is an empty sequence':raise
 atlas=max(atlases)+1
 def read(path):
  raw=g.read(path);sources[path]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest());return raw
 for path in sorted(wanted-known):
  definition=json.loads(read(path).decode('cp932'));stored=f'story-transition-portrait-{len(definitions)}.nut';files[stored]=('return '+expression(definition)+';').encode('ascii');definitions[path]='/'+stored
  for take in definition['take']:
   if take['is_child']or not take['layer']:continue
   for layer in take['layer']:
    for element in layer['element']:
     resource=str(PurePosixPath(path).parent/element['name'])
     if resource in known_images or resource in textures or resource in missing:continue
     try:raw=read(resource)
     except KeyError:missing.append(resource);continue
     image=bitmap(raw,None).convert('RGBA');pixels=image.tobytes();digest=hashlib.sha256(struct.pack('<2I',*image.size)+pixels).hexdigest()
     if digest not in ids:ids[digest]=len(payloads);payloads.append(struct.pack('<4I',*image.size,28,len(pixels))+pixels)
     index=len(image_rows);textures[resource]=[atlas,index,*image.size];image_rows.append((atlas,index,ids[digest]))
 old=(a.base/'story-portraits.bin').read_bytes();assert old[:8]==b'TH155V02';old_count=struct.unpack_from('<I',old,8)[0];at=12
 for _ in range(old_count):size=struct.unpack_from('<I',old,at+12)[0];at+=16+size
 old_textures=old[12:at];old_images=struct.unpack_from('<I',old,at)[0];at+=4;old_mapping=old[at:at+old_images*12];at+=old_images*12
 assert old[at:]==bytes(8),'Only image-only supplementary bank can be appended'
 raw=b'TH155V02'+struct.pack('<I',old_count+len(payloads))+old_textures+b''.join(payloads)+struct.pack('<I',old_images+len(image_rows))+old_mapping+b''.join(struct.pack('<3I',a,b,c+old_count)for a,b,c in image_rows)+bytes(8)
 files['story-portraits.bin']=raw;files['talk-animation-files.nut']=extend((a.base/'talk-animation-files.nut').read_bytes(),definitions);files['talk-textures.nut']=extend((a.base/'talk-textures.nut').read_bytes(),textures)
 a.output.mkdir();replaced=set(files)|{'manifest.json','story-transition-portraits.json'}
 for source in a.base.iterdir():
  if not source.is_file()or source.name in replaced:continue
  if source.name in ['system.dat','score.dat','config.ini']:shutil.copyfile(source,a.output/source.name)
  else:os.link(source,a.output/source.name)
 for n,raw in files.items():
  h=hashlib.sha256(raw).hexdigest()
  if manifest.get(n)==h:os.link(a.base/n,a.output/n)
  else:(a.output/n).write_bytes(raw)
  manifest[n]=h
 (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf8')
 r=dict(passed=True,scope=__doc__,base=str(a.base),base_manifest_sha256=sha(a.base/'manifest.json'),manifest_sha256=sha(a.output/'manifest.json'),sources=sources,wanted_definitions=sorted(wanted),reused_definitions=sorted(wanted&known),new_definitions=definitions,
  new_textures=textures,missing_original_images=missing,missing_image_failure_contract_accepted=False,atlas=atlas,new_decoded_texture_bytes=sum(len(v)for v in payloads),combined_bank_bytes=len(files['story-portraits.bin']),old_texture_bytes_retained=True,old_image_mapping_retained=True,old_bank_sha256=sha(a.base/'story-portraits.bin'),preparer_sha256=sha(Path(__file__)),whole_story_or_pixels_accepted=False)
 (a.output/'story-transition-portraits.json').write_text(json.dumps(r,indent=2)+'\n','utf8');print(json.dumps(dict(passed=True,wanted=len(wanted),new_definitions=len(definitions),new_images=len(textures),missing_original_images=missing,new_bytes=r['new_decoded_texture_bytes'])))
if __name__=='__main__':raise SystemExit(main())
