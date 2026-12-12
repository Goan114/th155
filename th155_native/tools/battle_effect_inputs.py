"""Pair controlled replay inputs without restoring VM, particle or generator state."""
import hashlib
import json
import struct
from collections import Counter

from check_native_ui_pixel_sequence import cursor_order, read_timeline
from check_native_table import data_only, decode


def generators(ref):
    b = (ref.parent / 'rng/random-begin.bin').read_bytes()
    assert struct.unpack_from('<8sIII', b) == (b'TH155RNB', 24, 0, 0)
    assert len(b) == 20 + 24 * 2504
    slots = {}
    for i in range(24):
        address, first, second = struct.unpack_from('<3I', b, 20 + i * 2504)
        assert struct.unpack_from('<I', b, 2520 + i * 2504)[0] == 624
        # Recover the small local-time seed before SFMT parity certification.
        initial = ((second - 1) * pow(1812433253, -1, 2**32)) % 2**32
        if i == 0:
            seed = initial
        assert initial == seed * (i + 1) and (first ^ initial) <= 1
        slots[address] = i
    assert len(slots) == 24
    return seed, slots


def chunks(ref, last):
    # Each readback drains the observer. Include intermediate chunks even
    # when only a subset of the original samples is selected for rendering.
    return sorted(int(p.name) for p in ref.iterdir() if p.name.isdecimal() and int(p.name) <= last)


def dispatch_inputs(ref, counts, profile):
    seed, _ = generators(ref)
    steps = {}
    for count in chunks(ref, counts[-1]):
        draw = ref / str(count) / 'draw'
        assert 'current_dispatch_flag=1' in (draw / 'serial-effects.txt').read_text()
        present, calls, size, owner_size = struct.unpack('<4I', (draw / 'random-count.bin').read_bytes())
        assert (size, owner_size) == (28, 48) and calls <= 65536
        steps[count] = present + 1
    offset = steps[counts[0]] - counts[0] - 1
    assert all(steps[n] == n + 1 + offset for n in counts)
    last = steps[counts[-1]]
    ui = [line.split()[1:] for line in (ref.parent / 'rng/ui.txt').read_text().splitlines()
          if line.startswith('UI ')][:last]
    assert len(ui) == last
    keys = next(k for k in data_only(decode(profile))[b'input'][b'key']
                if all(0 <= k[n] < 256 for n in [b'b0', b'down']))
    bits = bytearray(256 * last)
    for i, row in enumerate(ui):
        assert int(row[0]) == i and row[11] == '1'
        x, y, *buttons = map(int, row[12:])
        active = [(x < 0, b'left'), (x > 0, b'right'), (y < 0, b'up'), (y > 0, b'down')]
        active += [(buttons[j] > 0, f'b{j}'.encode()) for j in (0, 1, 2, 3, 4, 5, 10)]
        for pressed, key in active:
            if pressed:
                bits[i * 256 + keys[key]] = 128
    tape = b'TH155INP' + struct.pack('<II', last, 0) + bits
    clock = (draw / 'script-clock.bin').read_bytes()
    tag, n, size, overflow, installed = struct.unpack_from('<8s4I', clock)
    assert (tag, size, overflow, installed) == (b'TH155CLK', 24, 0, 1)
    clocks = list(struct.iter_unpack('<6I', clock[24:]))
    assert len(clocks) == n
    op = Counter(r[0] + 1 for r in clocks if r[2] == 1)
    timeline = read_timeline(ref / str(min(steps)) / 'draw/present-timeline.bin', prefix_only=True)['rows']
    assert offset < len(timeline) and max(op) <= offset
    # Use the original UI verifier's task order inference only before combat.
    visits = [0]
    def f32(value):
        return struct.unpack('<f', struct.pack('<f', value))[0]

    rotation = 0.
    for row in ui[:offset]:
        for count in range(4):
            if struct.pack('<f', rotation) == struct.pack('<I', int(row[5], 16)):
                visits.append(count)
                break
            rotation = f32(rotation + f32(.03))
        else:
            raise ValueError('Unknown cursor rotation increment')
    before, after = cursor_order(timeline[:offset], visits)

    def table(items):
        return '{' + ','.join('[%d]=true' % i for i in items) + '}'

    prefix = (b'::EffectTimes <- ' + json.dumps([r[1] for r in clocks]).encode() +
              b';::EffectClock <- 0; NativeWindowHost.TimeMS<-function(){return EffectTimes[EffectClock++];};'
              b'EffectRandom.Configure(%d,24);\n' % seed)
    suffix = """
NativeMenuEffects.parallel=false;
local late=LATE,early=EARLY,tick=0,visits=VISITS,left=0,updateCursor=menu.cursor.Update,effectsAdvance=NativeMenuEffects.advance;
local op=null,budget=0,opCalls=OPCALLS;
menu.cursor.Update=function(){if(left>0 && !(tick in late)){--left;updateCursor.call(this);}};
NativeMenuEffects.advance=function(){
 while(budget>0){--budget;op.call(menu.title.op);}
 while(left>0){--left;updateCursor.call(menu.cursor);}
 effectsAdvance.call(this);
};
local doStep=AdvanceLocalBattle;
::AdvanceLocalBattle=function(l,r,f){
 ++tick;
 if(tick==visits.len()){
  menu.cursor.Update=updateCursor;
  NativeMenuEffects.advance=effectsAdvance;
  if(op!=null && menu.title.op!=null)menu.title.op.Update=op;
 }
 left=tick<visits.len()?visits[tick]:0;budget=tick<opCalls.len()?opCalls[tick]:0;
 if(op==null && "title"in menu && "op"in menu.title && menu.title.op!=null && "Update"in menu.title.op){
  op=menu.title.op.Update;
  menu.title.op.Update=function(){if(budget>0){--budget;op.call(this);}};
 }
 if(tick in early){--left;updateCursor.call(menu.cursor);}
 local packet=doStep(l,r,f);
 if(tick==LAST && EffectClock!=EffectTimes.len())throw "effect clock count mismatch";
 return packet;
};

""".replace('VISITS', json.dumps(visits)).replace('OPCALLS', json.dumps([op[i] for i in range(len(visits))]))
    suffix = suffix.replace('LATE', table(after)).replace('EARLY', table(before)).replace('LAST', str(last))
    info = dict(scope='controlled serial, recorded menu input, script clocks, OP/cursor task visits and order',
                seed=seed, generators=24, clock_reads=n, offset=offset, early=before, late=after)
    return offset, tape, prefix, suffix.encode(), info


