"""Prepare a fresh native package with the original static tutorial ACT page.

The tutorial battle/title entry remains an explicit unsupported boundary.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import struct
import zlib

from PIL import Image
from act_layout import parse
from actor_sprites import GameResources, image_url
from closure import Closure
from extract_closure import extract
from native_visuals import maximum_atlas, write_visuals
from prepare_native_music_room import extend
from prepare_native_practice_ui import mutable, sha
from talk_resources import ROOT, expression

ACT_SHA = '3493a1162137cf05b33369c76250e536ea895e516a21a59e5ee13811306b12ac'


def tutorial_layout(raw):
    layout = parse(raw)
    if layout['sha256'] != ACT_SHA:
        raise ValueError('tutorial ACT differs from the reviewed static layout')
    root = layout['root']
    if not root['use_external_script'] or root['autostart'] or (root['screenWidth'], root['screenHeight']) != (1280, 720):
        raise ValueError('unsupported tutorial ACT stage')
    resources = {r['properties']['resourceID']: r['properties'] for r in layout['resources']}
    if len(resources) != 1 or [n['properties']['layerID'] for n in layout['nodes']] != [7, 13, 14]:
        raise ValueError('unsupported tutorial ACT hierarchy')
    for node in layout['nodes']:
        p = node['properties']
        if p['resourceID'] < 0:
            if node['keys']:
                raise ValueError('animated ACT group is not supported')
        else:
            if len(node['keys']) != 1 or p['parentID'] != 7:
                raise ValueError('animated or nested ACT sprite is not supported')
            key = node['keys'][0]
            if (key['properties']['beginFrame'], key['properties']['activeLength']) != (0, 1):
                raise ValueError('nonstatic ACT key')
            m = key['modifier']
            if any(m['roll.'+axis] != 0 or m['scale.'+axis] != 1 for axis in ['x', 'y', 'z']):
                raise ValueError('rotated/scaled ACT keys are not supported')
    # Runtime gets decoded records only. Neither editor source nor node script
    # strings enter its package. Root use_external_script selects this bytecode.
    return dict(nodes=[dict(properties=n['properties'], keys=n['keys']) for n in layout['nodes']],
                resources=resources, external_script='data/system/tutorial/tutorial.global.nut')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ['game', 'base', 'output']:
        p.add_argument(name, type=Path)
    a = p.parse_args()
    game, base, output = (v.resolve() for v in [a.game, a.base, a.output])
    if output.exists() or not output.is_relative_to(ROOT.resolve()) or output.is_relative_to(base) or output.is_relative_to(game):
        raise ValueError('output must be fresh in the independent worktree and outside base/game')
    version = json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files']
    for name in ['th155.exe', 'th155.pak', 'th155b.pak']:
        if sha(game/name) != version[name]['sha256']:
            raise ValueError('retail version differs: '+name)
    manifest = json.loads((base/'manifest.json').read_text('utf8'))
    for name, digest in manifest.items():
        relative = Path(name)
        if relative.is_absolute() or '..' in relative.parts or sha(base/relative) != digest:
            raise ValueError('base manifest differs or unsafe path: '+name)
    sources = {}
    resources = GameResources(game)

    def read(path):
        raw = resources.read(path)
        sources[path] = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        return raw

    files, scripts = {}, {}
    for stem in ['tutorial', 'tutorial.global']:
        path = 'data/system/tutorial/'+stem+'.nut'
        raw = read(path)
        Closure(raw)
        name = 'tutorial-ui-'+stem+'.bin'
        files[name] = raw
        scripts[path] = '/'+name
    path = 'data/system/tutorial/tutorial.act'
    layout = tutorial_layout(read(path))
    files['act-ui-layouts.nut'] = ('return '+expression({path: layout})+';').encode('ascii')
    raw = read('data/script/menu.nut')
    for name in ['BeginAct', 'EndAct', 'EndActDelayed']:
        files['menu-'+name+'.bin'] = extract(raw, name, explicit_arguments=True)
    files['menu-act-task.bin'] = extract(raw, 'Update', required_literals=('act', 'EndStage'))
    for name in ['act_ui_host.nut', 'tutorial_ui_host.nut', 'session_host.nut']:
        files[name] = (ROOT/'src'/name).read_bytes()
    atlases = []
    for candidate in base.glob('*.bin'):
        with candidate.open('rb') as stream:
            if stream.read(8) != b'TH155V02':
                continue
        try:
            atlases.append(maximum_atlas(candidate))
        except ValueError as error:
            if str(error) != 'max() arg is an empty sequence':
                raise
    if not atlases:
        raise ValueError('base has no native visual banks')
    atlas = max(atlases)+1
    texture_path = 'data/system/tutorial/pause.png'
    image = Image.open(io.BytesIO(read(texture_path))).convert('RGBA')
    if image.size != (512, 1024):
        raise ValueError('tutorial texture dimensions differ')
    texture = [atlas, 0, *image.size]
    csv_path = 'data/system/tutorial/item.csv'
    raw = read(csv_path)
    if raw[:5] != b'TFCS\0' or len(raw) < 13:
        raise ValueError('tutorial strings are not a TFCS table')
    packed, size = struct.unpack_from('<II', raw, 5)
    table = zlib.decompress(raw[13:])
    if len(raw) != packed+13 or len(table) != size:
        raise ValueError('tutorial string table size differs')
    files['tutorial-ui-item.bin'] = table
    statements = ''.join('data.scripts['+expression(k)+'] <- '+expression(v)+';\n' for k, v in scripts.items())
    statements += 'data.textures['+expression(texture_path)+'] <- '+expression(texture)+';\n'
    statements += 'data.csv['+expression(csv_path)+'] <- "/tutorial-ui-item.bin";'
    files['menu-files.nut'] = extend((base/'menu-files.nut').read_bytes(), statements.encode('ascii'))
    replaced = set(files)|{'manifest.json', 'visuals.json', 'tutorial-ui.bin', 'tutorial-ui.json'}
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
        # This older base omitted its immutable main visual bank from the
        # manifest. Identify and pin it before sharing, rather than copying
        # another 394 MB into every private package.
        if name == 'visuals.bin' and name not in manifest:
            with source.open('rb') as stream:
                if stream.read(8) != b'TH155V02':
                    raise ValueError('unrecognized unmanifested visual bank')
            manifest[name] = sha(source)
        if name in manifest and not mutable(relative):
            os.link(source, target)
            linked.append(name)
        else:
            shutil.copyfile(source, target)
            copied.append(name)
    visual = write_visuals([dict(images=[image_url(image)])], dict(textures=[], meshes=[]),
                           output/'tutorial-ui.bin', supplemental=True, first_atlas=atlas)
    for name, raw in files.items():
        with (output/name).open('xb') as stream:
            stream.write(raw)
        manifest[name] = hashlib.sha256(raw).hexdigest()
    manifest['tutorial-ui.bin'] = sha(output/'tutorial-ui.bin')
    graphics = json.loads((base/'visuals.json').read_text('utf8'))
    graphics['tutorial_ui'] = visual
    (output/'visuals.json').write_text(json.dumps(graphics, indent=2)+'\n', 'utf8')
    if 'visuals.json' in manifest:
        manifest['visuals.json'] = sha(output/'visuals.json')
    (output/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n', 'utf8')
    report = dict(sources=sources, visuals=visual, atlas=atlas,
                  original_versions={n:version[n] for n in ['th155.exe','th155.pak','th155b.pak']},
                  base_manifest_sha256=sha(base/'manifest.json'), manifest_sha256=sha(output/'manifest.json'),
                  shared_immutable_files=len(linked), copied_private_files=copied,
                  embedded_editor_script_executed=False, original_page_and_external_script_preserved=True,
                  installation='session_host installs tutorial_ui_host; renderer loads tutorial-ui.bin',
                  boundary='Static tutorial page only; real tutorial world/title entry, original ACT timing and pixel acceptance remain unverified.')
    (output/'tutorial-ui.json').write_text(json.dumps(report, indent=2)+'\n', 'utf8')
    print(json.dumps(dict(manifest_sha256=report['manifest_sha256'], atlas=atlas, shared_immutable_files=len(linked))))


if __name__ == '__main__':
    main()
