"""Add existing dynamic actor script variants without replacing prepared assets."""
import argparse,hashlib,json,os,shutil,sys
from pathlib import Path,PurePosixPath
sys.path.insert(0,str(Path(__file__).resolve().parent))
from actor_sprites import GameResources,texture_list
from closure import Closure
from pak_index import path_id
from talk_resources import expression
from pat_timing import Reader
from prepare_native_dialogue import stage_rows
import struct

ROOT=Path(__file__).resolve().parents[1]
def sha(p):
    with p.open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['game','base','output']:parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();manifest=json.loads((args.base/'manifest.json').read_text('utf8'))
    version=json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files']
    for n in ['th155.exe','th155.pak','th155b.pak']:assert sha(args.game/n)==version[n]['sha256']
    for n,h in manifest.items():assert sha(args.base/n)==h,n
    resources=GameResources(args.game);known=json.loads((args.base/'actor-definitions.json').read_text('utf8'))['sources']
    mapping={};patterns={};palettes={};sources={};files={};absent=[]
    previous=args.base/'actor-script-extensions.json'
    if previous.exists():
        old=json.loads(previous.read_text('utf8'));mapping.update(old['scripts']);sources.update(old['sources']);patterns.update(old.get('pattern_files',{}));palettes.update(old.get('palette_files',{}))
    def script(path):
        if path in known or path in mapping:return
        if path_id(path.encode('cp932'))not in resources.files:absent.append(path);return
        raw=resources.read(path);digest=hashlib.sha256(raw).hexdigest();name='actor-extra-script-'+digest+'.bin'
        files[name]=raw;mapping[path]='/'+name;sources[path]=dict(bytes=len(raw),sha256=digest)
        for _,literals,_ in Closure(raw).functions:
            for v in literals:
                if isinstance(v,bytes)and v.startswith(b'data/')and v.endswith(b'.nut'):script(v.decode('cp932'))
    names=Closure(resources.read('data/script/name.nut')).functions[0][1]
    script('data/script/scene/practice.nut')
    for name in names[1:names.index(b'character_name_b')]:
        for suffix in ['_common','_practice_init','_tutorial_init']:script('data/actor/'+name.decode('ascii')+suffix+'.nut')
    # STORY can instantiate a complete boss slave that is not in the19-player
    # roster(Shion). Derive these actual names from every original stage row.
    selector=Closure(resources.read('data/system/select/script/story_select_action.nut')).functions[0][1]
    story_names=selector[selector.index(b'story_list_base')+1:selector.index(b'slave_list')];story_actors=set()
    for name in story_names:
        rows=stage_rows(resources.read('data/story/stage_list/'+name.decode('ascii')+'.csv'))
        columns=[rows[0].index(k)for k in [b'master_1p',b'slave_1p',b'master_2p',b'slave_2p']]
        story_actors.update(row[i].decode('ascii')for row in rows[2:]if row[0]for i in columns if row[i])
    for name in sorted(story_actors):
        for suffix in ['_init','_com','_boss_init']:script('data/actor/'+name+suffix+'.nut')
    # Some actors append an option PAT at runtime (Jyoon's Shion companion).
    # Discover literal PAT paths across actual loaded closures,without changing
    # who is selected or manufacturing missing resources.
    pattern_paths=set()
    pattern_paths.update('data/actor/'+name+'/'+name+'.pat'for name in story_actors)
    for path in list(known)+list(mapping):
        if not path.endswith('.nut'):continue
        raw=resources.read(path)
        for _,literals,_ in Closure(raw).functions:
            pattern_paths.update(v.decode('cp932')for v in literals if isinstance(v,bytes)and v.startswith(b'data/actor/')and v.endswith(b'.pat'))
    for path in sorted(pattern_paths):
        if path in known or path in patterns:continue
        if path_id(path.encode('cp932'))not in resources.files:absent.append(path);continue
        raw=resources.read(path);Reader(raw).parse();digest=hashlib.sha256(raw).hexdigest()
        name='actor-pattern-extra-'+digest+'.bin';files[name]=raw;patterns[path]=name;sources[path]=dict(bytes=len(raw),sha256=digest)
        table=bytearray(b'TH155A01'+struct.pack('<II',1,len(texture_list(Reader(raw)))))
        for kind,image,clip in texture_list(Reader(raw)):
            assert kind in [0,1,128]
            original=image if kind==128 else str(PurePosixPath(path).parent/image)
            if original not in sources:
                payload=resources.read(original);h=hashlib.sha256(payload).hexdigest();stored='actor-image-'+h+'.bin'
                if manifest.get(stored)!=h:files[stored]=payload
                sources[original]=dict(bytes=len(payload),sha256=h,file=stored)
            encoded=sources[original]['file'].encode('ascii');table+=struct.pack('<I',len(encoded))+encoded
        files[name+'.textures']=bytes(table)
        folder=str(PurePosixPath(path).parent)
        for color in range(1000):
            for digits in [2,3]:
                original=folder+'/palette'+str(color).zfill(digits)+'.bmp'
                if original in palettes or path_id(original.encode('cp932'))not in resources.files:continue
                payload=resources.read(original);h=hashlib.sha256(payload).hexdigest();stored='actor-extra-palette-'+h+'.bin'
                files[stored]=payload;palettes[original]=stored;sources[original]=dict(bytes=len(payload),sha256=h)
    # Retail4af160..4af17d passes a null palette after an optional palette
    # read fails. Record source-proven default STORY color absences only;
    # unprepared existing palettes must not be silently treated as absent.
    optional_palette_absences=[]
    for path in patterns:
        for color in [0,100]:
            original=str(PurePosixPath(path).parent)+f'/palette{color:03}.bmp'
            if path_id(original.encode('cp932'))not in resources.files:optional_palette_absences.append(original)
    files['native-extra-actor-scripts.nut']=('return '+expression(dict(scripts=mapping,pattern_files=patterns,palette_files=palettes,optional_palette_absences=sorted(set(optional_palette_absences))))+';\n').encode('ascii')
    files['actor_definition_host.nut']=(ROOT/'src/actor_definition_host.nut').read_bytes()
    report=dict(scripts=mapping,pattern_files=patterns,palette_files=palettes,sources=sources,story_actor_names=sorted(story_actors),optional_palette_absences=sorted(set(optional_palette_absences)),absent_original_variants=sorted(set(absent)),base_manifest_sha256=sha(args.base/'manifest.json'),original_closure_bytes_preserved=True)
    files['actor-script-extensions.json']=(json.dumps(report,ensure_ascii=False,indent=2)+'\n').encode('utf8')
    args.output.mkdir();mutable={'system.dat','score.dat','config.ini'};replaced=set(files)|{'manifest.json'}
    for p in args.base.iterdir():
        if not p.is_file()or p.name in replaced:continue
        if p.name in mutable:shutil.copyfile(p,args.output/p.name)
        else:os.link(p,args.output/p.name)
    for n,raw in files.items():(args.output/n).write_bytes(raw);manifest[n]=hashlib.sha256(raw).hexdigest()
    (args.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf8')
    print(json.dumps(dict(prepared_scripts=len(mapping),extra_patterns=len(patterns),extra_palettes=len(palettes),absent_original_variants=len(set(absent)),manifest_sha256=sha(args.output/'manifest.json'))))

if __name__=='__main__':main()
