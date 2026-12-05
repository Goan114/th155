"""Connect original effect mask closures to the native mask/filter boundary."""
import argparse,hashlib,json,os,shutil
from pathlib import Path
from actor_sprites import GameResources
from extract_closure import extract
from talk_resources import ROOT

def sha(path):
 with path.open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def prepare(resources):
 raw=resources.read('data/script/effect.nut');assert hashlib.sha256(raw).hexdigest()=='79a1d286b50f86a15d095ca0c0f432eac748a9add34da48943daba1696c88f4e'
 files={'effect-api-'+name+'.bin':extract(raw,name)for name in ['Update','AddUpdateMask']}
 files['menu_host.nut']=(ROOT/'src/menu_host.nut').read_bytes()
 return files,dict(path='data/script/effect.nut',bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['game','base','output']:p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();version=json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files']
 assert all(sha(a.game/n)==version[n]['sha256']for n in ['th155.exe','th155.pak','th155b.pak'])
 manifest=json.loads((a.base/'manifest.json').read_text('utf8'));assert all(sha(a.base/n)==h for n,h in manifest.items())
 files,source=prepare(GameResources(a.game));a.output.mkdir()
 for path in a.base.iterdir():
  if path.is_file()and path.name not in set(files)|{'manifest.json','system.dat','score.dat','config.ini'}:os.link(path,a.output/path.name)
 for name in ['system.dat','score.dat','config.ini']:
  if(a.base/name).exists():shutil.copyfile(a.base/name,a.output/name)
 for name,data in files.items():(a.output/name).write_bytes(data);manifest[name]=hashlib.sha256(data).hexdigest()
 (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf8');assert all(sha(a.output/n)==h for n,h in manifest.items())
 report=dict(passed=True,base=str(a.base),assets=str(a.output),base_manifest_sha256=sha(a.base/'manifest.json'),assets_manifest_sha256=sha(a.output/'manifest.json'),files_verified=len(manifest),source=source,original_closures_unchanged=True,full_effect_world_accepted=False)
 (a.output/'native-effect-mask-sources.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps(report))
if __name__=='__main__':main()
