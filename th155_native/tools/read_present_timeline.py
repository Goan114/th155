"""Decode title Present samples captured inside the isolated original process."""
import argparse
import hashlib
import json
from pathlib import Path
import struct


def decode(path, *, prefix_only=False):
    data=path.read_bytes();assert data[:8]==b'TH155PTS'
    count,stride=struct.unpack_from('<2I',data,8);assert stride==84 and count<=16384 and len(data)==16+count*stride
    # The observer stops appending at capacity. The last row then cannot date a screenshot.
    assert count not in (2048,16384) or prefix_only, "Present timeline saturated"
    result=[]
    def real(word):return struct.unpack('<f',struct.pack('<I',word))[0]
    for i,words in enumerate(struct.iter_unpack('<21I',data[16:])):
        valid=words[0];row=dict(present=i,valid_mask=valid,emitter_clock=real(words[9]),roots_a=words[10],roots_b=words[11],random_cursor=words[12])
        for bit,name in enumerate(['op_current','op_begin','cursor_rotation','cursor_x','cursor_y','cursor_scale','cursor_target_x','cursor_target_y']):
            if valid&(1<<bit):
                kind=words[13+bit];assert kind in [0x05000002,0x05000004],(i,name,hex(kind))
                row[name]=real(words[1+bit])if kind==0x05000004 else struct.unpack('<i',struct.pack('<I',words[1+bit]))[0]
        result.append(row)
    return dict(snapshot_sha256=hashlib.sha256(data).hexdigest(),rows=result,
                scope='One sample per hooked original Present, including repeated OP clock values. VM field addresses become available only after the read-only observer resolves them; root clocks are sampled from the first hooked Present.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('capture',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    result=decode(a.capture);a.output.write_text(json.dumps(result,indent=2)+'\n');print(len(result['rows']),'Present samples')
