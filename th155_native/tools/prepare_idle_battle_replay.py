"""Derive a bounded two-human neutral shrine replay; never edit source recordings."""
import argparse,hashlib,json,struct,zlib
from pathlib import Path
from replay_info import read_tracks
def value(v):
 if v is None:return struct.pack('<I',0x01000001)
 if isinstance(v,bool):return struct.pack('<IB',0x01000008,v)
 if isinstance(v,int):return struct.pack('<Ii',0x05000002,v)
 if isinstance(v,float):return struct.pack('<If',0x05000004,v)
 if isinstance(v,str):
  b=v.encode('cp932');return struct.pack('<II',0x08000010,len(b))+b
 if isinstance(v,list):return struct.pack('<II',0x08000040,len(v))+(table(dict(enumerate(v)))if v else b'')
 return struct.pack('<I',0x0a000020)+table(v)
def table(t):return b''.join(value(k)+value(v)for k,v in t.items())+value(None)
def block(b):
 c=zlib.compress(b);return struct.pack('<II',len(c),len(b))+c
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir()
 raw=a.source.read_bytes();before,_=read_tracks(raw);meta=dict(before);meta.update(background_id=1,bgm_id=101,game_mode=1,mode=[0,0],difficulty=0)
 header=block(table(meta));result=b'TFRP\0'+struct.pack('<II',1551210,len(header))+header+struct.pack('<I',2)+block(bytes(1800*2))*2
 decoded,tracks=read_tracks(result);assert decoded==meta and tracks==[[0]*1800]*2;(a.output/'idle.rep').write_bytes(result)
 report=dict(derived_neutral_fixture=True,source=str(a.source),source_sha256=hashlib.sha256(raw).hexdigest(),metadata_before=before,metadata_after=meta,replay_sha256=hashlib.sha256(result).hexdigest(),input_words_per_side=1800,all_inputs_neutral=True,actor_or_outcome_writes=False)
 (a.output/'plan.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
