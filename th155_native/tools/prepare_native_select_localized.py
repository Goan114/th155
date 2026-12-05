"""Add Japanese select resources in a fresh hard-linked native asset directory.

The normal full resource preparer includes these PATs in the main visuals file.
This incremental path preserves existing graphics/boot atlas IDs and avoids
copying the large base visuals binary. It never edits the base asset directory.
"""
import argparse,hashlib,json,os
from pathlib import Path
from actor_sprites import GameResources
from select_resources import localized
from native_visuals import maximum_atlas,write_visuals
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('game',type=Path);p.add_argument('base',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
 version=json.loads((ROOT/'evidence/version.json').read_text())['files']
 for n in ['th155.pak','th155b.pak']:
  with(a.game/n).open('rb')as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
  if digest!=version[n]['sha256']:raise ValueError('archive differs from pinned baseline:'+n)
 a.output.mkdir()
 replaced={'manifest.json','select_host.nut','visuals.json','select-localized.nut','select-localized.bin'}
 for source in a.base.iterdir():
  if source.is_file()and source.name not in replaced|{'system.dat','score.dat','config.ini'}:os.link(source,a.output/source.name)
 (a.output/'select_host.nut').write_bytes((ROOT/'src/select_host.nut').read_bytes())
 first=maximum_atlas(a.base/'visuals.bin')+1;files,art,sources=localized(GameResources(a.game),first)
 for n,b in files.items():(a.output/n[1:]).write_bytes(b)
 report=write_visuals(art,{'textures':[],'meshes':[]},a.output/'select-localized.bin',supplemental=True,first_atlas=first)
 graphics=json.loads((a.base/'visuals.json').read_text());graphics['localized']=dict(visuals=report,sources=sources);(a.output/'visuals.json').write_text(json.dumps(graphics,indent=2)+'\n','utf8')
 manifest=json.loads((a.base/'manifest.json').read_text())
 for n in ['select_host.nut','select-localized.nut','select-localized.bin']:manifest[n]=hashlib.sha256((a.output/n).read_bytes()).hexdigest()
 (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf8');print('Prepared Japanese select supplement:',report['textures'],'textures,',report['sprite_frames'],'frames,',report['bytes'],'bytes')
if __name__=='__main__':main()
