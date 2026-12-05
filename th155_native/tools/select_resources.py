"""Prepare original character-select scripts, PATs and portraits for the native host."""
import argparse
import hashlib
import json
import struct
import zlib
from pathlib import Path, PurePosixPath

from actor_sprites import GameResources, bitmap, image_url, sprite_layers
from extract_closure import extract
from closure import Closure
from pat_timing import Reader
from talk_resources import expression

PATTERNS = (
    'data/system/select/character_select_en.pat',
    'data/system/select/character_select2.pat',
    'data/system/select/name/name_en.pat',
    'data/system/select/stage_name/stage_name_en.pat',
    'data/system/select/stage_pic/stage_pic.pat',
)
ANIMATIONS = ('animation_name', 'animation_name_slave', 'animation_handle',
              'animation_master', 'animation_slave', 'animation_spell',
              'animation_color', 'animation_item', 'animation_center',
              'animation_stage_center', 'animation_stage_name', 'animation_bgm')


def prepare(resources, first_atlas):
    files, art, scripts, patterns, textures, sources, tables = {}, [], {}, {}, {}, {}, {}

    def read(path):
        data = resources.read(path)
        sources[path] = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        return data

    paths = ['data/script/name.nut', 'data/script/savedata.nut', 'data/script/version.nut',
             'data/system/select/script/character_select_action.nut',
             'data/system/select/script/character_select_animation.nut']
    paths += ['data/system/select/script/' + name + '.nut' for name in ANIMATIONS]
    for index, path in enumerate(paths):
        filename = '/select-script-' + str(index) + '.bin'
        files[filename] = read(path)
        scripts[path] = filename
    files['/select-version.bin'] = extract(resources.read('data/script/version.nut'), 'GetVersion')
    literals = Closure(resources.read('data/script/name.nut')).functions[0][1]
    names = [name.decode('ascii') for name in literals[1:literals.index(b'character_name_b')]]
    for path in PATTERNS:
        raw = read(path)
        motions = Reader(raw).parse()
        atlas = first_atlas + len(art)
        art.append(sprite_layers(resources, PurePosixPath(path).parent, raw,
                                 motions, [None], native=True))
        patterns[path] = dict(atlas=atlas, motions={motion: [
            dict(loop=take.loop, durations=[key.duration for key in take.keys],
                 points=[list(key.points) for key in take.keys])
            for take in takes] for motion, takes in motions.items()})

    path = 'data/system/select/pic/pic.pat'
    portraits = json.loads(read(path).decode('cp932'))
    files['/select-portraits.nut'] = ('return ' + expression(portraits) + ';').encode('ascii')
    atlas = first_atlas + len(art)
    images = []
    def add_texture(path):
        if path not in textures:
            image = bitmap(read(path), None)
            textures[path] = [atlas, len(images), *image.size]
            images.append(image_url(image))

    for take in portraits['take']:
        for layer in take['layer']:
            for element in layer['element']:
                path = str(PurePosixPath('data/system/select/pic') / element['name'])
                add_texture(path)
    for index, name in enumerate(names):
        path = 'data/spell/' + name + '.csv'
        raw = read(path)
        packed, size = struct.unpack_from('<II', raw, 5)
        content = zlib.decompress(raw[13:])
        if raw[:5] != b'TFCS\0' or len(raw) != packed + 13 or len(content) != size:
            raise ValueError('invalid original spell CSV')
        filename = '/select-spell-' + str(index) + '.bin'
        files[filename] = content
        tables[path] = filename
        for card in range(3):
            add_texture('data/spell/' + name + '_' + str(card) + '.png')
        for role in ['master', 'slave']:
            add_texture('data/system/select/color_' + role + '/' + name + '.png')
    path = 'data/bgm/bgm.csv'
    raw = read(path)
    content = zlib.decompress(raw[13:])
    if raw[:5] != b'TFCS\0' or len(content) != struct.unpack_from('<I', raw, 9)[0]:
        raise ValueError('invalid original BGM CSV')
    files['/select-bgm.bin'] = content
    tables[path] = '/select-bgm.bin'
    for index, suffix in enumerate(['', '_en']):
        path = 'data/system/select/name/handle_name' + suffix + '.csv'
        raw = read(path)
        content = zlib.decompress(raw[13:])
        if raw[:5] != b'TFCS\0' or len(content) != struct.unpack_from('<I', raw, 9)[0]:
            raise ValueError('invalid original duo-name CSV')
        filename = '/select-duo-' + str(index) + '.bin'
        files[filename] = content
        tables[path] = filename
    # Retain retail's inset UV rectangle. Decode with the reference Mesa BC1
    # palette so Windows hardware cannot substitute a different BC1 palette.
    path='data/background/min/01.dds';raw=read(path)
    height,width=struct.unpack_from('<II',raw,12)
    if raw[:4]!=b'DDS 'or raw[84:88]!=b'DXT1':raise ValueError('unexpected shrine minimum background DDS')
    textures[path]=[atlas,len(images),width,height]
    from eft_info import bc1_image
    images.append(image_url(bc1_image(raw,mesa=True)))
    files['/bg-min.bin']=read('data/script/background/bg_min.nut')
    files['/stage_host.nut']=(Path(__file__).resolve().parents[1]/'src/stage_host.nut').read_bytes()
    art.append(dict(images=images))
    data = dict(scripts=scripts, patterns=patterns, textures=textures, csv=tables,
                portraits='data/system/select/pic/pic.pat',
                # This name is requested by the retail script but is absent
                # from the effective archive index. Preserve the failed Load;
                # do not manufacture an unrelated pattern under this name.
                absent_patterns=['data/system/select/bgm_name/bgm_name.pat'])
    try:
        resources.read(data['absent_patterns'][0])
    except KeyError:
        pass
    else:
        raise ValueError('retail BGM-name archive assumption changed')
    files['/select-data.nut'] = ('return ' + expression(data) + ';').encode('ascii')
    from story_select_resources import prepare as prepare_story
    story_files,story_art,story_sources=prepare_story(resources,first_atlas+len(art))
    files.update(story_files);art.extend(story_art);sources.update(story_sources)
    return files, art, sources


