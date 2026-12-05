"""Prepare four byte-preserved retail UI fade closures and current host sources.

This only prepares a fresh package inside this worktree. It never executes the
graphics module, its render-slot/camera/effect initialization, or any game code.
Run only after the owner has finished screen_fade.nut/session_host.nut changes.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct

from actor_sprites import GameResources
from closure import Closure
from extract_closure import extract
from pak_index import path_id

ROOT = Path(__file__).resolve().parents[1]
GRAPHICS_PATH = 'data/script/graphics.nut'
GRAPHICS_SHA256 = '7d22ae48adbbbf8a5b1ed7c18fa062e228d3d562592ee10ecb9f13e64f667b45'
FUNCTIONS = {
    'Update': dict(defaults=0, explicit=False, arguments=[],
                   literals=('graphics', 'fade_rect', 'alpha_delta', 'DeleteTask')),
    'FadeOut': dict(defaults=4, explicit=True,
                    arguments=['count', 'callback', 'red', 'green', 'blue'],
                    literals=('fade_rect', 'fade_task', 'AddTask')),
    'FadeIn': dict(defaults=1, explicit=True, arguments=['count', 'callback'],
                   literals=('fade_rect', 'fade_task', 'AddTask')),
    'IsFading': dict(defaults=0, explicit=False, arguments=[],
                     literals=('fade_rect', 'visible')),
}


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def private_file(relative, manifest):
    return (relative.as_posix() not in manifest
            or relative.name.lower() in {'system.dat', 'score.dat', 'config.ini'}
            or any(part.lower() in {'replay', 'save', 'savedata', 'logs', 'log', 'macro'}
                   for part in relative.parts)
            or relative.suffix.lower() in {'.rep', '.rpy', '.mcr', '.log', '.ini', '.cfg', '.dat'})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['game', 'base', 'output']:
        parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    game, base, output = (getattr(args, name).resolve() for name in ['game', 'base', 'output'])
    if output.exists() or not output.is_relative_to(ROOT):
        raise ValueError('output must be a fresh directory inside the independent worktree')
    if output.is_relative_to(base) or output.is_relative_to(game):
        raise ValueError('output cannot be nested in the base package or original installation')
    if not base.is_dir() or not game.is_dir():
        raise ValueError('base package and original installation must exist')

    version_file = ROOT/'evidence/version.json'
    expected = json.loads(version_file.read_text('utf8'))['files']
    originals = {}
    for name in ['th155.exe', 'th155.pak', 'th155b.pak']:
        digest = sha(game/name)
        if digest != expected[name]['sha256']:
            raise ValueError('original version differs: '+name)
        originals[name] = dict(sha256=digest, bytes=(game/name).stat().st_size)

    manifest_path = base/'manifest.json'
    base_manifest_pin = sha(manifest_path)
    base_manifest = json.loads(manifest_path.read_text('utf8'))
    if not isinstance(base_manifest, dict):
        raise ValueError('base manifest must be a path-to-SHA256 object')
    for name, digest in base_manifest.items():
        relative = Path(name)
        if (relative.is_absolute() or relative.drive or '..' in relative.parts
                or not (base/relative).resolve().is_relative_to(base)):
            raise ValueError('unsafe base manifest path: '+name)
        if not (base/relative).is_file() or sha(base/relative) != digest:
            raise ValueError('base manifest differs: '+name)

    resources = GameResources(game)
    original = resources.read(GRAPHICS_PATH)
    script_pin = hashlib.sha256(original).hexdigest()
    if script_pin != GRAPHICS_SHA256:
        raise ValueError('original graphics module differs')
    parsed = Closure(original)
    files, closures = {}, {}
    for name, contract in FUNCTIONS.items():
        matches = [i for i, (function_name, _, _) in enumerate(parsed.functions)
                   if function_name == name.encode('ascii')]
        if len(matches) != 1:
            raise ValueError('original fade closure is missing or ambiguous: '+name)
        index = matches[0]
        if parsed.outer_counts[index] != 0 or parsed.default_counts[index] != contract['defaults']:
            raise ValueError('original fade closure binding metadata differs: '+name)
        raw = extract(original, name, explicit_arguments=contract['explicit'],
                      required_literals=contract['literals'])
        exported = Closure(raw)
        begin, end = parsed.function_ranges[index]
        selected_begin, selected_end = exported.function_ranges[0]
        body = original[begin:end]
        if raw[selected_begin:selected_end] != body:
            raise ValueError('fade function body was rewritten: '+name)
        filename = 'ui-fade-'+name+'.bin'
        files[filename] = raw
        instructions = b''.join(struct.pack('<i4B', *row) for row in parsed.functions[index][2])
        closures[name] = dict(file=filename, source_function_index=index,
            source_function_range=[begin, end], original_function_bytes=len(body),
            original_function_sha256=hashlib.sha256(body).hexdigest(),
            original_instruction_sha256=hashlib.sha256(instructions).hexdigest(),
            extracted_bytes=len(raw), extracted_sha256=hashlib.sha256(raw).hexdigest(),
            original_body_byte_exact=True, outer_count=parsed.outer_counts[index],
            default_count=parsed.default_counts[index],
            extracted_outer_count=exported.outer_counts[0],
            extracted_default_count=exported.default_counts[0],
            explicit_arguments_required=contract['explicit'],
            explicit_arguments=contract['arguments'],
            receiver='graphics.fade_task' if name == 'Update' else 'graphics')

    source_hosts = {}
    for name in ['screen_fade.nut', 'session_host.nut']:
        raw = (ROOT/'src'/name).read_bytes()
        files[name] = raw
        source_hosts[name] = hashlib.sha256(raw).hexdigest()
    source_tools = {name: sha(ROOT/'tools'/name)
                    for name in ['prepare_native_fade_ui.py', 'actor_sprites.py',
                                 'closure.py', 'extract_closure.py', 'pak_index.py']}
    replaced = set(files) | {'manifest.json', 'fade-ui.json'}
    entries = list(base.rglob('*'))
    for source in entries:
        if not source.resolve().is_relative_to(base):
            raise ValueError('base entry escapes package: '+str(source.relative_to(base)))

    output.mkdir(parents=True)
    copied, shared, directories = [], [], []
    for source in entries:
        relative = source.relative_to(base)
        target = output/relative
        if source.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            directories.append(relative.as_posix())
        elif source.is_file() and relative.as_posix() not in replaced:
            target.parent.mkdir(parents=True, exist_ok=True)
            if private_file(relative, base_manifest):
                shutil.copyfile(source, target)
                copied.append(relative.as_posix())
            else:
                os.link(source, target)
                shared.append(relative.as_posix())

    manifest = dict(base_manifest)
    manifest.pop('fade-ui.json', None)
    for name, raw in files.items():
        with (output/name).open('xb') as stream:
            stream.write(raw)
        manifest[name] = hashlib.sha256(raw).hexdigest()
    (output/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n', 'utf8')
    for name, digest in manifest.items():
        if sha(output/name) != digest:
            raise ValueError('prepared manifest differs: '+name)
    if sha(manifest_path) != base_manifest_pin:
        raise ValueError('base manifest changed during preparation')
    if any(sha(ROOT/'src'/name) != digest for name, digest in source_hosts.items()):
        raise ValueError('host source changed during preparation; do not reuse this partial output')
    if any(sha(ROOT/'tools'/name) != digest for name, digest in source_tools.items()):
        raise ValueError('preparation tool source changed during execution')
    pack, offset, encoded_size, _ = resources.files[path_id(GRAPHICS_PATH.encode('cp932'))]
    report = dict(passed=True, scope=__doc__, original_versions=originals,
        original_version_manifest_sha256=sha(version_file),
        original_graphics=dict(path=GRAPHICS_PATH, bytes=len(original), sha256=script_pin,
                               source_pack=pack.name, encoded_bytes=encoded_size),
        closures=closures, base_manifest_sha256=base_manifest_pin,
        manifest_sha256=sha(output/'manifest.json'), manifest_entries=len(manifest),
        source_host_sha256=source_hosts, source_tool_sha256=source_tools,
        private_files=copied, shared_immutable_files=len(shared),
        shared_immutable_list_sha256=hashlib.sha256(json.dumps(shared, separators=(',', ':')).encode()).hexdigest(),
        preserved_directory_count=len(directories), mutable_files_copied=True,
        whole_graphics_module_executed=False, render_slot_initialization_executed=False,
        camera_initialization_executed=False, effect_initialization_executed=False,
        original_fade_initialization=dict(alpha=1.0, visible=False,
            rectangle_position=[-1, -1, 'width+1', 'height+1'], front_slot_priority=65535,
            fade_task_defaults=dict(callback_function=None, count=0, alpha_delta=0)),
        initialization_boundary='Original cold graphics initialization has hidden alpha1; the previous calibrated offline scene used hidden alpha0 after title fade-in. They are different initial states. This preparer does not choose, normalize or execute the refreshed host initial state.',
        installation_contract='Use original Update as fade_task.Update; explicit defaults must be supplied by the host FadeOut/FadeIn adapters. Retain native Rectangle float getter/setter semantics. Original task class has no constructor/Initialize. Do not execute the whole graphics module.',
        implementation_installation_not_validated=True, vm_executed=False,
        pixels_compared=False, natural_present_timing_paired=False,
        full_page_accepted=False)
    (output/'fade-ui.json').write_text(json.dumps(report, indent=2)+'\n', 'utf8')
    print(json.dumps({name: report[name] for name in
                     ['passed', 'manifest_sha256', 'manifest_entries', 'shared_immutable_files']}))


if __name__ == '__main__':
    main()
