"""Install the original input module with native STORY dialogue devices."""
import argparse,hashlib,json,os,shutil
from pathlib import Path
from actor_sprites import GameResources
ROOT=Path(__file__).resolve().parents[1]
def sha(p):
 with p.open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['game','base','output']:p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();version=json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files'];assert all(sha(a.game/n)==version[n]['sha256']for n in ['th155.exe','th155.pak','th155b.pak'])
 m=json.loads((a.base/'manifest.json').read_text('utf8'));assert all(sha(a.base/n)==h for n,h in m.items())
 raw=GameResources(a.game).read('data/script/input.nut');files={'player-input-module.bin':raw,'player_input_host.nut':(ROOT/'src/player_input_host.nut').read_bytes()};a.output.mkdir()
 for source in a.base.iterdir():
  if source.is_file()and source.name not in set(files)|{'manifest.json','system.dat','score.dat','config.ini'}:os.link(source,a.output/source.name)
 for n in ['system.dat','score.dat','config.ini']:
  if(a.base/n).exists():shutil.copyfile(a.base/n,a.output/n)
 for n,data in files.items():(a.output/n).write_bytes(data);m[n]=hashlib.sha256(data).hexdigest()
 (a.output/'manifest.json').write_text(json.dumps(m,indent=2)+'\n','utf8');assert all(sha(a.output/n)==h for n,h in m.items())
 report=dict(passed=True,manifest_files_verified=len(m),base_manifest_sha256=sha(a.base/'manifest.json'),manifest_sha256=sha(a.output/'manifest.json'),original_input_module_sha256=hashlib.sha256(raw).hexdigest(),sources={n:hashlib.sha256(b).hexdigest()for n,b in files.items()},large_resources_hardlinked=True,full_story_accepted=False)
 (a.output/'native-dialogue-input-sources.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps(report))
if __name__=='__main__':main()
