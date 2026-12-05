"""Read motion timing and combat fields from local version-17 actor PAT resources.

Layout reference: brliron/135tk read_pat, 214fc81dc7dd662033009adfb63db4c3d39cf7ef (Unlicense).
"""
import argparse
import hashlib
import struct
from typing import NamedTuple
from pathlib import Path

from pak_index import decode, path_id, read_index


PAT_SHA = {"reimu": "aa0f56e4cdcc2171b8284a63cd1453674fa8c6c03fb665dbe6f3aa30e740b25c",
           "marisa": "5fe8d1795790cfc44ceaf576a33196e61eb89e3d04c7e7be88c701a3aaa89f5d"}


class Box(NamedTuple):
    kind: int
    half_width: float
    half_height: float
    x: float
    y: float
    angle: int


class Key(NamedTuple):
    duration: int
    flags: tuple
    combat: tuple
    boxes: tuple
    points: tuple


class Take(NamedTuple):
    offset: int
    motion: int
    info: int
    loop: bool
    keys: list


class Reader:
    def __init__(self, data):
        self.data = memoryview(data)
        self.pos = 0

    def read(self, n):
        if self.pos + n > len(self.data):
            raise ValueError(f"truncated PAT at {self.pos:#x}")
        self.pos += n
        return self.data[self.pos-n:self.pos]

    def number(self, size):
        return int.from_bytes(self.read(size), "little")

    def textures(self):
        for _ in range(self.number(1)):
            self.read(1)
            for _ in range(self.number(2)):
                kind = self.number(1)
                if kind in (0, 1, 4, 128):
                    self.read(self.number(4))
                    self.read({0: 0, 1: 8, 4: 16, 128: 0}[kind])
                elif kind == 2:
                    self.read(18)
                    self.read(self.number(4))
                elif kind == 7:
                    self.read(1)
                else:
                    raise ValueError(f"unsupported texture {kind} at {self.pos:#x}")

    def layers(self):
        widths = {0: 78, 1: 84, 2: 86, 3: 82, 7: 14, 128: 78}
        for _ in range(self.number(1)):
            kind = self.number(1)
            self.read(8)
            if kind == 6:
                self.read(64)
                self.read(self.number(4))
                self.read(4)
            elif kind in widths:
                if kind == 7:
                    self.read(4)
                self.read(widths[kind] * self.number(2))
            else:
                raise ValueError(f"unsupported layer {kind} at {self.pos:#x}")

    def keys(self):
        frames = []
        for _ in range(self.number(4)):
            duration, *combat = struct.unpack("<H24h", self.read(50))
            flags = struct.unpack("<2I", self.read(8))
            self.read(1)
            boxes = []
            for _ in range(3):
                data = self.read(19 * self.number(1))
                boxes.append(tuple(Box(*rect) for rect in struct.iter_unpack("<B4fH", data)))
            points = tuple(struct.iter_unpack("<2i", self.read(8 * self.number(1))))
            frames.append(Key(duration, flags, tuple(combat), tuple(boxes), points))
        return frames

    def parse(self):
        if self.number(1) != 17:
            raise ValueError("expected PAT version 17")
        self.read(5 * self.number(1))
        self.textures()
        motions = {}
        for _ in range(self.number(4)):
            offset = self.pos
            motion, info, loop = struct.unpack("<iIB", self.read(9))
            keys = self.keys()
            self.layers()
            if loop not in (0, 1):
                raise ValueError(f"invalid loop flag at {offset:#x}")
            if motion != -2:
                if motion < 0 or motion in motions:
                    raise ValueError(f"unexpected motion {motion} at {offset:#x}")
                group = motions[motion] = []
            elif not motions:
                raise ValueError("continuation before first motion")
            group.append(Take(offset, motion, info, bool(loop), keys))
        aliases=[struct.unpack('<ii',self.read(8))for _ in range(self.number(4))]
        if self.pos != len(self.data):
            raise ValueError(f"unparsed PAT suffix at {self.pos:#x}")
        for alias,target in aliases:
            if alias<0 or target not in motions:
                raise ValueError(f"invalid PAT motion alias {alias}->{target}")
            motions[alias]=motions[target]
        return motions


def read_actor(pak, character):
    resource = f"data/actor/{character}/{character}.pat"
    with pak.open("rb") as stream:
        start, entries, _ = read_index(stream)
        offset, size, key = entries[path_id(resource.encode("ascii"))]
        stream.seek(start + offset)
        raw = stream.read(size)
    if len(raw) != size:
        raise ValueError(f"truncated {resource}")
    data = decode(raw, key)
    return hashlib.sha256(data).hexdigest(), Reader(data).parse()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pak", type=Path)
    parser.add_argument("character", choices=("reimu", "marisa"))
    args = parser.parse_args()
    digest, motions = read_actor(args.pak, args.character)
    takes = [take for group in motions.values() for take in group]
    print(args.character, digest, len(motions), "motions", len(takes), "takes",
          sum(len(take.keys) for take in takes), "keys")
