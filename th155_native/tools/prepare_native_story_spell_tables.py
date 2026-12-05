"""Prepare every original selector route's normal/Overdrive boss spell CSV;preserve decoded cells."""
import argparse,hashlib,json,os,shutil,struct,zlib
from pathlib import Path
from actor_sprites import GameResources
from closure import Closure
from prepare_native_dialogue import stage_rows
from talk_resources import ROOT,expression
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['game','base','output']:p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();assert not a.output.exists()and a.output.resolve().is_relative_to(ROOT.resolve())
 pins=json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files'];assert all(sha(a.game/n)==pins[n]['sha256']for n in ['th155.exe','th155.pak','th155b.pak'])
 manifest=json.loads((a.base/'manifest.json').read_text('utf8'));assert all(sha(a.base/n)==h for n,h in manifest.items())
 g=GameResources(a.game);sources={};files={};mapping={};routes=[];absent=[]
 def read(path):
  raw=g.read(path);sources[path]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest());return raw
 literals=Closure(read('data/system/select/script/story_select_action.nut')).functions[0][1]
 names=[v.decode('ascii')for v in literals[literals.index(b'story_list_base')+1:literals.index(b'slave_list')]]
 for name in names:
  path='data/story/stage_list/'+name+'.csv';rows=stage_rows(read(path));column=rows[0].index(b'stage');stages=[int(r[column])for r in rows[2:]if r[0]]
  # battle_story main/Restart_Stage concatenate story.stage+1. The CSV's
  # stage column selects dialogue and may repeat(e.g.Reimu rows3/4 use3).
  ordinals=list(range(1,len(stages)+1))
  routes.append(dict(name=name,dialogue_stages=stages,battle_ordinals=ordinals))
  for stage in ordinals:
   for suffix in ['','_od']:
    path=f'data/story/spell_list/{name}_stage_{stage}{suffix}.csv'
    if path in mapping:continue
    try:raw=read(path)
    except KeyError:
     absent.append(path);continue
    decoded=stage_rows(raw);content=zlib.decompress(raw[13:]);stored=f'native-story-spells-{len(mapping)}.bin'
    mapping[path]='/'+stored;files[stored]=content
    sources[path].update(file=stored,decoded_sha256=hashlib.sha256(content).hexdigest(),data_rows=sum(bool(r[0])for r in decoded[2:]))
 files['native-story-spell-tables.nut']=('return '+expression(mapping)+';').encode('ascii')
 files['story_scene_host.nut']=(ROOT/'src/story_scene_host.nut').read_bytes()
 a.output.mkdir();replaced=set(files)|{'manifest.json','story-spell-tables.json'}
 for source in a.base.iterdir():
  if not source.is_file()or source.name in replaced:continue
  if source.name in ['system.dat','score.dat','config.ini']:shutil.copyfile(source,a.output/source.name)
  else:os.link(source,a.output/source.name)
 for n,raw in files.items():(a.output/n).write_bytes(raw);manifest[n]=hashlib.sha256(raw).hexdigest()
 (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf8')
 report=dict(passed=True,scope=__doc__,base=str(a.base),base_manifest_sha256=sha(a.base/'manifest.json'),manifest_sha256=sha(a.output/'manifest.json'),sources=sources,routes=routes,prepared_tables=len(mapping),absent_original_paths=absent,filename_rule='story.stage+1 ordinal;stage_list stagecolumn belongs todialogue',
  added_bytes=sum(len(v)for v in files.values()),all_decode_bytes_preserved=True,preparer_sha256=sha(Path(__file__)),runtime_host_sha256=manifest['story_scene_host.nut'],no_outcome_changes=True,natural_full_routes_accepted=False)
 (a.output/'story-spell-tables.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps(dict(passed=True,routes=len(routes),tables=len(mapping),absent=len(absent),added_bytes=report['added_bytes'])))
if __name__=='__main__':raise SystemExit(main())
