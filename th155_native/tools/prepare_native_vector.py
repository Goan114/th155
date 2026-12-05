"""Update the vector script adapter while sharing immutable prepared assets."""
import argparse,hashlib,json,os,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):
 with p.open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['base','output']:p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();m=json.loads((a.base/'manifest.json').read_text('utf8'));assert all(sha(a.base/n)==h for n,h in m.items());a.output.mkdir();name='reimu_volley.nut';raw=(ROOT/'src'/name).read_bytes()
 for path in a.base.iterdir():
  if path.is_file()and path.name not in {name,'manifest.json','system.dat','score.dat','config.ini'}:os.link(path,a.output/path.name)
 for n in ['system.dat','score.dat','config.ini']:
  if(a.base/n).exists():shutil.copyfile(a.base/n,a.output/n)
 (a.output/name).write_bytes(raw);m[name]=hashlib.sha256(raw).hexdigest();(a.output/'manifest.json').write_text(json.dumps(m,indent=2)+'\n','utf8');assert all(sha(a.output/n)==h for n,h in m.items())
 report=dict(passed=True,base_manifest_sha256=sha(a.base/'manifest.json'),assets_manifest_sha256=sha(a.output/'manifest.json'),manifest_files_verified=len(m),changed=[name],large_resources_hardlinked=True,full_story_accepted=False);(a.output/'native-vector-sources.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps(report))
if __name__=='__main__':main()
