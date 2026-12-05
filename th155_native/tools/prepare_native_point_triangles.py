"""Extend a frozen bank with the six measured untextured triangle materials.

Keep existing material records byte-identical and all other payloads immutable.
This preparation does not assert runtime or whole-character acceptance.
"""
import argparse,hashlib,json,os,shutil,struct
from pathlib import Path
from native_embedded_dependencies import material_metadata

def decode(raw):
    assert raw[:8]==b'TH155B02';p=8
    def number():
        nonlocal p
        n=struct.unpack_from('<I',raw,p)[0];p+=4;return n
    def text():
        nonlocal p
        n=number();p+=n
    for _ in range(number()):text();number()
    for _ in range(number()):text()
    header=raw[:p];count=number();points={}
    for _ in range(count):
        record=raw[p:p+44];p+=44;points[struct.unpack_from('<II',record)]=record
    return header,points,raw[p:]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['base','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();manifest=json.loads((a.base/'manifest.json').read_bytes())
    previous=(a.base/'embedded-materials.bin').read_bytes()
    assert hashlib.sha256(previous).hexdigest()==manifest['embedded-materials.bin']
    rows=json.loads((a.base/'embedded-dependencies.json').read_bytes())['rows']
    updated,summary=material_metadata(a.base,rows);before=decode(previous);after=decode(updated)
    assert before[0]==after[0] and before[2]==after[2]
    assert all(after[1][k]==v for k,v in before[1].items())
    added=sorted(after[1].keys()-before[1].keys());expected=[]
    for name,index in [('guardCrash.eft',0),('guard_cancel.eft',1),('spell_break.eft',0),('udonge_climaxBreakGlass.eft',0),('udonge_shatterCamera.eft',0),('udonge_shatterCamera.eft',1)]:
        key=(1000+next(i for i,r in enumerate(rows)if r['resource']==name),index)
        values=struct.unpack('<7I4f',after[1][key]);assert values[2]==0xffffffff and values[4:7]==(4,0,1)
        expected.append(key)
    assert added==sorted(expected);a.output.mkdir()
    for path in a.base.iterdir():
        if not path.is_file()or path.name in ['manifest.json','embedded-materials.bin','point-material-extension.json']:continue
        if path.name in ['system.dat','score.dat','config.ini']:shutil.copyfile(path,a.output/path.name)
        else:os.link(path,a.output/path.name)
    (a.output/'embedded-materials.bin').write_bytes(updated)
    manifest['embedded-materials.bin']=hashlib.sha256(updated).hexdigest()
    (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf8')
    result=dict(passed=True,scope=__doc__,base=str(a.base),old_material_records=len(before[1]),new_material_records=len(after[1]),added=added,previous_records_byte_identical=True,texture_names_and_meshes_byte_identical=True,only_changed_payload='embedded-materials.bin',material_sha256=manifest['embedded-materials.bin'],support_sha256=manifest['embedded-point-kernels.bin'])
    (a.output/'point-material-extension.json').write_text(json.dumps(result,indent=2)+'\n','utf8');print(json.dumps(result))
if __name__=='__main__':main()
