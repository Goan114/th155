"""Start one fresh immutable link generation without duplicating every capture.

NTFS per-file hard-link exhaustion is a fixture preparation failure,not a game
failure. Copy the bank once,verify every manifest payload,and share that seed.
"""
import argparse,hashlib,json,shutil
from pathlib import Path

def sha(path):
    with path.open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['base','output']:p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();manifest_bytes=(a.base/'manifest.json').read_bytes();manifest=json.loads(manifest_bytes)
    sources=list(a.base.iterdir());assert all(source.is_file()for source in sources)
    sample=a.base/'07fcabc4.bin';old_links=sample.stat().st_nlink
    a.output.mkdir();total=0
    for source in sources:
        shutil.copyfile(source,a.output/source.name);total+=source.stat().st_size
    for name,digest in manifest.items():assert sha(a.output/name)==digest,name
    assert (a.output/'manifest.json').read_bytes()==manifest_bytes
    result=dict(passed=True,scope=__doc__,base=str(a.base),output=str(a.output),files=len(sources),copied_bytes=total,manifest_payloads_verified=len(manifest),manifest_sha256=sha(a.output/'manifest.json'),manifest_byte_identical=True,sample=sample.name,old_sample_link_count=old_links,new_sample_link_count=(a.output/sample.name).stat().st_nlink,old_files_or_evidence_removed=False,original_game_modified=False)
    (a.output/'link-generation-preparation.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8');print(json.dumps(result));return 0

if __name__=='__main__':raise SystemExit(main())
