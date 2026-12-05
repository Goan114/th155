"""Append original replay-browser scripts and sprite to a fresh native package."""
import argparse
import hashlib
import json
import os
from pathlib import Path

from actor_sprites import GameResources, bitmap, image_url
from native_visuals import maximum_atlas, write_visuals
from prepare_native_music_room import extend
from talk_resources import ROOT, expression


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
    files = {name: (ROOT/'src'/name).read_bytes() for name in
             ['menu_host.nut', 'replay_host.nut', 'session_host.nut', 'round_host.nut']}
    replaced = set(files)|{'manifest.json', 'menu-files.nut', 'visuals.json'}
    args.output.mkdir()
    for source in args.base.iterdir():
        if source.is_file() and source.name not in replaced|{'system.dat', 'score.dat', 'config.ini'}:
            os.link(source, args.output/source.name)
    resources = GameResources(args.game)
    sources, scripts = {}, {}

    def read(path):
        data = resources.read(path)
        sources[path] = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        return data

    for stem in ['replay_select', 'replay_select_view']:
        path = 'data/system/replay_select/'+stem+'.nut'
        name = '/browser-'+stem+'.bin'
        scripts[path] = name
        files[name[1:]] = read(path)
    atlas = 1+max(maximum_atlas(args.base/name) for name in
                  ['visuals.bin', 'stage-simple.bin', 'select-localized.bin', 'menu-extra.bin'])
    path = 'data/system/replay_select/replay_object.png'
    image = bitmap(read(path), None)
    statements = ''.join('data.scripts['+expression(k)+'] <- '+expression(v)+';\n' for k, v in scripts.items())
    statements += 'data.textures['+expression(path)+'] <- '+expression([atlas, 0, *image.size])+';'
    files['menu-files.nut'] = extend((args.base/'menu-files.nut').read_bytes(), statements.encode('ascii'))
    visual = write_visuals([dict(images=[image_url(image)])], dict(textures=[], meshes=[]),
                           args.output/'replay-select.bin', supplemental=True, first_atlas=atlas)
    for name, raw in files.items():
        (args.output/name).write_bytes(raw)
        manifest[name] = hashlib.sha256(raw).hexdigest()
    manifest['replay-select.bin'] = sha(args.output/'replay-select.bin')
    (args.output/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n', 'utf8')
    graphics = json.loads((args.base/'visuals.json').read_text())
    graphics['replay_browser'] = visual
    (args.output/'visuals.json').write_text(json.dumps(graphics, indent=2)+'\n', 'utf8')
    report = dict(sources=sources, visuals=visual, base_manifest_sha256=sha(args.base/'manifest.json'),
                  manifest_sha256=sha(args.output/'manifest.json'))
    (args.output/'replay-browser.json').write_text(json.dumps(report, indent=2)+'\n', 'utf8')
    print('Prepared original replay-browser scripts and UI sprite')


if __name__ == '__main__':
    main()
