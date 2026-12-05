"""Share immutable resources and update the native UI ordering bridge hosts."""
import argparse,hashlib,json,os,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):
 with p.open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['base','output']:p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();manifest=json.loads((a.base/'manifest.json').read_text('utf8'));assert all(sha(a.base/n)==h for n,h in manifest.items());files={n:(ROOT/'src'/n).read_bytes()for n in ['gauge_host.nut','ui_render.nut']};a.output.mkdir()
 for path in a.base.iterdir():
  if path.is_file()and path.name not in set(files)|{'manifest.json','system.dat','score.dat','config.ini'}:os.link(path,a.output/path.name)
 for name in ['system.dat','score.dat','config.ini']:
  if(a.base/name).exists():shutil.copyfile(a.base/name,a.output/name)
 for name,data in files.items():(a.output/name).write_bytes(data);manifest[name]=hashlib.sha256(data).hexdigest()
 (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf8');assert all(sha(a.output/n)==h for n,h in manifest.items())
 report=dict(passed=True,base=str(a.base),assets=str(a.output),base_manifest_sha256=sha(a.base/'manifest.json'),assets_manifest_sha256=sha(a.output/'manifest.json'),files_verified=len(manifest),changed_hosts={n:manifest[n]for n in files},all_large_resources_hardlinked=True,captured_draw_state_supplied=False)
 (a.output/'native-render-order-sources.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps(report))
if __name__=='__main__':main()
