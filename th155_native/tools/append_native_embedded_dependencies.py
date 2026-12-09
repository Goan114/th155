"""Append newly encountered PAT6 resources while preserving qualified bank IDs.

Existing material and qualified-kernel records stay byte-identical. Preparation
does not qualify new emitter behavior; explicit original-function evidence is
required before appending point/ring admission records.
"""
import argparse,hashlib,io,json,os,shutil,struct
from pathlib import Path
from actor_sprites import GameResources
from eft_info import texture_key
from native_embedded_dependencies import pat_bindings,eft_envelope,native_texture,material_metadata

def sha(path):
    with path.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()

def read_materials(raw):
    f=io.BytesIO(raw)
    def number():return struct.unpack('<I',f.read(4))[0]
    def text():return f.read(number()).decode('cp932')
    magic=f.read(8);assert magic in (b'TH155B02',b'TH155B03')
    banks=[(text(),number())for _ in range(number())]
    textures=[text()for _ in range(number())]
    points=[f.read(44)for _ in range(number())]
    meshes=[f.read(24)for _ in range(number())]
    absent=[text()for _ in range(number())]if magic==b'TH155B03'else[]
    assert f.read()==b''
    return banks,textures,points,meshes,absent

def write_materials(banks,textures,points,meshes,absent):
    f=io.BytesIO()
    def number(n):f.write(struct.pack('<I',n))
    def text(s):b=s.encode('cp932');number(len(b));f.write(b)
    f.write(b'TH155B03'if absent else b'TH155B02');number(len(banks))
    for name,atlas in banks:text(name);number(atlas)
    number(len(textures))
    for name in textures:text(name)
    for rows in (points,meshes):
        number(len(rows))
        for row in rows:f.write(row)
    if absent:
        number(len(absent))
        for name in absent:text(name)
    return f.getvalue()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['base','output','qualification']:p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--game',type=Path,default=Path('D:/Touhou-project/Game/th155-1.21b'))
    a=p.parse_args();manifest=json.loads((a.base/'manifest.json').read_text('utf8'))
    assert all(sha(a.base/n)==h for n,h in manifest.items())
    pins=json.loads((Path(__file__).resolve().parents[1]/'evidence/version.json').read_text('utf8'))['files']
    for name in ['th155.exe','th155.pak','th155b.pak']:assert sha(a.game/name)==pins[name]['sha256']
    old=json.loads((a.base/'embedded-dependencies.json').read_text('utf8'))
    qualification=json.loads(a.qualification.read_text('utf8'));assert qualification['passed']
    patterns,bindings=pat_bindings(a.base);known={r['resource']for r in old['rows']}
    absent={r['resource']for r in old.get('absent_original_dependencies',[])}
    new=sorted(set(bindings)-known-absent);assert new
    a.output.mkdir();mutable={'system.dat','score.dat','config.ini'}
    changed={'manifest.json','embedded-dependencies.json','embedded-materials.bin','embedded-point-kernels.bin','embedded-ring-kernels.bin'}
    for source in a.base.iterdir():
        if source.is_file()and source.name not in changed:
            if source.name in mutable:shutil.copyfile(source,a.output/source.name)
            else:os.link(source,a.output/source.name)
    written=[]
    def write(name,raw):
        target=a.output/name;digest=hashlib.sha256(raw).hexdigest()
        if target.exists():assert sha(target)==digest,name
        else:target.write_bytes(raw);written.append(name)
        manifest[name]=digest
    resources=GameResources(a.game);rows=[];texture_rows={t['original']:t for t in old['textures']}
    for name in new:
        original='data/effect/'+name;raw=resources.read(original);emitters,textures=eft_envelope(raw)
        assert qualification['resources'][name]['sha256']==hashlib.sha256(raw).hexdigest()
        write(name,raw)
        for texture in textures:
            source='data/effect/'+texture
            if source not in texture_rows:
                encoded=resources.read(source);payload,encoding=native_texture(encoded)
                filename='embedded-image-'+hashlib.sha256(payload).hexdigest()+'.bin';write(filename,payload)
                texture_rows[source]=dict(original=source,original_sha256=hashlib.sha256(encoded).hexdigest(),original_bytes=len(encoded),prepared=filename,prepared_sha256=sha(a.output/filename),prepared_bytes=len(payload),encoding=encoding)
        rows.append(dict(resource=name,original=original,sha256=sha(a.output/name),bindings=bindings[name],emitters=emitters,textures=[dict(name=t,key=texture_key(t),source='data/effect/'+t,prepared=texture_rows['data/effect/'+t]['prepared'])for t in textures]))
    oldmat=read_materials((a.base/'embedded-materials.bin').read_bytes())
    raw,counts=material_metadata(a.output,rows);assert not counts['skipped'],counts['skipped']
    local=read_materials(raw);banks,textures,points,meshes,unavailable=[list(v)for v in oldmat]
    atlas_map={v:max(v for _,v in banks)+1+i for i,(_,v)in enumerate(local[0])}
    banks.extend((name,atlas_map[v])for name,v in local[0])
    for name in local[1]:
        if name not in textures:textures.append(name)
    tex_map={i:textures.index(name)for i,name in enumerate(local[1])};tex_map[0xffffffff]=0xffffffff
    for row in local[2]:
        v=list(struct.unpack('<7I4f',row));v[0]=atlas_map[v[0]];v[2]=tex_map[v[2]];points.append(struct.pack('<7I4f',*v))
    for row in local[3]:
        v=list(struct.unpack('<6I',row));v[0]=atlas_map[v[0]]
        for i in (2,4,5):v[i]=tex_map[v[i]]
        meshes.append(struct.pack('<6I',*v))
    write('embedded-materials.bin',write_materials(banks,textures,points,meshes,unavailable))
    for kind,filename,magic,size in [(1,'embedded-point-kernels.bin',b'TH155P01',516),(3,'embedded-ring-kernels.bin',b'TH155R01',432)]:
        previous=(a.base/filename).read_bytes();assert previous[:8]==magic
        count=struct.unpack_from('<I',previous,8)[0];assert len(previous)==12+count*size
        records=[]
        for row in rows:
            raw=(a.output/row['resource']).read_bytes();offset=36
            for e in row['emitters']:
                block=raw[offset:offset+e['bytes']];offset+=len(block)
                if e['kind']!=kind or block[4]&1:continue
                q=qualification['resources'][row['resource']]['emitters'][str(e['index'])]
                assert q['accepted']and q['descriptor_sha256']==e['sha256']
                records.append(struct.pack('<II',dict(banks)[row['resource']],e['index'])+raw[:36]+block)
        write(filename,magic+struct.pack('<I',count+len(records))+previous[12:]+b''.join(records))
    combined=old['rows']+rows
    for row in combined:row['bindings']=bindings.get(row['resource'],row['bindings'])
    old.update(pattern_banks=len(patterns),resources=len(combined),bindings=sum(map(len,bindings.values())),rows=combined,textures=list(texture_rows.values()),unique_texture_sources=len(texture_rows),unique_prepared_textures=len({t['prepared']for t in texture_rows.values()}))
    write('embedded-dependencies.json',(json.dumps(old,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
    (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf8')
    assert all(sha(a.output/n)==h for n,h in manifest.items())
    result=dict(passed=True,base_manifest_sha256=sha(a.base/'manifest.json'),manifest_sha256=sha(a.output/'manifest.json'),new_resources=new,new_materials=counts,previous_material_records_byte_identical=True,previous_kernel_records_byte_identical=True,qualification_sha256=sha(a.qualification),new_atlases={n:v for n,v in banks if n in new},written_files=written,full_gameplay_or_pixels_accepted=False)
    (a.output/'embedded-append-report.json').write_text(json.dumps(result,indent=2)+'\n','utf8');print(json.dumps(result))

if __name__=='__main__':main()
