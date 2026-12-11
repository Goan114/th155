"""Derive explicitly labeled replay inputs; preserve compressed metadata verbatim."""
import argparse,hashlib,json,struct,zlib
from pathlib import Path
from replay_info import read_tracks

def derive(source,output,side,pulses):
    raw=source.read_bytes();metadata,tracks=read_tracks(raw)
    original=[list(track)for track in tracks]
    edits=[]
    for start,stop,mask in pulses:
        assert 0<=start<stop<=len(tracks[side])and 0<=mask<512
        tracks[side][start:stop]=[mask]*(stop-start)
        edits.append(dict(start=start,stop_exclusive=stop,mask=mask))
    section=struct.unpack_from('<I',raw,9)[0];prefix=raw[:13+section]
    result=bytearray(prefix+struct.pack('<I',len(tracks)))
    for track in tracks:
        block=struct.pack('<%dH'%len(track),*track);packed=zlib.compress(block)
        result+=struct.pack('<II',len(packed),len(block))+packed
    result=bytes(result);decoded,check=read_tracks(result)
    assert decoded==metadata and check==tracks and check[1-side]==original[1-side]
    assert result[:len(prefix)]==prefix
    output.mkdir();(output/'derived.rep').write_bytes(result)
    sha=lambda value:hashlib.sha256(value).hexdigest()
    plan=dict(scope=__doc__,derived_inputs=True,source=str(source),source_sha256=sha(raw),
        derived_sha256=sha(result),edited_side=side,pulses=edits,metadata_bytes_unchanged=True,
        opponent_track_unchanged=True,track_lengths=list(map(len,tracks)),
        changed_words=sum(x!=y for x,y in zip(original[side],tracks[side])),
        actor_or_outcome_writes=False,tool_sha256=sha(Path(__file__).read_bytes()))
    (output/'plan.json').write_text(json.dumps(plan,indent=2)+'\n','utf8')
    (output/'derive.py').write_bytes(Path(__file__).read_bytes())
    return plan

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--side',type=int,choices=[0,1],required=True)
    p.add_argument('--pulse',action='append',required=True,help='start:stop_exclusive:mask; later edits override earlier ones')
    a=p.parse_args();plan=derive(a.source,a.output,a.side,[tuple(map(int,s.split(':')))for s in a.pulse])
    print(json.dumps(plan))

if __name__=='__main__':
    main()
