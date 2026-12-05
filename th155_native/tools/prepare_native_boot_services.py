"""Refresh shared startup services while retaining immutable resource hardlinks."""
import argparse, hashlib, json, os, shutil
from pathlib import Path
from actor_sprites import GameResources
from talk_resources import ROOT

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['game', 'base', 'output']:
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    pins = json.loads((ROOT / 'evidence/version.json').read_text('utf8'))['files']
    assert all(sha(args.game / n) == pins[n]['sha256'] for n in ['th155.exe', 'th155.pak', 'th155b.pak'])
    manifest = json.loads((args.base / 'manifest.json').read_text('utf8'))
    assert all(sha(args.base / n) == h for n, h in manifest.items())
    trophy = GameResources(args.game).read('data/script/trophy.nut')
    assert (args.base / '30f25ad1.bin').read_bytes() == trophy
    args.output.mkdir()
    for source in args.base.iterdir():
        if not source.is_file() or source.name in ['manifest.json', 'boot_host.nut']:
            continue
        target = args.output / source.name
        if source.name in ['system.dat', 'score.dat', 'config.ini']:
            shutil.copyfile(source, target)
        else:
            os.link(source, target)
    data = (ROOT / 'src/boot_host.nut').read_bytes()
    (args.output / 'boot_host.nut').write_bytes(data)
    manifest['boot_host.nut'] = hashlib.sha256(data).hexdigest()
    (args.output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', 'utf8')
    assert all(sha(args.output / n) == h for n, h in manifest.items())
    report = dict(passed=True, assets=str(args.output),
                  base_manifest_sha256=sha(args.base / 'manifest.json'),
                  assets_manifest_sha256=sha(args.output / 'manifest.json'),
                  files_verified=len(manifest), changed_files=['boot_host.nut'],
                  changed_source_bytes=len(data), original_trophy_sha256=hashlib.sha256(trophy).hexdigest(),
                  original_trophy_bytes_identical=True, new_EXE_built=False, full_story_accepted=False)
    (args.output / 'native-trophy-sources.json').write_text(json.dumps(report, indent=2) + '\n', 'utf8')
    print(json.dumps(report))

if __name__ == '__main__':
    main()