def localized(resources,first_atlas):
    """Japanese selector PATs appended after existing native visual atlases."""
    patterns={};art=[];sources={}
    for path in ['data/system/select/character_select.pat',
                 'data/system/select/name/name.pat',
                 'data/system/select/stage_name/stage_name.pat']:
        raw=resources.read(path);sources[path]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
        motions=Reader(raw).parse();atlas=first_atlas+len(art)
        art.append(sprite_layers(resources,PurePosixPath(path).parent,raw,motions,[None],native=True))
        patterns[path]=dict(atlas=atlas,motions={motion:[
            dict(loop=take.loop,durations=[key.duration for key in take.keys],
                 points=[list(key.points)for key in take.keys])for take in takes]
            for motion,takes in motions.items()})
    return {'/select-localized.nut':('return '+expression(patterns)+';').encode('ascii')},art,sources


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--first-atlas', type=int, default=34)
    args = parser.parse_args()
    resources=GameResources(args.game)
    files, art, sources = prepare(resources, args.first_atlas)
    local_files,local_art,local_sources=localized(resources,args.first_atlas+len(art))
    files.update(local_files);art.extend(local_art);sources.update(local_sources)
    args.output.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (args.output / name.lstrip('/')).write_bytes(data)
    summary = dict(sources=sources, prepared_files={name.lstrip('/'):
                   hashlib.sha256(data).hexdigest() for name, data in files.items()},
                   visual_atlases=len(art), textures=sum(len(a['images']) for a in art),
                   scope='Resource preparation only; not native menu execution or framebuffer acceptance.')
    (args.output / 'select-resources.json').write_text(json.dumps(summary, indent=2) + '\n', 'utf8')
    print('Prepared', len(files), 'select files and', summary['textures'], 'texture slots')


if __name__ == '__main__':
    main()
