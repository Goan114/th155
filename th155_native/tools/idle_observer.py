"""Read typed battle-table fields from the unmodified Wine game in the test container.

Input is restricted to the checked /game/th155.exe. No writes or pauses.
Object layout hypotheses from squiroll/rollback.cpp; check types on traversal.
"""
import argparse
import csv
import errno
import hashlib
import os
import struct
import time
from pathlib import Path

INTEGER = 0x05000002
BOOL = 0x01000008
STRING = 0x08000010
TABLE = 0x0a000020
ARRAY = 0x08000040
EXE = "fc6708094b53afa3c00584ecb6e9be14bbf57c2fcd568ef8017af27f8b8ee1f8"


class Battle:
    def __init__(self):
        if hashlib.sha256(Path("/game/th155.exe").read_bytes()).hexdigest() != EXE:
            raise ValueError("unexpected reference executable")
        games = []
        for p in Path("/proc").glob("[0-9]*"):
            try:
                comm=(p / "comm").read_text().strip()
            except FileNotFoundError:
                continue  # Process exited between directory listing and read.
            if comm != "th155.exe":
                continue
            if b" -1" in (p / "cmdline").read_bytes() or b"\0-1" in (p / "cmdline").read_bytes():
                continue
            maps = (p / "maps").read_text()
            if "/game/th155.exe" in maps:
                games.append(p)
        if len(games) != 1:
            raise ValueError(f"expected one game, found {len(games)}")
        p = games[0]
        self.mem = os.open(p / "mem", os.O_RDONLY)
        self.maps_file = p / "maps"

    def refresh_regions(self):
        self.regions = []
        for row in self.maps_file.read_text().splitlines():
            fields = row.split()
            lo, hi = (int(s, 16) for s in fields[0].split("-"))
            if fields[1] == "rw-p" and len(fields) == 5 and hi <= 0x80000000:
                self.regions.append((lo, hi))

    def read(self, addr, size):
        data = os.pread(self.mem, size, addr)
        if len(data) != size:
            raise OSError(errno.EIO, "short read of changing game mapping")
        return data

    def pair(self, addr):
        return struct.unpack("<II", self.read(addr, 8))

    def find(self, needle):
        for lo, hi in self.regions:
            for pos in range(lo, hi, 1 << 20):
                chunk = self.read(pos, min(hi - pos, (1 << 20) + len(needle) - 1))
                i = chunk.find(needle)
                while i != -1:
                    if i < 1 << 20:
                        yield pos + i
                    i = chunk.find(needle, i + 1)

    def fields(self, table):
        nodes, count = self.pair(table + 0x20)
        if not (1 <= count <= 16384 and count & (count - 1) == 0):
            raise ValueError("invalid table size")
        data = self.read(nodes, count * 20)
        result = {}
        for i in range(count):
            kind, value, key_type, key, _ = struct.unpack_from("<5I", data, i * 20)
            if key_type == STRING:
                length, = struct.unpack("<I", self.read(key + 0x14, 4))
                if length > 1024:
                    raise ValueError("invalid key length")
                result[self.read(key + 0x1c, length)] = (kind, value, nodes + 20 * i)
        return result

    def locate(self, start, round_number, states=(8,)):
        self.refresh_regions()
        matches = set()
        for text in self.find(b"battle\0"):
            if self.read(text - 8, 4) != struct.pack("<I", 6):
                continue
            for ref in self.find(struct.pack("<II", STRING, text - 0x1c)):
                kind, table = self.pair(ref - 8)
                if kind != TABLE or table in matches:
                    continue
                fields = self.fields(table)
                if (fields.get(b"time_unit", ())[:2] == (INTEGER, 90)
                        and fields.get(b"round", ())[:2] == (INTEGER, round_number)
                        and fields.get(b"state", (None, None))[0] == INTEGER
                        and fields[b"state"][1] in states
                        and b"time" in fields and fields[b"time"][0] == INTEGER
                        and start <= fields[b"time"][1] <= 8910 and b"team" in fields):
                    matches.add(table)
        if not matches:
            return None
        if len(matches) != 1:
            raise ValueError(f"expected one local battle table, found {len(matches)}")
        return self.fields(matches.pop())

    def instance_fields(self, instance_type, instance):
        if instance_type != 0x0a008000:
            raise ValueError("expected SQInstance")
        cls, _ = self.pair(instance + 0x1c)
        table, _ = self.pair(cls + 0x18)
        return {name: instance + 0x2c + 8 * (index & 0xffffff)
                for name, (tag, index, _) in self.fields(table).items()
                if tag == INTEGER and index >> 24 == 2}

    def integer(self, node):
        kind, value = self.pair(node)
        if kind != INTEGER:
            raise ValueError("battle field changed type")
        return value


def capture(game, fields, args):
    kind, array, _ = fields[b"team"]
    if kind != ARRAY:
        raise ValueError("expected team array")
    values, size = game.pair(array + 0x18)
    if size != 2:
        raise ValueError("expected two teams")
    tracked = {k.decode(): fields[k][2] for k in (b"round", b"state", b"time_unit")}
    for i in range(2):
        typ, team = game.pair(values + 8 * i)
        members = game.instance_fields(typ, team)
        for key in (b"life", b"regain_life", b"mp", b"sp"):
            tracked[f"p{i+1}.{key.decode()}"] = members[key]
        actor = game.instance_fields(*game.pair(members[b"current"]))
        for key in (b"count", b"hitStopTime", b"damageStopTime"):
            tracked[f"p{i+1}.{key.decode()}"] = actor[key]
    clock = fields[b"time"][2]
    deadline = time.monotonic() + args.timeout
    samples = []
    while time.monotonic() < deadline and len(samples) < args.count:
        tick = game.integer(clock)
        if tick == args.start - len(samples):
            row = [game.integer(node) for node in tracked.values()]
            if game.integer(clock) == tick:
                if row[0] != args.round or row[1] != 8:
                    raise ValueError("wrong round or fight state")
                samples.append([len(samples), tick, *row])
        elif samples and tick != samples[-1][1]:
            raise ValueError(f"missed/discontinuous battle tick after {samples[-1][1]}: {tick}")
        time.sleep(.0005)
    if len(samples) != args.count:
        raise ValueError(f"timed out with {len(samples)} samples")
    with args.output.open("x", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(["frame", "battle.time", *tracked])
        writer.writerows(samples)
    print(len(samples), samples[0], samples[-1])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--start", type=int, default=8500)
    parser.add_argument("--count", type=int, default=360)
    parser.add_argument("--round", type=int, default=1)
    parser.add_argument("--timeout", type=int, default=120)
    options = parser.parse_args()
    game = Battle()
    deadline = time.monotonic() + options.timeout
    while time.monotonic() < deadline:
        try:
            fields = game.locate(options.start, options.round)
        except OSError as error:
            # Stage loading can free or replace heaps during discovery.
            # Retry with fresh maps only before a measurement window begins.
            if error.errno != errno.EIO:
                raise
            time.sleep(.2)
            continue
        if fields and fields.get(b"state", ())[:2] == (INTEGER, 8):
            if game.integer(fields[b"time"][2]) < options.start:
                raise SystemExit("replay already passed the requested start tick")
            print("round and clock", game.integer(fields[b"round"][2]),
                  game.integer(fields[b"time"][2]), flush=True)
            capture(game, fields, options)
            break
        time.sleep(.5)
    else:
        raise SystemExit("no active fight found before timeout")
