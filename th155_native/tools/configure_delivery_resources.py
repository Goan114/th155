"""Attach an external, manifest-pinned prepared bank; game resources stay outside ZIP."""
import argparse,concurrent.futures,hashlib,json,os,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path,nargs='?');p.add_argument('--refresh',action='store_true');a=p.parse_args()
 source=(a.source or Path(input('Prepared resource bank path: ').strip().strip('"'))).resolve()
 expected=json.loads((ROOT/'runtime/resource-manifest.json').read_text('utf8'))
 original=(source/'manifest.json').read_bytes()
 if json.loads(original)!=expected:raise ValueError('Requires the declared prepared resource bank, not a raw game installation or a different resource version.')
 extras=json.loads((ROOT/'runtime/required-extras.json').read_text('utf8'))
 assert all(hashlib.sha256((source/n).read_bytes()).hexdigest()==h for n,h in extras.items())
 target=ROOT/'runtime/assets'
 if target.exists():
  if not a.refresh:raise RuntimeError('runtime/assets already exists; use --refresh to update immutable resources while preserving player files.')
  from native_replay_workspace import refresh_bank
  report=refresh_bank(source,target,ROOT/'runtime/resource-history')
  (ROOT/'runtime/resource-source.json').write_text(json.dumps(dict(source=str(source),manifest_sha256=hashlib.sha256(original).hexdigest(),player_profile_private=True,resource_refresh=report),indent=2)+'\n')
  print(json.dumps(report));return
 target.mkdir()
 def install(name):
  src=source/name;dst=target/name;dst.parent.mkdir(parents=True,exist_ok=True)
  if name.endswith('.nut'):shutil.copyfile(src,dst)
  else:
   try:os.link(src,dst)
   except OSError:shutil.copyfile(src,dst)
 with concurrent.futures.ThreadPoolExecutor(max_workers=12)as pool:list(pool.map(install,expected))
 (target/'manifest.json').write_bytes(original)
 for name in extras:shutil.copyfile(source/name,target/name)
 for n in ['system.dat','score.dat']:shutil.copyfile(ROOT/'profiles/default'/n,target/n)
 (ROOT/'runtime/resource-source.json').write_text(json.dumps(dict(source=str(source),manifest_sha256=hashlib.sha256(original).hexdigest(),player_profile_private=True),indent=2)+'\n')
 print('Resources configured. Start run.cmd; saves stay in runtime/assets.')
if __name__=='__main__':main()
