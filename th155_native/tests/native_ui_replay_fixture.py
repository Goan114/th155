"""Create an owned replay test overlay; share only manifest-pinned assets."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def overlay(source, destination):
    source, destination = source.resolve(), destination.resolve()
    if not destination.is_relative_to((ROOT/'artifacts').resolve()):
        raise ValueError('Replay fixture must stay in private worktree artifacts')
    manifest = json.loads((source/'manifest.json').read_text())
    for name, pin in manifest.items():
        path = (source/name).resolve()
        if not path.is_relative_to(source):
            raise ValueError('Replay source path escapes bank: '+name)
        # Recheck UI scripts and ending assets. Large inherited stage/PCM/PAT
        # payloads remain the already qualified immutable mainline generation.
        critical=name.endswith('.nut') or name.startswith(('ending-','tutorial-','menu-','browser-'))
        if critical and sha(path) != pin:
            raise ValueError('Replay source manifest mismatch: '+name)
    destination.mkdir()
    for path in source.rglob('*'):
        relative = path.relative_to(source)
        # Browser tests supply a fresh owned replay tree, never user recordings.
        if relative.parts[0].lower() == 'replay':
            continue
        target = destination/relative
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        private = (relative.as_posix() not in manifest
                   or path.name in {'battle_host.nut', 'native-session.nut', 'manifest.json'}
                   or path.suffix.lower() in {'.dat', '.ini', '.rep', '.rpy', '.mcr', '.log'}
                   or any(part.lower() in {'save', 'macro', 'logs'} for part in relative.parts))
        if private:
            shutil.copyfile(path, target)
        else:
            os.link(path, target)


def fresh_output(path):
    path = path.resolve()
    if not path.is_relative_to((ROOT/'artifacts').resolve()) or path.exists():
        raise ValueError('Replay output must be fresh within private worktree artifacts')
    return path


def run_owned(command, output, execution):
    (output/'execution.json').write_text(json.dumps(execution, indent=2)+'\n', 'utf8')
    try:
        run = subprocess.run(command, capture_output=True, timeout=90)
    except subprocess.TimeoutExpired as error:
        (output/'stdout.txt').write_bytes(error.stdout or b'')
        (output/'stderr.txt').write_bytes(error.stderr or b'')
        (output/'execution-failed.json').write_text(json.dumps(dict(
            classification='validation_timeout_unclassified_game_result',
            private_run_preserved=True, restarted=False, command=command), indent=2)+'\n', 'utf8')
        raise
    (output/'stdout.txt').write_bytes(run.stdout)
    (output/'stderr.txt').write_bytes(run.stderr)
    return run
