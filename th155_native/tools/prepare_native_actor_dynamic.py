"""Install the dynamic Actor manager bridge,sharing existing immutable resources."""
import argparse,hashlib,json,os,shutil
from pathlib import Path
from talk_resources import ROOT
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['game','base','output']:p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();pins=json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files'];assert all(sha(a.game/n)==pins[n]['sha256'] for n in ['th155.exe','th155.pak','th155b.pak'])
 m=json.loads((a.base/'manifest.json').read_text('utf8'));assert all(sha(a.base/n)==h for n,h in m.items());a.output.mkdir()
 for q in a.base.iterdir():
  if q.is_file() and q.name not in ['actor_definition_host.nut','manifest.json','system.dat','score.dat','config.ini']:os.link(q,a.output/q.name)
 for n in ['system.dat','score.dat','config.ini']:
  if(a.base/n).exists():shutil.copyfile(a.base/n,a.output/n)
 name='actor_definition_host.nut';data=(ROOT/'src'/name).read_bytes();(a.output/name).write_bytes(data);m[name]=hashlib.sha256(data).hexdigest();(a.output/'manifest.json').write_text(json.dumps(m,indent=2)+'\n','utf8');assert all(sha(a.output/n)==h for n,h in m.items())
 report=dict(passed=True,assets=str(a.output),assets_manifest_sha256=sha(a.output/'manifest.json'),base_manifest_sha256=sha(a.base/'manifest.json'),files_verified=len(m),changed_files=[name],changed_source_bytes=len(data),large_payload_shared=True,full_story_accepted=False)
 (a.output/'native-actor-dynamic-sources.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps(report))
if __name__=='__main__':main()
