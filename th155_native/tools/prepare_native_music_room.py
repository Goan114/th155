"""Add original music-room resources in a fresh hard-linked native package.

Decode only missing PCM tracks, one at a time. Existing large visuals/PCM are
hard-linked; the original install and the source package are never modified.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path

from actor_sprites import GameResources, bitmap, image_url
from audio_resources import table
from bgm_resources import prepare as prepare_music
from native_visuals import maximum_atlas, write_visuals
from talk_resources import ROOT, expression


def extend(original, statements):
    return b'local data=(function(){'+original+b'})();\n'+statements+b'\nreturn data;\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game', type=Path)
    parser.add_argument('base', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    version = json.loads((ROOT/'evidence/version.json').read_text())['files']
    for name in ['th155.pak', 'th155b.pak']:
        with (args.game/name).open('rb') as stream:
            assert hashlib.file_digest(stream, 'sha256').hexdigest() == version[name]['sha256']
    manifest = json.loads((args.base/'manifest.json').read_text())
    assert all(sha(args.base/name) == digest for name, digest in manifest.items())
    args.output.mkdir()
    replaced = {'manifest.json', 'menu_host.nut', 'menu-files.nut', 'talk-animation-files.nut',
                'music-files.nut', 'visuals.json', 'music-room.json'}
    for source in args.base.iterdir():
        if source.is_file() and source.name not in replaced|{'system.dat', 'score.dat', 'config.ini'}:
            os.link(source, args.output/source.name)
    resources = GameResources(args.game)
    sources = {}

    def read(name):
        raw = resources.read(name)
        sources[name] = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        return raw

    files = {'menu_host.nut': (ROOT/'src/menu_host.nut').read_bytes()}
    scripts = {}
    for stem in ['music_room', 'music_room_animation']:
        path = 'data/system/music_room/'+stem+'.nut'
        filename = '/music-room-'+stem+'.bin'
        files[filename[1:]] = read(path)
        scripts[path] = filename
    path = 'data/system/music_room/music_room.pat'
    files['music-room-pattern.nut'] = ('return '+expression(json.loads(read(path).decode('cp932')))+';').encode('ascii')
    files['talk-animation-files.nut'] = extend((args.base/'talk-animation-files.nut').read_bytes(),
        ('data['+expression(path)+'] <- "/music-room-pattern.nut";').encode('ascii'))
    atlas = 1+max(maximum_atlas(p) for p in args.base.glob('*.bin')
                  if p.name in ['visuals.bin', 'stage-simple.bin', 'select-localized.bin'])
    path = 'data/system/music_room/object.png'
    image = bitmap(read(path), None)
    statements = ''.join('data.scripts['+expression(key)+'] <- '+expression(value)+';\n'
                         for key, value in scripts.items())
    statements += 'data.textures['+expression(path)+'] <- '+expression([atlas, 0, *image.size])+';'
    files['menu-files.nut'] = extend((args.base/'menu-files.nut').read_bytes(), statements.encode('ascii'))
    visual = write_visuals([dict(images=[image_url(image)])], dict(textures=[], meshes=[]), args.output/'menu-extra.bin',
                           supplemental=True, first_atlas=atlas)
    for name, raw in files.items():
        (args.output/name).write_bytes(raw)
        manifest[name] = hashlib.sha256(raw).hexdigest()
    manifest['menu-extra.bin'] = sha(args.output/'menu-extra.bin')
    tracks = table(read('data/bgm/bgm.csv'))
    added = {}
    mapping = ''
    for key, row in tracks.items():
        if row['line'] < 0:
            continue
        name = f'music-{key}.pcm'
        if not (args.output/name).is_file():
            data, report = prepare_music(resources, ids=(key,))
            (args.output/name).write_bytes(data['/'+name])
            manifest[name] = sha(args.output/name)
            added[key] = report['tracks'][key]
            print('Decoded music-room track', key, flush=True)
        mapping += 'data['+expression(row['path'])+'] <- '+expression('/'+name)+';\n'
    (args.output/'music-files.nut').write_bytes(extend((args.base/'music-files.nut').read_bytes(), mapping.encode('ascii')))
    manifest['music-files.nut'] = sha(args.output/'music-files.nut')
    (args.output/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n', 'utf8')
    report = dict(sources=sources, supplemental_visuals=visual, decoded_tracks=added,
                  playable_music_room_tracks=sum(row['line'] >= 0 for row in tracks.values()),
                  base_manifest_sha256=sha(args.base/'manifest.json'),
                  manifest_sha256=sha(args.output/'manifest.json'),
                  limits='Offline decoded PCM is not established bit-identical to the original Vorbis decoder.')
    (args.output/'music-room.json').write_text(json.dumps(report, indent=2)+'\n', 'utf8')
    graphics = json.loads((args.base/'visuals.json').read_text())
    graphics['music_room'] = visual
    (args.output/'visuals.json').write_text(json.dumps(graphics, indent=2)+'\n', 'utf8')
    print('Prepared original music-room scripts,UI and all58 listed tracks')


if __name__ == '__main__':
    main()
