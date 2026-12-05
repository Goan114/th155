"""Prepare original class construction and PAT data for the complete roster.

Large visual/audio resources are shared. This adds class definitions and actor
animation metadata; it does not claim actor simulation or STORY battle support.
"""
import argparse
import hashlib
import json
import os
import struct
import zlib
from pathlib import Path
from actor_sprites import GameResources,bitmap,image_url
from closure import Closure
from extract_closure import extract
from pat_timing import Reader
from talk_resources import ROOT,expression
from pak_index import path_id


def arrays(value):
    if isinstance(value,(list,tuple)):return [arrays(v) for v in value]
    if isinstance(value,dict):return {k:arrays(v) for k,v in value.items()}
    return value


def prepare(resources,atlas):
    files={};scripts={};sources={};pattern_files={};palette_files={};hud_patterns={};textures={};images=[];missing_script_literals=set()
    def read(path):
        raw=resources.read(path);sources[path]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest());return raw
    def script(path,required=True):
        if path in scripts:return
        if path_id(path.encode('cp932'))not in resources.files:
            if required:raise ValueError('missing required original script: '+path)
            # A literal can belong to an unused/debug branch. Preserve the
            # original absence;never manufacture a closure for that filename.
            missing_script_literals.add(path);return
        raw=read(path);name='/actor-definition-'+str(len(scripts))+'.bin';scripts[path]=name;files[name]=raw
        # Literal CompileFile dependencies remain original closures. Dynamically
        # assembled character filenames are enumerated below.
        for _,literals,_ in Closure(raw).functions:
            for v in literals:
                if isinstance(v,bytes) and v.startswith(b'data/') and v.endswith(b'.nut'):
                    script(v.decode('ascii'),required=False)
    script('data/actor/class.nut')
    initializer=read('data/actor/initialize.nut');actor=read('data/script/actor.nut')
    files['/actor-module.bin']=actor
    files['/actor-initialize.bin']=initializer
    input_script=read('data/script/input.nut');input_methods={}
    files['/player-input-module.bin']=input_script
    for name in ['CreatePlayerInputDevice','CreatePlayerInputDeviceLocal','CreatePlayerInputDevicePractice2P','SetDeviceAssign','SetDeviceAssignPractice2P','ClearDeviceAssign']:
        filename='/player-input-'+name+'.bin';files[filename]=extract(input_script,name);input_methods[name]=filename
    files['/player_input_host.nut']=(ROOT/'src/player_input_host.nut').read_bytes()
    methods={}
    for name in ['Initialize','SetGroup','CreatePlayer','ClonePlayer','ResetPlayer','ReleasePlayer','DefinePlayerClass','InitializeStoryEffect']:
        filename='/actor-api-'+name+'.bin';files[filename]=extract(actor,name);methods[name]=filename
    for name in ['PlayerClassDef','ShotClassDef','CollisionObjectClassDef','PlayerEffectClassDef']:
        filename='/actor-api-'+name+'.bin';files[filename]=extract(initializer,name);methods[name]=filename
        for _,literals,_ in Closure(files[filename]).functions:
            for v in literals:
                if isinstance(v,bytes) and v.startswith(b'data/') and v.endswith(b'.nut'):script(v.decode('ascii'))
    common=['actor_check','actor_collision','actor_create','actor_function','actor_game','actor_input','actor_member','actor_screen','actor_team','actor_update','class_other','input_command']
    for name in common:script('data/actor/script/'+name+'.nut')
    for path in ['data/actor/effect.nut','data/actor/object_common.nut']+['data/actor/script/'+n+'.nut' for n in ['effect_member','effect_update','effect_function']]:script(path)
    script('data/script/scene/story.nut');script('data/script/scene/practice.nut');script('data/script/battle/battle.nut')
    script('data/script/background/bg01.nut')
    names=Closure(read('data/script/name.nut')).functions[0][1]
    characters=[name.decode('ascii')for name in names[1:names.index(b'character_name_b')]]
    available_variants={}
    for character in characters:
        available_variants[character]=[]
        for suffix in ['_init','_com','_boss_init','_common','_practice_init','_tutorial_init']:
            path='data/actor/'+character+suffix+'.nut'
            if path_id(path.encode('ascii'))in resources.files:
                script(path);available_variants[character].append(suffix)
            elif suffix in ['_init','_com']:raise ValueError('missing original character script: '+path)
        # Resolve every existing three-digit palette,including selected player
        # colors and boss colors,instead of assuming only0/100 are requested.
        for color in range(1000):
            path='data/actor/'+character+'/palette'+str(color).zfill(3)+'.bmp'
            if path_id(path.encode('ascii'))not in resources.files:continue
            name='actor-palette-'+str(len(palette_files))+'.bin';palette_files[path]=name;files['/'+name]=read(path)
    # Keep established pattern aliases stable while extending the roster.
    patterns=['reimu','marisa','kasen','koishi','common','effect']
    patterns.extend(name for name in characters if name not in patterns)
    for character in patterns:
        path='data/actor/'+character+'/'+character+'.pat';raw=read(path);Reader(raw).parse()
        name='actor-pattern-'+str(len(pattern_files))+'.bin';pattern_files[path]=name;files['/'+name]=raw
    for name,bank in [('gauge',2),('gauge_sp',3),('combo',6)]:
        path='data/actor/status/'+name+'.pat';stock=Reader(read(path)).parse()
        hud_patterns[path]=dict(atlas=bank,motions={motion:[dict(loop=t.loop,durations=[k.duration for k in t.keys],points=[list(k.points) for k in t.keys])for t in takes]for motion,takes in stock.items()})
    for stem in ['spell_back_1p','spell_back_2p','spell_back_lw']:
        path='data/actor/common_texture/'+stem+'.png';image=bitmap(read(path),None)
        textures[path]=[atlas,len(images),*image.size];images.append(image_url(image))
    # The first supported STORY stage uses this dynamically assembled path.
    # Keep its decoded TFCS cells byte-for-byte,including CP932 text and case.
    csv={};path='data/story/spell_list/reimu_stage_1.csv';raw=read(path)
    packed,size=struct.unpack_from('<II',raw,5);content=zlib.decompress(raw[13:])
    assert raw[:5]==b'TFCS\0' and len(raw)==13+packed and len(content)==size
    csv[path]='/actor-story-spells.bin';files[csv[path]]=content
    data=dict(scripts=scripts,methods=methods,input_methods=input_methods,common_scripts=['data/actor/script/'+n+'.nut' for n in common],pattern_files=pattern_files,palette_files=palette_files,hud_patterns=hud_patterns,textures=textures,csv=csv,characters=characters,available_variants=available_variants,missing_script_literals=sorted(missing_script_literals))
    files['/actor-definitions.nut']=('return '+expression(arrays(data))+';').encode('ascii')
    files['/native-stage-scripts.nut']=b'return {};\n'
    files['/native-extra-actor-scripts.nut']=b'return {scripts={},pattern_files={},palette_files={}};\n'
    files['/native_battle_services.nut']=(ROOT/'src/native_battle_services.nut').read_bytes()
    files['/actor_definition_host.nut']=(ROOT/'src/actor_definition_host.nut').read_bytes()
    files['/story_scene_host.nut']=(ROOT/'src/story_scene_host.nut').read_bytes()
    from prepare_native_dialogue import prepare as prepare_dialogue
    dialogue_files,dialogue_pins=prepare_dialogue(resources)
    files.update({'/'+name:raw for name,raw in dialogue_files.items()});sources.update(dialogue_pins)
    from prepare_native_effect_mask import prepare as prepare_effect_mask
    mask_files,mask_source=prepare_effect_mask(resources)
    files.update({'/'+name:raw for name,raw in mask_files.items()});sources[mask_source['path']]=mask_source
    from prepare_native_story_effects import prepare as prepare_story_effects
    story_effect_files,story_effect_pins=prepare_story_effects(resources)
    files.update({'/'+name:raw for name,raw in story_effect_files.items()});sources.update(story_effect_pins)
    files['/select_host.nut']=(ROOT/'src/select_host.nut').read_bytes()
    for n in ['camera_host.nut','camera_types.nut','battle_world.nut','reimu_volley.nut','recovery_effect.nut','stage3d_host.nut','stage_host.nut','screen_fade.nut','session_host.nut','graphics_visibility.nut','gauge_host.nut','ui_render.nut','font_host.nut','boot_host.nut','effect_camera_host.nut','menu_host.nut','combat_effect_host.nut']:files['/'+n]=(ROOT/'src'/n).read_bytes()
    files['/graphics-ShowActor.bin']=extract(read('data/script/graphics.nut'),'ShowActor')
    files['/stage3d-bg01.bin']=read('data/script/background/bg01.nut')
    from shrine_mesh import scene
    model='data/background/bg01/bg01.msh';raw=read(model)
    identity=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]
    meshes=sorted(scene(raw,root_matrix=identity),key=lambda m:m['name'].encode('cp932'))
    canonical=[-1,0,0,0,0,3.5762786865234375e-7,0.9999999403953552,0,0,-0.9999999403953552,3.5762786865234375e-7,0,0,0,0,1]
    binding=b'TH155M01'+struct.pack('<I16f',len(meshes),*canonical)
    for mesh in meshes:binding+=struct.pack('<16f',*mesh['matrix'])
    files['/stage-models.bin']=binding
    files['/stage3d-data.nut']=('return '+expression(dict(models={model:dict(id=0,mesh_count=len(meshes),sha256=hashlib.sha256(raw).hexdigest())}))+';').encode('ascii')
    return files,sources,[dict(images=images)]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('game',type=Path);p.add_argument('base',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();version=json.loads((ROOT/'evidence/version.json').read_text())['files']
    for n in ['th155.pak','th155b.pak']:
        with (a.game/n).open('rb') as stream:assert hashlib.file_digest(stream,'sha256').hexdigest()==version[n]['sha256']
    manifest=json.loads((a.base/'manifest.json').read_text());assert all(sha(a.base/n)==h for n,h in manifest.items())
    from native_visuals import maximum_atlas,write_visuals
    atlas=1+max(maximum_atlas(a.base/n)for n in ['visuals.bin','stage-simple.bin','select-localized.bin','menu-extra.bin','replay-select.bin','story-select.bin']if (a.base/n).exists())
    resources=GameResources(a.game);files,sources,art=prepare(resources,atlas)
    from audio_resources import prepare as prepare_audio
    names=Closure(resources.read('data/script/name.nut')).functions[0][1]
    characters=[name.decode('ascii')for name in names[1:names.index(b'character_name_b')]]
    audio_files,audio_report=prepare_audio(resources,characters=characters)
    files.update(audio_files);sources.update(audio_report['sources'])
    a.output.mkdir();replaced={n.lstrip('/') for n in files}|{'manifest.json','actor-definitions.json','actor-extra.bin'}
    for source in a.base.iterdir():
        if source.is_file() and source.name not in replaced|{'system.dat','score.dat','config.ini'}:os.link(source,a.output/source.name)
    for n,raw in files.items():
        name=n.lstrip('/');digest=hashlib.sha256(raw).hexdigest()
        if manifest.get(name)==digest:os.link(a.base/name,a.output/name)
        else:(a.output/name).write_bytes(raw)
        manifest[name]=digest
    visual=write_visuals(art,dict(textures=[],meshes=[]),a.output/'actor-extra.bin',supplemental=True,first_atlas=atlas)
    manifest['actor-extra.bin']=sha(a.output/'actor-extra.bin')
    (a.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n','utf-8')
    (a.output/'actor-definitions.json').write_text(json.dumps(dict(sources=sources,visuals=visual,base_manifest_sha256=sha(a.base/'manifest.json'),manifest_sha256=sha(a.output/'manifest.json')),indent=2)+'\n','utf-8')
    print('Prepared original actor definitions:',len(sources),'resources,',sum(len(x) for x in files.values()),'new bytes')


if __name__=='__main__':main()
