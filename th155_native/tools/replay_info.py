"""Read the TFRP layout observed in local version 1551210 recordings."""
import argparse
import hashlib
import io
import json
import struct
import zlib
from pathlib import Path


def u32(stream):
    return struct.unpack("<I", stream.read(4))[0]


def block(stream):
    packed, size = u32(stream), u32(stream)
    data = stream.read(packed)
    if len(data) != packed:
        raise ValueError("truncated compressed block")
    decoder = zlib.decompressobj()
    out = decoder.decompress(data)
    if len(out) > size or not decoder.eof:
        raise ValueError("invalid compressed block")
    # The original initializes the declared output buffer and does not require
    # the valid deflate stream to fill it or consume all compressed input.
    return out + bytes(size - len(out))


def obj(stream):
    tag = u32(stream)
    if tag == 0x01000001:
        return None
    if tag == 0x01000008:
        value, = struct.unpack("B", stream.read(1))
        if value not in (0, 1):
            raise ValueError("invalid boolean")
        return bool(value)
    if tag == 0x05000002:
        return struct.unpack("<i", stream.read(4))[0]
    if tag == 0x05000004:
        return struct.unpack("<f", stream.read(4))[0]
    if tag == 0x0A000020:
        return table(stream)
    if tag == 0x08000010:
        length = u32(stream)
        value = stream.read(length)
        if len(value) != length:
            raise ValueError("truncated string")
        return value.decode("cp932")
    if tag == 0x08000040:
        count = u32(stream)
        entries = table(stream) if count else {}
        if set(entries) != set(range(count)):
            raise ValueError("unexpected array indexes")
        return [entries[i] for i in range(count)]
    raise ValueError(f"unknown metadata tag {tag:#x}")


def table(stream):
    result = {}
    while (key := obj(stream)) is not None:
        if key in result:
            raise ValueError("duplicate metadata key")
        result[key] = obj(stream)
    return result


def read_tracks(data, expected_version=1551210):
    stream = io.BytesIO(data)
    if stream.read(5) != b"TFRP\0" or u32(stream) != expected_version:
        raise ValueError("unsupported replay header")
    section_size = u32(stream)
    start = stream.tell()
    metadata = io.BytesIO(block(stream))
    info = table(metadata)
    if stream.tell() - start > section_size:
        raise ValueError("metadata length mismatch")
    stream.seek(start + section_size)
    tracks = []
    for _ in range(u32(stream)):
        raw = block(stream)
        words = [w for w, in struct.iter_unpack("<H", raw)]
        tracks.append(words)
    if stream.read(1):
        raise ValueError("unparsed replay data")
    return info, tracks


def inspect(data):
    info, tracks = read_tracks(data)
    summaries = []
    for words in tracks:
        raw = struct.pack(f"<{len(words)}H", *words)
        summaries.append({"u16_words": len(words),
                          "first_nonzero": next((i for i, word in enumerate(words) if word), None),
                          "sha256": hashlib.sha256(raw).hexdigest()})
    return {"version": 1551210, "metadata": info, "tracks": summaries}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("replay", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.replay.read_bytes()), ensure_ascii=False, indent=2))
