"""Bind proven original PAT6 effect-load failures without fabricating resources.

Migrate a frozen B02 bank to B03 while preserving every material/texture record.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
from actor_sprites import GameResources
from native_embedded_dependencies import pat_bindings
from pak_index import path_id


def sha(path):
    with Path(path).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['base','output']:p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--game',type=Path,required=True)
    a=p.parse_args();manifest=json.loads((a.base/'manifest.json').read_text(encoding='utf8'))
    assert all(sha(a.base/n)==h for n,h in manifest.items())
    resources=GameResources(a.game);patterns,bindings=pat_bindings(a.base);absent=[];present=0
    for name,uses in sorted(bindings.items()):
        original='data/effect/'+name
        if path_id(original.encode('cp932'))not in resources.files:absent.append(dict(resource=name,original=original,bindings=uses))
        else:
            assert resources.read(original)==(a.base/name).read_bytes();present+=1
    raw=(a.base/'embedded-materials.bin').read_bytes();assert raw[:8]==b'TH155B02'
    extension=bytearray(struct.pack('<I',len(absent)))
    for row in absent:
        name=row['resource'].encode('cp932');extension+=struct.pack('<I',len(name))+name
    updated=b'TH155B03'+raw[8:]+extension
    a.output.mkdir()
    for source in a.base.iterdir():
        if not source.is_file()or source.name in ['manifest.json','embedded-materials.bin','missing-effect-gates-preparation.json']:continue
        if source.name in ['system.dat','score.dat','config.ini']:shutil.copyfile(source,a.output/source.name)
        else:os.link(source,a.output/source.name)
    (a.output/'embedded-materials.bin').write_bytes(updated);manifest['embedded-materials.bin']=sha(a.output/'embedded-materials.bin')
    (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf8')
    assert all(sha(a.output/n)==h for n,h in manifest.items())
    result=dict(passed=True,scope=__doc__,base_manifest_sha256=sha(a.base/'manifest.json'),manifest_sha256=sha(a.output/'manifest.json'),original_files={n:sha(a.game/n)for n in ['th155.exe','th155.pak','th155b.pak']},present_resources_verified=present,patterns=len(patterns),unavailable=absent,material_texture_records_byte_identical=updated[8:len(raw)]==raw[8:],only_changed_payload='embedded-materials.bin',added_metadata_bytes=len(extension),original_EFTs_or_textures_fabricated=False)
    (a.output/'missing-effect-gates-preparation.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8');print(json.dumps(result));return 0


if __name__=='__main__':raise SystemExit(main())
