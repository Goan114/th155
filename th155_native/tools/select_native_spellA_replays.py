"""Screen unchanged current-version Mamizou SpellA master recordings.

Input combinations rank candidates; they do not prove any move or callback fired.
"""
import argparse,collections,hashlib,json,struct
from pathlib import Path
from replay_info import read_tracks

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--corpus',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 inventory=(a.corpus/'inventory.json').read_bytes();data=json.loads(inventory);rows=[];versions=collections.Counter();masters=0
 for item in data['files']:
  raw=(a.corpus/item['file']).read_bytes();assert hashlib.sha256(raw).hexdigest()==item['sha256']
  assert raw[:5]==b'TFRP\0'and len(raw)>=9
  version=struct.unpack_from('<I',raw,5)[0];versions[version]+=1
  if version!=1551210:continue
  metadata,tracks=read_tracks(raw)
  for side,name in enumerate(metadata['master_name']):
   if name!='mamizou':continue
   masters+=1
   if metadata['spell'][side]!=0:continue
   words=tracks[side]
   casts=[i for i,w in enumerate(words)if w&96==96 and(i==0 or words[i-1]&96!=96)]
   tags=[i for i,w in enumerate(words)if w&128 and(i==0 or not words[i-1]&128)]
   close=[(t,max(c for c in casts if c<=t))for t in tags if any(0<=t-c<=360 for c in casts)]
   rows.append(dict(file=item['file'],sha256=item['sha256'],side=side,masters=metadata['master_name'],slaves=metadata['slave_name'],spell=metadata['spell'],frames=list(map(len,tracks)),spell_input_edges=casts,D_edges=tags,near_spell_tag=close,score=len(close)*100+min(len(casts),30)))
 rows.sort(key=lambda r:(-r['score'],min(r['frames']),r['sha256']))
 report=dict(scope=__doc__,inventory_sha256=hashlib.sha256(inventory).hexdigest(),files_verified=len(data['files']),versions=dict(versions),current_Mamizou_master_slots=masters,spellA_metadata_slots=len(rows),rows=rows,tool_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
 with a.output.open('x',encoding='utf8')as f:f.write(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
 print(json.dumps({k:v for k,v in report.items()if k not in['rows','scope']},ensure_ascii=True));return 0
if __name__=='__main__':raise SystemExit(main())
