"""Refresh PAT6 material metadata while hardlinking immutable prepared assets."""
import argparse,hashlib,json,os,shutil
from pathlib import Path
from native_embedded_dependencies import material_metadata

def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['base','output']:p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();manifest=json.loads((a.base/'manifest.json').read_text('utf8'))
    assert all(sha(a.base/name)==digest for name,digest in manifest.items())
    dependencies=json.loads((a.base/'embedded-dependencies.json').read_text('utf8'))
    assert all(sha(a.base/row['resource'])==row['sha256']for row in dependencies['rows'])
    raw,counts=material_metadata(a.base,dependencies['rows'],[r['resource']for r in dependencies.get('absent_original_dependencies',[])]);a.output.mkdir()
    changed='embedded-materials.bin'
    for path in a.base.iterdir():
        if path.is_file()and path.name not in {changed,'manifest.json','system.dat','score.dat','config.ini','material-preparation.json'}:os.link(path,a.output/path.name)
    for name in ['system.dat','score.dat','config.ini']:
        if(a.base/name).exists():shutil.copyfile(a.base/name,a.output/name)
    (a.output/changed).write_bytes(raw);manifest[changed]=hashlib.sha256(raw).hexdigest()
    (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf8')
    assert all(sha(a.output/name)==digest for name,digest in manifest.items())
    report=dict(passed=True,scope=__doc__,base_manifest_sha256=sha(a.base/'manifest.json'),manifest_sha256=sha(a.output/'manifest.json'),changed=[changed],materials=counts,full_resource_behavior_accepted=False)
    (a.output/'material-preparation.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps(report))
if __name__=='__main__':main()
