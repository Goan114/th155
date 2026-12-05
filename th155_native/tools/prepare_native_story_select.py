"""Add retail STORY selection to a fresh hard-linked native resource package."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from actor_sprites import GameResources
from native_visuals import maximum_atlas,write_visuals
from story_select_resources import prepare
from talk_resources import ROOT


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('game',type=Path);p.add_argument('base',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    version=json.loads((ROOT/'evidence/version.json').read_text())['files']
    for n in ['th155.pak','th155b.pak']:
        with (a.game/n).open('rb') as stream:assert hashlib.file_digest(stream,'sha256').hexdigest()==version[n]['sha256']
    manifest=json.loads((a.base/'manifest.json').read_text());assert all(sha(a.base/n)==h for n,h in manifest.items())
    resources=GameResources(a.game)
    binaries=['visuals.bin','stage-simple.bin','select-localized.bin','menu-extra.bin','replay-select.bin']
    atlas=1+max(maximum_atlas(a.base/n) for n in binaries if (a.base/n).exists())
    files,art,sources=prepare(resources,atlas)
    files['/select_host.nut']=(ROOT/'src/select_host.nut').read_bytes()
    a.output.mkdir();replaced={p.lstrip('/') for p in files}|{'manifest.json','visuals.json','story-select.bin','story-select.json'}
    for source in a.base.iterdir():
        if source.is_file() and source.name not in replaced|{'system.dat','score.dat','config.ini'}:os.link(source,a.output/source.name)
    for n,raw in files.items():
        name=n.lstrip('/');(a.output/name).write_bytes(raw);manifest[name]=sha(a.output/name)
    visual=write_visuals(art,dict(textures=[],meshes=[]),a.output/'story-select.bin',supplemental=True,first_atlas=atlas)
    manifest['story-select.bin']=sha(a.output/'story-select.bin')
    (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf-8')
    graphics=json.loads((a.base/'visuals.json').read_text());graphics['story_select']=visual
    (a.output/'visuals.json').write_text(json.dumps(graphics,indent=2)+'\n','utf-8')
    (a.output/'story-select.json').write_text(json.dumps(dict(sources=sources,visuals=visual,base_manifest_sha256=sha(a.base/'manifest.json'),manifest_sha256=sha(a.output/'manifest.json')),indent=2)+'\n','utf-8')
    print('Prepared STORY selector:',len(sources),'retail resources,',visual['bytes'],'new visual bytes')


if __name__=='__main__':main()
