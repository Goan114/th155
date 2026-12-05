"""Add byte-preserved retail practice UI resources to a fresh native package.

This installs only the page, PAT, texture and strings. A real practice scene
must supply battle restart, apply, macro and device assignment interfaces.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import struct
import zlib

from actor_sprites import GameResources, bitmap, image_url
from closure import Closure
from native_visuals import maximum_atlas, write_visuals
from prepare_native_music_room import extend
from talk_resources import ROOT, expression


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def mutable(relative):
    return (relative.name.lower() in {'system.dat', 'score.dat', 'config.ini'}
            or any(part.lower() in {'replay', 'save', 'logs'} for part in relative.parts)
            or relative.suffix.lower() in {'.rep', '.rpy', '.log'})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game', type=Path)
    parser.add_argument('base', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    game, base, output = (p.resolve() for p in (args.game, args.base, args.output))
    if output.exists():
        raise ValueError('output must be a fresh directory')
    if not output.is_relative_to(ROOT.resolve()):
        raise ValueError('output must remain inside this independent worktree')
    if output.is_relative_to(base) or output.is_relative_to(game):
        raise ValueError('output must not be inside the base package or original install')
    version = json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files']
    for name in ['th155.exe', 'th155.pak', 'th155b.pak']:
        if sha(game/name) != version[name]['sha256']:
            raise ValueError('retail version differs: '+name)
    manifest = json.loads((base/'manifest.json').read_text('utf8'))
    for name, digest in manifest.items():
        relative = Path(name)
        if relative.is_absolute() or '..' in relative.parts:
            raise ValueError('unsafe manifest path: '+name)
        if sha(base/relative) != digest:
            raise ValueError('base manifest differs: '+name)
    sources = {}
    resources = GameResources(game)

    def read(path):
        raw = resources.read(path)
        sources[path] = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        return raw

    scripts, files = {}, {}
    for stem in ['practice', 'practice_animation']:
        path = 'data/system/practice/'+stem+'.nut'
        name = '/practice-ui-'+stem+'.bin'
        raw = read(path)
        Closure(raw)  # Reject a changed serialization before preparing assets.
        files[name[1:]] = raw
        scripts[path] = name
    for stem in ['practice', 'vs']:
        path = 'data/script/scene/'+stem+'.nut'
        name = '/practice-ui-scene-'+stem+'.bin'
        raw = read(path)
        Closure(raw)
        files[name[1:]] = raw
        scripts[path] = name
    path = 'data/system/practice/practice.pat'
    pattern = json.loads(read(path).decode('cp932'))
    files['practice-ui-pattern.nut'] = ('return '+expression(pattern)+';').encode('ascii')
    files['talk-animation-files.nut'] = extend((base/'talk-animation-files.nut').read_bytes(),
        ('data['+expression(path)+'] <- "/practice-ui-pattern.nut";').encode('ascii'))
    files['practice_ui_host.nut'] = (ROOT/'src/practice_ui_host.nut').read_bytes()
    files['session_host.nut'] = (ROOT/'src/session_host.nut').read_bytes()

    atlases = []
    for candidate in base.glob('*.bin'):
        with candidate.open('rb') as stream:
            if stream.read(8) == b'TH155V02':
                try:
                    atlases.append(maximum_atlas(candidate))
                except ValueError as error:
                    # Supplemental effect-only banks can have no images.
                    if str(error) != 'max() arg is an empty sequence':
                        raise
    if not atlases:
        raise ValueError('base has no native visual banks')
    atlas = max(atlases)+1
    texture_paths = {'data/system/practice/practice_part000.png'}
    for take in pattern['take']:
        for layer in take['layer']:
            for element in layer['element']:
                if 'name' in element:
                    texture_paths.add(str(PurePosixPath(path).parent/element['name']))
    images, textures = [], {}
    for texture_path in sorted(texture_paths):
        image = bitmap(read(texture_path), None)
        textures[texture_path] = [atlas, len(images), *image.size]
        images.append(image_url(image))
    csv_path = 'data/system/practice/item.csv'
    raw = read(csv_path)
    if raw[:5] != b'TFCS\0' or len(raw) < 13:
        raise ValueError('practice item strings are not a TFCS table')
    packed, size = struct.unpack_from('<II', raw, 5)
    table = zlib.decompress(raw[13:])
    if len(raw) != packed+13 or len(table) != size:
        raise ValueError('practice string table size differs')
    files['practice-ui-item.bin'] = table
    statements = ''.join('data.scripts['+expression(k)+'] <- '+expression(v)+';\n'
                         for k, v in scripts.items())
    statements += ''.join('data.textures['+expression(k)+'] <- '+expression(v)+';\n'
                          for k, v in textures.items())
    statements += 'data.csv['+expression(csv_path)+'] <- "/practice-ui-item.bin";'
    files['menu-files.nut'] = extend((base/'menu-files.nut').read_bytes(), statements.encode('ascii'))

    # Never write through a shared link. Every replacement is excluded from
    # cloning; unmanifested runtime state is copied rather than linked.
    replaced = set(files)|{'manifest.json', 'visuals.json', 'practice-ui.json', 'practice-ui.bin'}
    output.mkdir(parents=True)
    linked, copied = [], []
    for source in base.rglob('*'):
        if not source.is_file():
            continue
        relative = source.relative_to(base)
        name = relative.as_posix()
        if name in replaced:
            continue
        target = output/relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if name in manifest and not mutable(relative):
            os.link(source, target)
            linked.append(name)
        else:
            shutil.copyfile(source, target)
            copied.append(name)
    visual = write_visuals([dict(images=images)], dict(textures=[], meshes=[]),
                           output/'practice-ui.bin', supplemental=True, first_atlas=atlas)
    for name, raw in files.items():
        with (output/name).open('xb') as stream:
            stream.write(raw)
        manifest[name] = hashlib.sha256(raw).hexdigest()
    manifest['practice-ui.bin'] = sha(output/'practice-ui.bin')
    graphics = json.loads((base/'visuals.json').read_text('utf8'))
    graphics['practice_ui'] = visual
    (output/'visuals.json').write_text(json.dumps(graphics, indent=2)+'\n', 'utf8')
    if 'visuals.json' in manifest:
        manifest['visuals.json'] = sha(output/'visuals.json')
    (output/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n', 'utf8')
    report = dict(sources=sources, visuals=visual, pattern_takes=len(pattern['take']),
                  original_versions={n:version[n] for n in ['th155.exe','th155.pak','th155b.pak']},
                  base_manifest_sha256=sha(base/'manifest.json'),
                  manifest_sha256=sha(output/'manifest.json'),
                  shared_immutable_files=len(linked), copied_private_files=copied,
                  installation="After config_host, call dofile('/practice_ui_host.nut')(); load practice-ui.bin as a renderer visual supplement.",
                  boundary='No practice scene or battle restart/apply/macro/device APIs are fabricated; page installation is not full practice-mode or pixel acceptance.')
    (output/'practice-ui.json').write_text(json.dumps(report, indent=2)+'\n', 'utf8')
    print('Prepared original practice page,24 PAT takes,texture and strings; battle boundary remains explicit')


if __name__ == '__main__':
    main()
