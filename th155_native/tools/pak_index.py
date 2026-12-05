"""Read TH155 TFPK v1 metadata and fingerprint script payloads. Python 3.11+.

Format reference: brliron/135tk th135arc-alt (Unlicense), revision in README.
Only the TH155 retail public modulus and format are used here.
"""
import argparse
import csv
import hashlib
import struct
import zlib
from collections import Counter
from pathlib import Path

MODULUS = int(
    "c44d6a2f05782c0fd75c8297176091dd6f836181d14e069b9437d2984de47bbf"
    "4260a78f88d6fdfee1f56a0b29cf0bed66f0ac4ed7ef96068bfa8e3348a3027d", 16)
MASK = 0xffffffff
MAGIC = b"\xfa\xfaRIQS"


# The two pinned archives enumerate basenames within these seven directories.
DIRECTORY_PATHS = (
    b"data/effect/Texture/Effect",
    b"data/background/bg04/mob/mob_hataA", b"data/background/bg04/mob/mob_hataB",
    b"data/background/bg07/mob/mob_taki",
    b"data/background/bg20/mob/mob_hataA", b"data/background/bg20/mob/mob_hataB",
    b"data/background/bg23/mob/mob_taki",
)


def normalized_name(name):
    result = bytearray()
    i = 0
    while i < len(name):
        byte = name[i]
        i += 1
        if 0x81 <= byte <= 0x9f or byte >= 0xe0:
            if i == len(name):
                raise ValueError("incomplete double-byte resource name")
            result.extend((byte, name[i]))
            i += 1
        elif byte in (47, 92):
            # The native loop consumes two adjacent separators at a time.
            if i < len(name) and name[i] in (47, 92):
                i += 1
            result.append(92)
        else:
            result.append(byte + 32 if 65 <= byte <= 90 else byte)
    return result


def path_id(name):
    name = name.split(b"\0", 1)[0]
    if name.startswith((b"./", b".\\")):
        name = name[2:]
    if not 0 < len(name) < 260:
        return 0
    value = 0x811c9dc5
    while name.startswith(b"?"):
        prefix = name[1:9]
        if len(prefix) != 8 or not all(103 <= b <= 118 for b in prefix):
            raise ValueError("invalid encoded resource key")
        value = 0
        for byte in prefix:
            value = (value << 4) | (byte - 103)
        name = name[9:]
    for byte in normalized_name(name):
        signed = byte if byte < 128 else byte - 256
        value = ((value ^ signed) * 0x1000193) & MASK
    return -value & MASK


def directory_id(path):
    if not 0 < len(path) < 260:
        return 0
    name = normalized_name(path)
    if not name.endswith(b"\\"):
        name.append(92)
        if len(name) >= 260:
            raise ValueError("directory name exceeds the native buffer")
    value = 0x811c9dc5
    for byte in name:
        value = ((value ^ byte) * 0x1000193) & MASK
    return value


def block(stream, size):
    raw = stream.read(64)
    if len(raw) != 64:
        raise ValueError("truncated index")
    plain = pow(int.from_bytes(raw, "big"), 65537, MODULUS).to_bytes(64, "big")
    if plain[:-size] != b"\0\x01" + b"\xff" * (61 - size) + b"\0":
        raise ValueError(f"unexpected index record at {stream.tell() - 64:#x}")
    return plain[-size:]


def read_index(stream):
    if stream.read(5) != b"TFPK\x01":
        raise ValueError("expected TFPK v1")
    directories, = struct.unpack("<I", block(stream, 4))
    names = {}
    directory_rows = [struct.unpack("<2I", block(stream, 8)) for _ in range(directories)]
    if directories:
        compressed, size, count = struct.unpack("<3I", block(stream, 12))
        packed = b"".join(block(stream, 32) for _ in range(count))
        decoded = zlib.decompress(packed[:compressed])
        if len(decoded) != size:
            raise ValueError("unexpected name table size")
        basenames = decoded.split(b"\0")
        if basenames.pop() != b"" or len(basenames) != sum(n for _, n in directory_rows):
            raise ValueError("directory counts disagree with the basename table")
        directories_by_id = {directory_id(path): path for path in DIRECTORY_PATHS}
        cursor = 0
        for identifier, length in directory_rows:
            directory = directories_by_id.get(identifier)
            if directory is not None:
                for basename in basenames[cursor:cursor+length]:
                    path = directory + b"/" + basename
                    names[path_id(path)] = path
            cursor += length
    count, = struct.unpack("<I", block(stream, 4))
    rows = {}
    for _ in range(count):
        size, offset = struct.unpack("<2I", block(stream, 8))
        identifier, _unused = struct.unpack("<2I", block(stream, 8))
        key = struct.unpack("<4I", block(stream, 16))
        identifier ^= key[2]
        if identifier in rows:
            raise ValueError(f"duplicate ID {identifier:08x}")
        rows[identifier] = (offset ^ key[1], size ^ key[0],
                            struct.pack("<4I", *(-v & MASK for v in key)))
    if not names.keys() <= rows.keys():
        raise ValueError("directory basename has no corresponding file record")
    return stream.tell(), rows, names


def decode(raw, key):
    # Each lane uses its preceding ciphertext byte, initialized from key[0:4].
    previous = key[:4] + raw
    return bytes(byte ^ key[i % 16] ^ previous[i] for i, byte in enumerate(raw))


def scan(pak, dictionary, raw_dir=None):
    with pak.open("rb") as stream:
        start, entries, local_names = read_index(stream)
        names = {**dictionary, **local_names}
        rows = []
        for identifier, (relative, size, key) in entries.items():
            offset = start + relative
            if offset + size > pak.stat().st_size:
                raise ValueError(f"entry outside file: {identifier:08x}")
            stream.seek(offset)
            header = decode(stream.read(min(size, 24)), key)
            name = names.get(identifier, b"").decode("cp932").replace("\\", "/")
            kind = "bytecode" if header.startswith(MAGIC) else ""
            digest = ""
            if kind or name.lower().endswith(".nut"):
                stream.seek(offset)
                payload = decode(stream.read(size), key)
                digest = hashlib.sha256(payload).hexdigest()
                if raw_dir:
                    dest = raw_dir / pak.name
                    dest.mkdir(exist_ok=True, parents=True)
                    (dest / f"{identifier:08x}.bin").write_bytes(payload)
                kind = kind or "other-nut"
            rows.append((f"{identifier:08x}", name, pak.name, offset, size, kind,
                         header[:18].hex(), digest))
        return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    parser.add_argument("output", type=Path, help="private local inventory TSV")
    parser.add_argument("--dictionary", type=Path, required=True)
    parser.add_argument("--script-dir", type=Path)
    args = parser.parse_args()
    dictionary = {}
    for name in args.dictionary.read_bytes().splitlines():
        if name:
            dictionary[path_id(name)] = name
    with args.output.open("w", encoding="utf-8", newline="") as out:
        writer = csv.writer(out, delimiter="\t", lineterminator="\n")
        writer.writerow(("id", "path", "pak", "offset", "size", "kind", "header", "sha256"))
        for name in ("th155.pak", "th155b.pak"):
            rows = scan(args.game / name, dictionary, args.script_dir)
            print(name, len(rows), Counter(r[5] for r in rows))
            writer.writerows(rows)


if __name__ == "__main__":
    main()
