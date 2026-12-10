"""Import the pinned development inputs into a local th155 checkout."""

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path, PurePosixPath
from zipfile import ZipFile


PROJECT = Path(__file__).resolve().parents[1] / "th155_native"
ARCHIVE_SHA256 = "e17b8af36d464f1a62c8dc0f5e3810908dbc2f1dc3b100e02a5ab439fed5f3ac"
PREFIX = "th155-native-handoff/"
LOCAL_DIRECTORIES = ("toolchains/v140/", "generated/shaders/", "profiles/default/")
VALIDATION_FILES = {"physical.bin", "system.dat", "score.dat", "phase1.rep"}
RETIRED_ENTRY = "replay-battle-entry.nut"
RETIRED_ENTRY_SHA256 = "8a9ebb5fa1211d509bd6954435b53eb7ca321ccf923ac3020b440310cda44c14"


def approved_resource_migration(declared, current):
    sys.path.insert(0, str(PROJECT / "tools"))
    from prepare_resources import get_base_plan, get_plan
    return declared == get_base_plan()["manifest"] and current == get_plan()["manifest"]


def local_path(name):
    path = PurePosixPath(name.removeprefix(PREFIX))
    if not name.startswith(PREFIX) or ".." in path.parts or "\\" in name or ":" in name:
        return None
    is_fixture = (
        len(path.parts) == 3
        and path.parts[0] == "validation"
        and path.parts[1] in {"vs", "replay", "ending"}
        and path.name in VALIDATION_FILES
    )
    if is_fixture or name == PREFIX + "runtime/resource-manifest.json":
        return path
    if str(path).startswith(LOCAL_DIRECTORIES):
        return path
    return None


def digest(stream):
    return hashlib.file_digest(stream, "sha256").digest()


def import_inputs(source):
    with source.open("rb") as stream:
        if digest(stream).hex() != ARCHIVE_SHA256:
            raise ValueError("The development ZIP does not match this checkout's input revision.")
        with ZipFile(stream) as archive:
            pending = []
            for member in archive.infolist():
                path = local_path(member.filename)
                if member.is_dir() or path is None:
                    continue
                target = PROJECT / path
                if not target.resolve().is_relative_to(PROJECT):
                    raise ValueError(f"Input path leaves the project: {path}")
                if target.exists():
                    with archive.open(member) as expected, target.open("rb") as existing:
                        if digest(existing) != digest(expected):
                            if path.as_posix() == "runtime/resource-manifest.json":
                                with archive.open(member) as entry:
                                    declared = json.load(entry)
                                current = json.loads(target.read_text("utf8"))
                                if declared.get(RETIRED_ENTRY) == RETIRED_ENTRY_SHA256:
                                    declared.pop(RETIRED_ENTRY)
                                    if current == declared or approved_resource_migration(declared, current):
                                        continue
                            raise ValueError(f"Local input differs from the ZIP: {path}")
                    continue
                pending.append((member, target))

            for member, target in pending:
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(member) as contents, target.open("xb") as output:
                    try:
                        shutil.copyfileobj(contents, output)
                    except BaseException:
                        output.close()
                        target.unlink()
                        raise
    return len(pending)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Matching development handoff ZIP")
    args = parser.parse_args()
    try:
        count = import_inputs(args.archive)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Import failed: {error}\n")
    print(f"Imported {count} local input files.")


if __name__ == "__main__":
    main()
