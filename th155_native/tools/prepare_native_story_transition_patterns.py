"""Prepare PATs named by every original STORY dialogue,including existing localized variants."""
import argparse,hashlib,json,os,re,shutil
from pathlib import Path
from actor_sprites import GameResources
from prepare_native_dialogue import dialogue_sources
from prepare_native_story_effects import prepare,FIRST
from talk_resources import ROOT
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['game','base','output']:p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();assert not a.output.exists()and a.output.resolve().is_relative_to(ROOT.resolve())
 pins=json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files'];assert all(sha(a.game/n)==pins[n]['sha256']for n in ['th155.exe','th155.pak','th155b.pak'])
 manifest=json.loads((a.base/'manifest.json').read_text('utf8'));assert all(sha(a.base/n)==h for n,h in manifest.items())
 g=GameResources(a.game);dialogues=dialogue_sources(g);paths=list(FIRST);localized_absent=[];original_absent=[];json_definitions=[];refs={}
 for path,raw in dialogues.items():
  refs[path]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
  for line in raw.decode('cp932').splitlines():
   if line.lstrip().startswith('#'):continue
   for resource in re.findall(r'data/[^,\s"\r\n]+\.pat',line):
    try:payload=g.read(resource)
    except KeyError:original_absent.append(resource);continue
    if payload[0]!=17:
     # LoadImageDef uses the independent JSON portrait loader,not Actor2D PAT.
     json.loads(payload.decode('cp932'));json_definitions.append(resource);continue
    if resource not in paths:paths.append(resource)
    if ',LoadAnimationLocal,'in line:
     localized=resource[:-4]+'_en.pat'
     try:g.read(localized)
     except KeyError:localized_absent.append(localized)
     else:
      if localized not in paths:paths.append(localized)
 files,sources=prepare(g,paths,original_absent);a.output.mkdir();replaced=set(files)|{'manifest.json','story-transition-patterns.json'};added=0
 for source in a.base.iterdir():
  if not source.is_file()or source.name in replaced:continue
  if source.name in ['system.dat','score.dat','config.ini']:shutil.copyfile(source,a.output/source.name)
  else:os.link(source,a.output/source.name)
 for name,raw in files.items():
  h=hashlib.sha256(raw).hexdigest()
  if manifest.get(name)==h:os.link(a.base/name,a.output/name)
  else:(a.output/name).write_bytes(raw);added+=len(raw)
  manifest[name]=h
 (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf8')
 r=dict(passed=True,scope=__doc__,base=str(a.base),base_manifest_sha256=sha(a.base/'manifest.json'),manifest_sha256=sha(a.output/'manifest.json'),dialogues=refs,patterns=paths,sources=sources,unique_prepared_PATs=len(paths),added_bytes=added,localized_original_absences=sorted(set(localized_absent)),
  original_absent_PATs=sorted(set(original_absent)),JSON_portrait_definitions_separate=sorted(set(json_definitions)),
  previous_first_three_indices_retained=paths[:3]==list(FIRST),preparer_sha256=sha(Path(__file__)),raw_PAT_and_texture_bytes_preserved=True,whole_story_or_pixels_accepted=False)
 (a.output/'story-transition-patterns.json').write_text(json.dumps(r,indent=2)+'\n','utf8');print(json.dumps(dict(passed=True,patterns=len(paths),dialogues=len(dialogues),added_bytes=added)))
if __name__=='__main__':raise SystemExit(main())
