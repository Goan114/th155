"""Add the original complete playable-roster win CSV bank to a fresh generation."""
import argparse, hashlib, json, os, shutil, zlib
from pathlib import Path
from actor_sprites import GameResources
from build_local_battle import win_message_files

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['game', 'base', 'output', 'report']:
        parser.add_argument('--'+name, type=Path, required=True)
    a = parser.parse_args()
    assert a.output.resolve().is_relative_to(ROOT/'build/native') and not a.output.exists()
    assert a.report.resolve().is_relative_to(ROOT/'artifacts') and not a.report.exists()
    version = json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files']
    for name in ['th155.exe', 'th155.pak', 'th155b.pak']:
        assert sha(a.game/name) == version[name]['sha256'], name
    original_manifest = sha(a.base/'manifest.json')
    manifest = json.loads((a.base/'manifest.json').read_text('utf8'))
    for name, pin in manifest.items():
        assert sha(a.base/name) == pin, name
    resources = GameResources(a.game)
    files = {name.lstrip('/'): raw for name, raw in win_message_files(resources).items()}
    mapping = json.loads(files['win-csv-files.nut'].decode()[7:-1])
    sources = []
    for path, filename in mapping.items():
        payload = resources.read(path); raw = files[filename.lstrip('/')]
        assert zlib.decompress(payload[13:]) == raw
        sources.append(dict(path=path, packed_sha256=hashlib.sha256(payload).hexdigest(),
                            file=filename.lstrip('/'), sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw)))
    # Existing two-character tables must remain byte-identical. Only the
    # manifest and path map are replaced; never write through inherited links.
    for name, raw in files.items():
        if name in manifest and name != 'win-csv-files.nut':
            assert hashlib.sha256(raw).hexdigest() == manifest[name], name
    a.output.mkdir()
    private = {'system.dat', 'score.dat', 'config.ini'}
    for path in a.base.iterdir():
        if not path.is_file() or path.name == 'manifest.json' or path.name in files:
            continue
        if path.name in private:
            shutil.copyfile(path, a.output/path.name)
        else:
            os.link(path, a.output/path.name)
    added = []; changed = []
    for name, raw in files.items():
        pin = hashlib.sha256(raw).hexdigest()
        if name not in manifest: added.append(name)
        elif pin != manifest[name]: changed.append(name)
        (a.output/name).write_bytes(raw); manifest[name] = pin
    (a.output/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n', 'utf8')
    assert sha(a.base/'manifest.json') == original_manifest
    report = dict(passed=True, scope=__doc__, base=str(a.base), output=str(a.output),
                  base_manifest_sha256=original_manifest, manifest_sha256=sha(a.output/'manifest.json'),
                  source_name_sha256=hashlib.sha256(resources.read('data/script/name.nut')).hexdigest(),
                  original_archive_sha256={n:version[n]['sha256']for n in ['th155.pak','th155b.pak']},
                  sources=sources, characters=len(mapping)//2, csv_tables=len(mapping), added=added,
                  changed=changed, unchanged_large_resources_hardlinked=True,
                  original_files_modified=False, complete_result_flows_accepted=False,
                  generator_sha256=sha(Path(__file__)), builder_sha256=sha(ROOT/'tools/build_local_battle.py'))
    a.report.write_text(json.dumps(report, indent=2)+'\n', 'utf8')
    print(json.dumps({k:report[k]for k in ['passed','characters','csv_tables','added','changed','manifest_sha256']}))


if __name__ == '__main__':
    main()
