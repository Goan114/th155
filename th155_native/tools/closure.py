"""Inspect serialized function boundaries, constants and instruction words (no execution)."""
import argparse
import io
import struct
from pathlib import Path


class Closure:
    def __init__(self, data):
        self.stream = io.BytesIO(data)
        self.functions = []
        self.function_ranges = []
        self.outer_counts = []
        self.default_counts = []
        self.expect(b"\xfa\xfaRIQS" + struct.pack("<3I", 1, 4, 4))
        self.function()
        self.expect(b"LIAT")
        if self.stream.read(1):
            raise ValueError("trailing data")

    def read(self, n):
        data = self.stream.read(n)
        if len(data) != n:
            raise ValueError("truncated closure")
        return data

    def expect(self, marker):
        if self.read(len(marker)) != marker:
            raise ValueError(f"expected {marker!r} at {self.stream.tell() - len(marker)}")

    def obj(self):
        kind, = struct.unpack("<I", self.read(4))
        if kind == 0x08000010:
            length, = struct.unpack("<I", self.read(4))
            return self.read(length)
        if kind == 0x01000001:
            return None
        formats = {0x05000002: "<i", 0x01000008: "<i", 0x05000004: "<f"}
        if kind not in formats:
            raise ValueError(f"unknown serialized object type {kind:#x}")
        return struct.unpack(formats[kind], self.read(4))[0]

    def function(self):
        start=self.stream.tell()
        self.expect(b"TRAP")
        source, name = self.obj(), self.obj()
        self.expect(b"TRAP")
        nl, np, no, nv, nline, nd, ni, nf = struct.unpack("<8I", self.read(32))
        self.expect(b"TRAP")
        literals = [self.obj() for _ in range(nl)]
        self.expect(b"TRAP")
        for _ in range(np):
            self.obj()
        self.expect(b"TRAP")
        for _ in range(no):
            self.read(4)
            self.obj()
            self.obj()
        self.expect(b"TRAP")
        for _ in range(nv):
            self.obj()
            self.read(12)
        self.expect(b"TRAP")
        self.read(8 * nline)
        self.expect(b"TRAP")
        self.read(4 * nd)
        self.expect(b"TRAP")
        instructions = list(struct.iter_unpack("<i4B", self.read(8 * ni)))
        index=len(self.functions)
        self.functions.append((name, literals, instructions))
        self.function_ranges.append(None)
        self.outer_counts.append(no)
        self.default_counts.append(nd)
        self.expect(b"TRAP")
        for _ in range(nf):
            self.function()
        self.read(9)  # stack size, generator flag, variadic parameter count
        self.function_ranges[index]=(start,self.stream.tell())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    parser.add_argument("--function")
    args = parser.parse_args()
    for name, literals, ops in Closure(args.file.read_bytes()).functions:
        if not args.function:
            print(name, len(ops))
        elif name == args.function.encode():
            print(literals)
            for pc, op in enumerate(ops):
                print(pc, op)
