"""Render one unchanged packet against a bounded original backbuffer.

This compares rendering inputs, not natural startup or input-flow behavior.
"""
import argparse,hashlib,json,struct,subprocess,tempfile
from pathlib import Path
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['packet','reference','window','output']:p.add_argument('--'+n,type=lambda v:Path(v).resolve(),required=True)
 p.add_argument('--state-report',type=lambda v:Path(v).resolve())
 a=p.parse_args();out=a.output;assert out.is_relative_to(ROOT/'artifacts');out.mkdir()
 if a.state_report:
  state=json.loads(a.state_report.read_text('utf8'));assert state['state_mismatches']==0 and state['packet_sha256']==sha(a.packet)
 raw=a.reference.read_bytes();assert struct.unpack_from('<5I',raw)==(1280,720,1,1,87)and len(raw)==44+1280*720*4
 expected=np.frombuffer(raw,np.uint8,offset=44).reshape(720,1280,4)[:,:,[2,1,0,3]]
 with tempfile.TemporaryDirectory(prefix='frame-',dir=out)as tmp:
  target=Path(tmp)/'frame.rgba'
  r=subprocess.run([str(a.window),str(ROOT/'build/prepared-resources'),'--offscreen','--render-packet',str(a.packet),'--capture',str(target)],capture_output=True,timeout=30)
  (out/'stderr.txt').write_bytes(r.stderr);r.check_returncode();actual=np.frombuffer(target.read_bytes(),np.uint8).reshape(expected.shape)
  d=np.abs(actual.astype(np.int16)-expected.astype(np.int16));mask=d[:,:,:3].any(2);y,x=np.nonzero(mask)
  if mask.any():Image.fromarray(np.concatenate([expected[:,:,:3],actual[:,:,:3],np.minimum(d[:,:,:3]*10,255).astype(np.uint8)],axis=1)).resize((1920,360)).save(out/'comparison.png')
  report=dict(scope=__doc__,RGB_exact=not mask.any(),RGBA_exact=not d.any(),different_rgb_pixels=int(mask.sum()),max_rgb=int(d[:,:,:3].max()),different_alpha_pixels=int(np.count_nonzero(d[:,:,3])),max_alpha=int(d[:,:,3].max()),bounds=[int(x.min()),int(y.min()),int(x.max()),int(y.max())]if len(x)else None,graphics=json.loads(r.stdout),renderer_sha256=sha(a.window),packet_sha256=sha(a.packet),reference_sha256=sha(a.reference),rgba_sha256=sha(target),state_report_sha256=sha(a.state_report)if a.state_report else None,manifest_sha256=sha(ROOT/'build/prepared-resources/manifest.json'),source_renderer_sha256=sha(ROOT/'src/native_renderer.cpp'),verifier_sha256=sha(Path(__file__)),original_state_substituted_in_this_check=False,natural_flow_accepted=False)
 report['all_visual_channels_present']=report['graphics']['last_missing_visual_channels']==0;report['passed']=report['RGBA_exact']and report['all_visual_channels_present']
 (out/'report.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps(report));return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
