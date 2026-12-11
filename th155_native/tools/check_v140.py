"""Check the compiler and linker fingerprints in an x86 PE built with v140."""
import argparse
import hashlib
import json
import struct
from pathlib import Path


def rich_records(data):
    pe, = struct.unpack_from("<I", data, 0x3c)
    if (data[:2] != b"MZ" or data[pe:pe+6] != b"PE\0\0\x4c\x01"
            or data[pe+24:pe+28] != b"\x0b\x01\x0e\x00"):
        raise ValueError("expected i386 PE32, linker 14.0")
    end = data.rfind(b"Rich", 64, pe-3)
    if end < 0 or end % 4 or end+8 > pe:
        raise ValueError("missing Rich header")
    key, = struct.unpack_from("<I", data, end+4)
    words = [value ^ key for value, in struct.iter_unpack("<I", data[64:end])]
    for i in range(len(words)-3):
        if words[i:i+4] == [0x536e6144, 0, 0, 0]:
            entries = words[i+4:]
            if len(entries) % 2:
                break
            return [(tag >> 16, tag & 0xffff, count)
                    for tag, count in zip(entries[::2], entries[1::2])]
    raise ValueError("invalid DanS record")


def check(data, original=False):
    rows = rich_records(data)
    required = {0x102, 0x105}
    if original:
        required.add(0x109)
    for product in sorted(required):
        if not any(p == product and build == 24210 and count for p, build, count in rows):
            raise ValueError(f"missing product {product:#05x}, build 24210")
    for product, build, count in rows:
        print(f"0x{product:03x}\t{build}\t{count}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--original", action="store_true", help="also verify the pinned game SHA-256 and LTCG record")
    args = parser.parse_args()
    data=args.image.read_bytes()
    if args.original:
        version=json.loads((Path(__file__).resolve().parents[1]/'evidence/version.json').read_text('utf8'))
        if hashlib.sha256(data).hexdigest()!=version['files']['th155.exe']['sha256']:
            raise ValueError('original EXE SHA-256 differs')
    check(data,args.original)
