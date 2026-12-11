"""Bounded same-state renderer prefixes, independent of natural-flow acceptance."""
import argparse,hashlib,json,subprocess,tempfile
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['packet','capture','window','output']:p.add_argument('--'+name,type=lambda v:Path(v).resolve(),required=True)
 a=p.parse_args();out=a.output;assert out.is_relative_to(ROOT/'artifacts');out.mkdir();r=json.loads(a.packet.read_text().split('|')[1])
 def slot(r):return int(r[24])-100 if len(r)>=27 and 100<=r[24]<118 else {-2:4,-1.5:13,-1:15,.5:16,1:17}.get(r[24]if len(r)>=27 else 0,14)
 r.sort(key=lambda r:(slot(r),r[1],r[2]));assert [r[i][19]for i in [0,9,21,29]]==[0,40,600,910];assert r[30][0]>=0 and all(x[0]==-3 for x in r[:30]);checks=[]
 # Mapping verified against original GPU constants/vertices; PAT40 has two
 # layers; PAT600's zero-alpha key and placeholder9999 produce no draw.
 for n,index in [(1,0),(3,2),(5,4),(9,8),(10,10),(18,18),(22,22),(30,23)]:
  reference=a.capture/('draw-%03d-after.bin'%index);assert reference.is_file()
  pp=out/('prefix-%d.packet'%n);pp.write_text('MENU|'+json.dumps(r[:n],separators=(',',':'))+'|0,0,0,0,0,-1,-0.0333333351,1')
  expected=np.fromfile(reference,np.uint8,offset=44).reshape(720,1280,4)[:,:,[2,1,0,3]]
  with tempfile.TemporaryDirectory(dir=out)as tmp:
   target=Path(tmp)/'frame.rgba';run=subprocess.run([str(a.window),str(ROOT/'build/prepared-resources'),'--offscreen','--render-packet',str(pp),'--capture',str(target)],capture_output=True,check=True,timeout=30)
   actual=np.fromfile(target,np.uint8).reshape(expected.shape);d=np.abs(actual.astype('i2')-expected.astype('i2'));report=dict(prefix=n,original_draw=index,rgb_pixels=int(d[:,:,:3].any(2).sum()),max_rgb=int(d[:,:,:3].max()),alpha_pixels=int(np.count_nonzero(d[:,:,3])),max_alpha=int(d[:,:,3].max()));checks.append(report);print(json.dumps(report),flush=True)
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 (out/'report.json').write_text(json.dumps(dict(scope=__doc__,checks=checks,packet_sha256=sha(a.packet),renderer_sha256=sha(a.window),verifier_sha256=sha(Path(__file__)),natural_flow_accepted=False),indent=2)+'\n','utf8')
if __name__=='__main__':main()