def compare_rng(ref, counts, path):
    return compare_trace(ref, chunks(ref, counts[-1]), path)


def compare_trace(ref, names, path, *, ui_frames=None):
    seed, slots = generators(ref)
    raw = path.read_bytes()
    tag, n, stride, overflow, actual_seed, pool, frames = struct.unpack_from('<8s6I', raw)
    assert (tag, stride, overflow, actual_seed, pool) == (b'TH155NRT', 60, 0, seed, 24)
    native = [(x[1], x[9], x[10], x[12], x[13]) for x in struct.iter_unpack('<15I', raw[32:])]
    assert len(native) == n
    original = []
    previous = 0
    for count in names:
        draw = ref / str(count) / 'draw'
        if ui_frames is None:
            present, length, _, _ = struct.unpack('<4I', (draw / 'random-count.bin').read_bytes())
        else:
            # The UI observer keeps one continuous trace until the final capture.
            present = ui_frames - 1
            length = (draw / 'random-trace.bin').stat().st_size // 28
            total = draw / 'random-total.bin'
            if total.is_file():
                assert struct.unpack('<I', total.read_bytes()) == (length,), 'Truncated effect trace'
        events = (draw / 'random-trace.bin').read_bytes()
        owners = (draw / 'random-consumers.bin').read_bytes()
        assert len(events) == length * 28 and len(owners) == 16 + length * 48
        assert struct.unpack_from('<8s2I', owners) == (b'TH155RNC', length, 48)
        for x, y in zip(struct.iter_unpack('<7I', events), struct.iter_unpack('<12I', owners[16:])):
            assert previous < y[0] + 1 <= present + 1
            original.append((y[0] + 1, slots[x[2]], x[3], x[5], x[6]))
        previous = present + 1
    assert frames == previous

    def digest(rows):
        return hashlib.sha256(b''.join(struct.pack('<5I', *r) for r in rows)).hexdigest()

    a, b = (Counter(r[0] for r in rows) for rows in (original, native))
    diff = [[i, a[i], b[i]] for i in range(1, frames + 1) if a[i] != b[i]]
    mismatch = next((i for i, pair in enumerate(zip(original, native)) if pair[0] != pair[1]), None)
    if mismatch is None and len(original) != n:
        mismatch = min(len(original), n)
    return dict(equal=original == native, first_mismatch_index=mismatch, steps=frames, retail_draws=len(original), native_draws=n,
                fields=['step', 'generator', 'index', 'low', 'high'], retail_sha256=digest(original),
                native_sha256=digest(native), mismatch_steps=len(diff), first=diff[:12])
