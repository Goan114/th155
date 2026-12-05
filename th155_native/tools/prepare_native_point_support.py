"""Package measured point descriptors with existing native simulation/materials.

Only original root/descriptor bytes and routing IDs are loaded by the game.
The measured states remain evidence;the game always runs its C++ point kernel.
"""
import argparse,hashlib,json,os,shutil,struct
from pathlib import Path
from native_embedded_dependencies import material_metadata

def sha(p):
    with Path(p).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load(p):return json.loads(Path(p).read_text('utf8'))
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['base','measured','oracle','output']:p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();report=load(a.measured/'report.json');manifest=load(a.base/'manifest.json')
    assert report['manifest_sha256']==sha(a.base/'manifest.json')and report['oracle_sha256']==sha(a.oracle)
    assert report['completed']==report['total']and all(sha(a.base/n)==v for n,v in manifest.items())
    raw=(a.measured/'embedded-point-kernels.bin').read_bytes();assert raw[:8]==b'TH155P01'
    count=struct.unpack_from('<I',raw,8)[0];assert count==report['accepted']and len(raw)==12+516*count
    dependency_document=load(a.base/'embedded-dependencies.json');dependencies=dependency_document['rows'];accepted={(r['atlas'],r['index']):r for r in report['rows']if r['accepted']}
    assert len(accepted)==count
    for offset in range(12,len(raw),516):
        atlas,index=struct.unpack_from('<II',raw,offset);r=accepted[(atlas,index)];resource=dependencies[atlas-1000]['resource'];assert resource==r['resource']
        eft=(a.base/resource).read_bytes();pos=36
        for i in range(index):pos+=struct.unpack_from('<H',eft,pos)[0]
        root=raw[offset+8:offset+44];descriptor=raw[offset+44:offset+516]
        assert root==eft[:36]and descriptor==eft[pos:pos+472]
        assert hashlib.sha256(root).hexdigest()==r['root_sha256']and hashlib.sha256(descriptor).hexdigest()==r['descriptor_sha256']
        m=r['measurement'];assert m['passed']and m['cases']==30 and m.get('primitive_snapshots',m['quad_snapshots'])>0
        assert m['geometry_compared']or (report.get('visual_differences_allowed')and m['lifecycle_rng_compared']and r['visual_difference'])
    materials,counts=material_metadata(a.base,dependencies,[r['resource']for r in dependency_document.get('absent_original_dependencies',[])]);a.output.mkdir()
    generated={'manifest.json','embedded-materials.bin','embedded-point-kernels.bin','point-support-preparation.json'}
    for path in a.base.iterdir():
        if not path.is_file()or path.name in generated:continue
        if path.name in ['system.dat','score.dat','config.ini']:shutil.copyfile(path,a.output/path.name)
        else:os.link(path,a.output/path.name)
    (a.output/'embedded-materials.bin').write_bytes(materials);(a.output/'embedded-point-kernels.bin').write_bytes(raw)
    for name in ['embedded-materials.bin','embedded-point-kernels.bin']:manifest[name]=sha(a.output/name)
    (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf8')
    assert all(sha(a.output/n)==v for n,v in manifest.items())
    result=dict(passed=True,scope=__doc__,verified_points=count,changed=['embedded-materials.bin','embedded-point-kernels.bin'],measured_report_sha256=sha(a.measured/'report.json'),oracle_sha256=sha(a.oracle),support_sha256=sha(a.output/'embedded-point-kernels.bin'),base_manifest_sha256=sha(a.base/'manifest.json'),manifest_sha256=sha(a.output/'manifest.json'),materials=counts,original_resources_changed=False,whole_resources_or_characters_accepted=False)
    (a.output/'point-support-preparation.json').write_text(json.dumps(result,indent=2)+'\n','utf8');print(json.dumps({k:v for k,v in result.items()if k!='materials'}));return 0
if __name__=='__main__':raise SystemExit(main())
