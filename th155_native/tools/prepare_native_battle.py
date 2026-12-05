"""Write the calibrated shared battle resources for the native C++ host."""
import argparse
import base64
import hashlib
import json
from pathlib import Path

from build_local_battle import pack


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--graphics',action='store_true',help='also prepare native sprite/model textures and geometry')
    parser.add_argument('--select-menu',action='store_true',help='include the developing character-select component resources')
    parser.add_argument('--parent-select',action='store_true',help='retain the reconstructed selection parent and restart supported VS matches')
    parser.add_argument('--title-menu',action='store_true',help='retain the developing original title beneath the calibrated VS parent')
    parser.add_argument('--audio',action='store_true',help='include original sound script and fixed-team SE PCM for the developing native audio host')
    parser.add_argument('--bgm',action='store_true',help='offline-decode battle/title and music-room BGM with original loop markers;requires FFmpeg during preparation')
    parser.add_argument('--start-title',action='store_true',help='start with the original title/OP and create the first battle only after selection')
    parser.add_argument('--start-loading',action='store_true',help='include the original loading scene before the title/OP')
    args=parser.parse_args()
    if args.start_loading:args.start_title=True
    if args.select_menu and not args.graphics:parser.error('--select-menu requires --graphics')
    if args.parent_select and not args.select_menu:parser.error('--parent-select requires --select-menu')
    if args.title_menu and not args.parent_select:parser.error('--title-menu requires --parent-select')
    if args.audio and not args.parent_select:parser.error('--audio requires --parent-select')
    if args.bgm and not args.audio:parser.error('--bgm requires --audio')
    if args.start_title and not(args.title_menu and args.bgm):parser.error('--start-title requires --title-menu and --bgm')
    files,art,scene=pack(args.game,native_graphics=args.graphics,select_menu=args.select_menu)
    audio_report=None
    if args.audio:
        from audio_resources import prepare
        from actor_sprites import GameResources
        audio_files,audio_report=prepare(GameResources(args.game))
        files.update({name:base64.b64encode(raw).decode('ascii')for name,raw in audio_files.items()})
    music_report=None
    if args.bgm:
        from bgm_resources import prepare as prepare_music
        from audio_resources import table
        resources=GameResources(args.game)
        tracks=table(resources.read('data/bgm/bgm.csv'))
        ids=sorted({101,501,502,503,504,601}|{key for key,row in tracks.items()if row['line']>=0})
        music_files,music_report=prepare_music(resources,ids=ids)
        files.update({name:base64.b64encode(raw).decode('ascii')for name,raw in music_files.items()})
    if args.parent_select:
        settings=base64.b64decode(files['/native-session.nut'])
        files['/native-session.nut']=base64.b64encode(b'local settings=(function(){'+settings+
            b'})();settings.parent_select <- true;return settings;').decode('ascii')
    if args.title_menu:
        settings=base64.b64decode(files['/native-session.nut'])
        files['/native-session.nut']=base64.b64encode(b'local settings=(function(){'+settings+
            b'})();settings.title_parent <- true;return settings;').decode('ascii')
    if args.start_title:
        files['/replay-battle-entry.nut']=files['/battle_host.nut']
        entry=b'dofile(::NativeReplayMode ? "/replay-battle-entry.nut" : "/boot_host.nut");\n'
        files['/battle_host.nut']=base64.b64encode(entry).decode('ascii')
    args.output.mkdir(parents=True,exist_ok=True)
    hashes={}
    for virtual,encoded in files.items():
        name=virtual.removeprefix('/')
        if '/' in name or '\\' in name:
            raise ValueError(f'unexpected battle asset path {virtual}')
        data=base64.b64decode(encoded)
        (args.output/name).write_bytes(data)
        hashes[name]=hashlib.sha256(data).hexdigest()
    if audio_report is not None:(args.output/'audio.json').write_text(json.dumps(audio_report,indent=2)+'\n','utf8')
    if music_report is not None:(args.output/'bgm.json').write_text(json.dumps(music_report,indent=2)+'\n','utf8')
    if args.graphics:
        from native_visuals import write_visuals
        graphics=write_visuals(art,scene,args.output/'visuals.bin')
        if args.start_title:
            from title_boot_resources import prepare as prepare_title_boot
            boot_files,boot_report=prepare_title_boot(GameResources(args.game),args.output/'visuals.bin',loading=args.start_loading)
            for name,raw in boot_files.items():
                (args.output/name[1:]).write_bytes(raw);hashes[name[1:]]=hashlib.sha256(raw).hexdigest()
            (args.output/'boot.json').write_text(json.dumps(boot_report,indent=2)+'\n','utf8')
            graphics.update(sha256=boot_report['visual_sha256'],bytes=boot_report['visual_bytes'],textures=graphics['textures']+boot_report['added_textures'],
                effects_sha256=boot_report['effects_sha256'],point_materials=graphics['point_materials']+boot_report['added_point_materials'])
        (args.output/'visuals.json').write_text(json.dumps(graphics,indent=2)+'\n','utf8')
        print(f"Native graphics: {graphics['textures']} textures, {graphics['sprite_frames']} sprite frames, {graphics['meshes']} meshes, {graphics['bytes']} bytes")
    (args.output/'manifest.json').write_text(json.dumps(hashes,indent=2)+'\n','utf8')
    print(f'{len(hashes)} battle resources written to {args.output}')


if __name__=='__main__':
    main()
