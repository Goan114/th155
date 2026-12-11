"""Compare captured original Mesa setup outputs with observed C++ UI setup.

Pair by vertex/UV inputs only. Coefficients never select the matching row and
are never assigned to the renderer. This is a component audit, not natural UI acceptance.
"""
import argparse,hashlib,itertools,json,struct
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['native','original','output']:p.add_argument('--'+name,type=lambda v:Path(v).resolve(),required=True)
 a=p.parse_args();assert not a.output.exists();nb=a.native.read_bytes();ob=a.original.read_bytes();assert nb[:8]==b'TH155UIT'and ob[:8]==b'TH155LPS';assert (len(nb)-8)%84==0 and (len(ob)-8)%368==0;assert (len(ob)-8)//368<2048
 original=[]
 for i in range((len(ob)-8)//368):
  r=ob[8+i*368:8+(i+1)*368];head=struct.unpack_from('<4I',r);key=struct.unpack_from('<16I',r,16);n=head[3];offset=(key[0]&65535)-n*4;assert 1<=n<=2 and 0<=offset<64
  inputs=[struct.unpack_from('<I',r,16+offset+j*4)[0]for j in range(n)];slots=[j for j,d in enumerate(inputs)if(d>>4&15)==3]
  if len(slots)!=1:continue
  slot=slots[0];source=inputs[slot]>>8&255;assert source<=2;v=np.frombuffer(r,np.float32,offset=80,count=36).reshape(3,3,4);points=np.concatenate([v[:,0,:2],v[:,source,:2]],axis=1);co=np.frombuffer(r,np.float32,offset=224,count=36).reshape(3,3,4);coeff=np.concatenate([co[1,slot+1,:2],co[2,slot+1,:2],co[0,slot+1,:2]]);original.append((i,points,coeff))
 checks=[];perms=list(itertools.permutations(range(3)))
 for i in range((len(nb)-8)//84):
  r=nb[8+i*84:8+(i+1)*84];draw,tri,count=struct.unpack_from('<3I',r);v=np.frombuffer(r,np.float32,offset=12,count=18);points=v[:12].reshape(3,4).copy();points[:,0]=(points[:,0].astype('f8')*640+640).astype('f4');points[:,1]=(points[:,1].astype('f8')*-360+360).astype('f4');best=None
  for oi,ov,oc in original:
   for perm in perms:
    delta=np.abs(points.astype('f8')-ov[list(perm)]);score=float(max(delta[:,:2].max()/1280,delta[:,2:].max()))
    if best is None or score<best[0]:best=(score,oi,perm,ov,oc)
  assert best is not None
  score,oi,perm,ov,oc=best;input_bad=np.argwhere(points.view('u4')!=ov[list(perm)].view('u4'));bad=np.flatnonzero(v[12:].view('u4')!=oc.view('u4'))
  row=dict(draw=draw,triangle=tri,original_row=oi,scaled_input_distance=score,permutation=perm,input_word_differences=len(input_bad),coefficient_word_differences=len(bad))
  if len(input_bad)or len(bad):row.update(native_vertex=points.tolist(),original_vertex=ov.tolist(),native_coefficients=v[12:].tolist(),original_coefficients=oc.tolist())
  checks.append(row)
 passed=bool(checks)and all(c['input_word_differences']==c['coefficient_word_differences']==0 for c in checks)
 report=dict(passed=passed,scope=__doc__,triangles=len(checks),exact_input_triangles=sum(c['input_word_differences']==0 for c in checks),exact_coefficient_triangles=sum(c['coefficient_word_differences']==0 for c in checks),checks=checks,native_sha256=sha(a.native),original_sha256=sha(a.original),verifier_sha256=sha(Path(__file__)),reference_coefficients_assigned=False)
 a.output.write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps({k:v for k,v in report.items()if k!='checks'}));return 0 if passed else 1
if __name__=='__main__':raise SystemExit(main())
