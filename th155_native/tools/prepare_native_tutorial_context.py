"""Add original tutorial scene/Pause resources to a fresh private UI package."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil

from actor_sprites import GameResources
from audio_resources import table
from bgm_resources import prepare as prepare_music
from closure import Closure
from pak_index import path_id
from prepare_native_music_room import extend
from prepare_native_practice_ui import mutable,sha
from talk_resources import ROOT,expression


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['game','base','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();game,base,out=(v.resolve()for v in [a.game,a.base,a.output])
    if out.exists()or not out.is_relative_to(ROOT.resolve())or out.is_relative_to(base)or out.is_relative_to(game):
        raise ValueError('fresh independent output outside base/original required')
    version=json.loads((ROOT/'evidence/version.json').read_bytes())['files']
    for n in ['th155.exe','th155.pak','th155b.pak']:
        if sha(game/n)!=version[n]['sha256']:raise ValueError('original tuple differs: '+n)
    manifest=json.loads((base/'manifest.json').read_bytes())
    for n,h in manifest.items():
        r=Path(n)
        if r.is_absolute()or '..'in r.parts or sha(base/r)!=h:raise ValueError('base manifest differs: '+n)
    if not all(n in manifest for n in ['tutorial_ui_host.nut','actor-definitions.nut','native_battle_services.nut']):
        raise ValueError('base lacks the verified UI and actor/world services')
    resources=GameResources(game);sources={};files={}
    for path,name in [('data/script/scene/tutorial.nut','tutorial-context-scene.bin'),('data/script/battle/battle_tutorial.nut','tutorial-context-battle.bin')]:
        raw=resources.read(path);Closure(raw);files[name]=raw
        sources[path]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    absent='data/actor/reimu_tutorial_init.nut';identifier=path_id(absent.encode('ascii'))
    if identifier in resources.files:raise ValueError('optional tutorial init is no longer absent')
    statement='data.scripts['+expression('data/script/battle/battle_tutorial.nut')+'] <- "/tutorial-context-battle.bin";'
    files['actor-definitions.nut']=extend((base/'actor-definitions.nut').read_bytes(),statement.encode('ascii'))
    # 801 is hidden from the music-room list but the original tutorial scene
    # preloads it. Prepare its real PCM instead of suppressing that request.
    rows=table(resources.read('data/bgm/bgm.csv'));track=rows[801]['path'];music_name='music-801.pcm'
    ogg_sha=hashlib.sha256(resources.read(track)).hexdigest()
    if music_name in manifest:
        if (base/'tutorial-context.json').exists():
            prior=json.loads((base/'tutorial-context.json').read_bytes())['tutorial_music']
            if prior['tracks']['801']['ogg_sha256']!=ogg_sha:raise ValueError('shared tutorial music source differs')
            music=prior
        else:
            # Mainline already prepared every BGM dependency. Reuse its pinned
            # PCM rather than decoding/copying an identical tutorial track.
            prior=json.loads((base/'music-dependencies.json').read_bytes())
            row=next(r for r in prior['tracks']if r['id']==801)
            if row['ogg_sha256']!=ogg_sha or row['sha256']!=sha(base/music_name):raise ValueError('shared tutorial PCM differs')
            music=dict(tracks={'801':row},reused_mainline_BGM=True)
    else:
        decoded,music=prepare_music(resources,ids=(801,));files[music_name]=decoded['/'+music_name]
    statement='data['+expression(track)+'] <- "/music-801.pcm";'
    files['music-files.nut']=extend((base/'music-files.nut').read_bytes(),statement.encode('ascii'))
    for n in ['tutorial_context_host.nut','session_host.nut']:files[n]=(ROOT/'src'/n).read_bytes()
    out.mkdir(parents=True);shared=0;private=[]
    replaced=set(files)|{'manifest.json','tutorial-context.json'}
    for source in base.rglob('*'):
        if not source.is_file():continue
        r=source.relative_to(base);n=r.as_posix()
        if n in replaced:continue
        target=out/r;target.parent.mkdir(parents=True,exist_ok=True)
        is_private=mutable(r)or any(x.lower()=='macro'for x in r.parts)or r.suffix.lower()=='.mcr' or n not in manifest
        if is_private:shutil.copyfile(source,target);private.append(n)
        else:os.link(source,target);shared+=1
    for n,raw in files.items():
        with(out/n).open('xb')as f:f.write(raw)
        manifest[n]=hashlib.sha256(raw).hexdigest()
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf8')
    report=dict(sources=sources,original_versions={n:version[n]['sha256']for n in ['th155.exe','th155.pak','th155b.pak']},
        base_manifest_sha256=sha(base/'manifest.json'),manifest_sha256=sha(out/'manifest.json'),shared_immutable_files=shared,
        copied_private_files=private,source_installer_sha256=sha(ROOT/'src/tutorial_context_host.nut'),
        tutorial_music=music,
        absent_optional_resource=dict(path=absent,id=f'{identifier:08x}',absent_from_both_effective_PAK_indexes=True,
            behavior='return false only for this absent path; inferred from the pinned retail CompileFile file-open-failure branch, not original runtime-tested'),
        scope='Original four-Reimu scene creation and original tutorial Pause only; no actions,HUD,background or battle Update implementation; retained branch invocation is not a public title item.',
        game_started=False,original_runtime_reference=False,pixels_accepted=False)
    (out/'tutorial-context.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
    print(json.dumps(dict(manifest_sha256=report['manifest_sha256'],shared_immutable_files=shared)))


if __name__=='__main__':main()
