"""Retain all original stage node/skin data for native TAK binding.

Extends the complete immutable resource bank;does not regenerate textures or
geometry. No runtime,animation or pixel acceptance is implied by preparation.
"""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
from actor_sprites import GameResources
from shrine_mesh import scene

ROOT=Path(__file__).resolve().parents[1]


def sha(path):
    with Path(path).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['game','base','output']:p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args()
    if a.output.exists():raise ValueError('Output must be fresh')
    version=json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files']
    for name in ['th155.exe','th155.pak','th155b.pak']:assert sha(a.game/name)==version[name]['sha256']
    manifest=json.loads((a.base/'manifest.json').read_text('utf8'))
    def verify(row):
        name,pin=row
        if sha(a.base/name)!=pin:raise ValueError('Base changed: '+name)
    with ThreadPoolExecutor(max_workers=8)as pool:list(pool.map(verify,manifest.items()))
    source=json.loads((a.base/'stage-source-report.json').read_text('utf8'))['models']
    resources=GameResources(a.game);output=bytearray(b'TH155K01'+struct.pack('<I',len(source)));rows=[]
    def word(*values):output.extend(struct.pack('<'+'I'*len(values),*values))
    def string(value):
        raw=value.encode('cp932');word(len(raw));output.extend(raw)
    for path,entry in sorted(source.items(),key=lambda row:row[1]['id']):
        raw=resources.read(path);assert hashlib.sha256(raw).hexdigest()==entry['sha256']
        nodes=[];meshes=scene(raw,root_matrix=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1],nodes=nodes)
        meshes=sorted(meshes,key=lambda m:m['name'].encode('cp932'));assert len(meshes)==entry['mesh_count']
        word(entry['id'],len(nodes),len(meshes))
        for node in nodes:
            word(node['parent']&0xffffffff);string(node['name']);output.extend(struct.pack('<16f',*node['local']))
        skinned=0;vertices=0;single_bone=0
        for mesh in meshes:
            word(mesh['node']);skin=mesh['skin'];word(int(skin is not None))
            if skin is None:continue
            weights=base64.b64decode(skin['weights']);count=len(weights)//16;word(count);output.extend(weights);word(len(skin['bones']))
            for bone in skin['bones']:string(bone['name']);output.extend(struct.pack('<16f',*bone['inverse']))
            skinned+=1;vertices+=count
            single_bone+=len(skin['bones'])==1 and all(v==0 for v in weights)
        rows.append(dict(path=path,id=entry['id'],sha256=entry['sha256'],nodes=len(nodes),meshes=len(meshes),skinned_meshes=skinned,skin_vertices=vertices,single_bone_unit_weight_meshes=single_bone))
    name='stage-model-bindings.bin';manifest[name]=hashlib.sha256(output).hexdigest();a.output.mkdir()
    host=(ROOT/'src/stage3d_host.nut').read_bytes();manifest['stage3d_host.nut']=hashlib.sha256(host).hexdigest()
    for path in a.base.iterdir():
        if not path.is_file()or path.name in ['manifest.json',name,'stage-model-bindings-report.json','stage3d_host.nut']:continue
        if path.name in ['system.dat','score.dat','config.ini']:shutil.copyfile(path,a.output/path.name)
        else:os.link(path,a.output/path.name)
    (a.output/name).write_bytes(output)
    (a.output/'stage3d_host.nut').write_bytes(host)
    (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf8')
    report=dict(scope=__doc__,models=rows,model_count=len(rows),skinned_model_count=sum(bool(r['skinned_meshes'])for r in rows),base_manifest_sha256=sha(a.base/'manifest.json'),manifest_sha256=sha(a.output/'manifest.json'),binding_sha256=manifest[name],binding_bytes=len(output),preparer_sha256=sha(Path(__file__)))
    (a.output/'stage-model-bindings-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8')
    print(json.dumps({key:report[key]for key in ['model_count','skinned_model_count','binding_bytes','binding_sha256']}))


if __name__=='__main__':main()
