"""Share runtime resources,prepare PAT6 dependencies and connect frame phases."""
import argparse,hashlib,json,os,shutil,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from native_embedded_dependencies import prepare_dependencies
ROOT=Path(__file__).resolve().parents[1]
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['base','output']:parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--game',type=Path,required=True)
    args=parser.parse_args();manifest=json.loads((args.base/'manifest.json').read_text('utf8'))
    assert all(sha(args.base/n)==h for n,h in manifest.items())
    args.output.mkdir();name='menu_host.nut';data=(ROOT/'src'/name).read_bytes()
    for source in args.base.iterdir():
        if source.is_file()and source.name not in [name,'manifest.json','system.dat','score.dat','config.ini','native-embedded-sources.json','embedded-dependencies.json','embedded-materials.bin']:os.link(source,args.output/source.name)
    for mutable in ['system.dat','score.dat','config.ini']:
        if(args.base/mutable).exists():shutil.copyfile(args.base/mutable,args.output/mutable)
    (args.output/name).write_bytes(data);manifest[name]=hashlib.sha256(data).hexdigest()
    dependencies=prepare_dependencies(args.output,args.game,manifest)
    (args.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf8')
    assert all(sha(args.output/n)==h for n,h in manifest.items())
    report=dict(passed=True,assets=str(args.output),base_manifest_sha256=sha(args.base/'manifest.json'),assets_manifest_sha256=sha(args.output/'manifest.json'),files_verified=len(manifest),changed_files=[name]+dependencies['written_files'],changed_source_bytes=len(data),dependencies=dependencies,large_payload_shared=True,full_story_accepted=False)
    (args.output/'native-embedded-sources.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps(report))
if __name__=='__main__':main()
