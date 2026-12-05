"""Verify the local four-file fingerprint and the extracted official update independently."""
import argparse
import hashlib
import json
from pathlib import Path


def sha(path, algorithm="sha256"):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, algorithm).hexdigest()


def verify(game, update, payload):
    baseline = json.loads((Path(__file__).resolve().parents[1] / "evidence/version.json").read_text())
    good = True
    for name, row in baseline["files"].items():
        file = game / name
        digest = sha(file)
        match = file.stat().st_size == row["bytes"] and digest == row["sha256"]
        print(name, file.stat().st_size, digest, "local", match)
        good &= match
        if payload and row["in_update"]:
            same = digest == sha(payload / name)
            print("  official payload", same)
            good &= same
    if update:
        for alg, expected in baseline["installer"].items():
            actual = sha(update, alg)
            print("installer", alg, actual, actual == expected)
            good &= actual == expected
    return good


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("game", type=Path)
    p.add_argument("--installer", type=Path)
    p.add_argument("--extracted-app", type=Path)
    args = p.parse_args()
    raise SystemExit(0 if verify(args.game, args.installer, args.extracted_app) else 1)
