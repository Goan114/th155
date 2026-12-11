"""Observe actual submitted UI sprite constants and vertices, without patching them."""
import argparse,hashlib,json,os,re,struct,subprocess,tempfile
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['packet','capture','window','output']:p.add_argument('--'+name,type=lambda v:Path(v).resolve(),required=True)
 a=p.parse_args();out=a.output;assert out.is_relative_to(ROOT/'artifacts');out.mkdir()
 with tempfile.TemporaryDirectory(dir=out)as tmp:
  subprocess.run([str(a.window),str(ROOT/'build/prepared-resources'),'--offscreen','--render-packet',str(a.packet),'--capture',str(Path(tmp)/'frame.rgba')],capture_output=True,check=True,timeout=30,env={**os.environ,'TH155_UI_GPU_INPUT_TRACE':str(out/'inputs.bin')})
 b=(out/'inputs.bin').read_bytes();assert b[:8]==b'TH155UGI' and (len(b)-8)%196==0
 native=[b[i:i+196]for i in range(8,len(b),196)];original=[l for l in(a.capture/'draws.txt').read_text().splitlines()if 'stride=20 'in l];assert len(native)==len(original);checks=[]
 for ni,(n,l)in enumerate(zip(native,original)):
  oi=int(re.search(r'draw=(\d+)',l)[1]);nv=np.frombuffer(n,np.uint32,offset=20,count=20);ov=np.fromfile(a.capture/('draw-%03d-vs0.bin'%oi),np.uint32,count=20);bad=np.flatnonzero(nv!=ov)
  v=np.frombuffer(n,np.float32,offset=100).reshape(4,6)[:,[0,1,2,4,5]];offset=int(re.search(r' offset=(\d+)',l)[1]);o=np.fromfile(a.capture/('draw-%03d-vb.bin'%oi),np.float32,offset=offset,count=20).reshape(4,5)
  checks.append(dict(native=ni,original=oi,constant_words=len(bad),constant_indices=bad.tolist(),native_values=nv.view('f4')[bad].tolist(),original_values=ov.view('f4')[bad].tolist(),vertex_words=int((v.view('u4')!=o.view('u4')).sum())))
 # Resolve the actual texture indices using the production load order.
 needed={struct.unpack_from('<5I',n)[1]for n in native};textures={};index=0
 for name in ['visuals.bin','stage-simple.bin','stage-2d.bin','select-localized.bin','menu-extra.bin','replay-select.bin','story-select.bin','actor-extra.bin','story-portraits.bin','practice-ui.bin','tutorial-ui.bin','ending-ui.bin','combat-extra.bin','ending-type1.bin']:
  path=ROOT/'build/prepared-resources'/name
  if not path.exists():continue
  with path.open('rb')as f:
   assert f.read(8)==b'TH155V02';count,=struct.unpack('<I',f.read(4))
   for _ in range(count):
    w,h,fmt,size=struct.unpack('<4I',f.read(16))
    if index in needed:textures[index]=(w,h,fmt,f.read(size))
    else:f.seek(size,1)
    index+=1
 texture_checks=[]
 for ni,(n,l)in enumerate(zip(native,original)):
  tid=int(re.search(r' texture=(\d+)',l)[1]);native_id=struct.unpack_from('<5I',n)[1];w,h,fmt,raw=textures[native_id];reference=(a.capture/('texture-%03d.bin'%tid)).read_bytes();rw,rh,_,_,rfmt=struct.unpack_from('<5I',reference)
  if fmt==28:actual=np.frombuffer(raw,np.uint8).reshape(h,w,4)[:,:,[2,1,0,3]].tobytes()
  elif fmt==87:actual=raw
  else:raise ValueError('Audit requires decoded byte UI textures: '+str(fmt))
  assert rfmt==87 and (w,h)==(rw,rh)and len(actual)==len(reference)-44
  texture_checks.append(dict(draw=ni,native_texture=native_id,original_texture=tid,different_bytes=int(np.count_nonzero(np.frombuffer(actual,np.uint8)!=np.frombuffer(reference,np.uint8,offset=44)))))
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 report=dict(scope=__doc__,native_draws=len(native),original_draws=len(original),all_equal_draws=sum(not c['constant_words']and not c['vertex_words']for c in checks),draw_checks=checks,texture_checks=texture_checks,all_equal_texture_draws=sum(c['different_bytes']==0 for c in texture_checks),packet_sha256=sha(a.packet),renderer_sha256=sha(a.window),original_draw_list_sha256=sha(a.capture/'draws.txt'),verifier_sha256=sha(Path(__file__)))
 (out/'report.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps({k:v for k,v in report.items()if k!='draw_checks'}))
if __name__=='__main__':main()
