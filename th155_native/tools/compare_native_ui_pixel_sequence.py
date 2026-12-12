"""Compare unchanged cold-flow packets with their original captured Presents."""
import argparse,hashlib,json,subprocess,tempfile
from pathlib import Path
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['original','native','output']:p.add_argument('--'+n,type=lambda v:Path(v).resolve(),required=True)
 a=p.parse_args();out=a.output;assert out.is_relative_to(ROOT/'artifacts');out.mkdir();meta=json.loads((a.original/'reference/capture.json').read_text('utf8'));producer=json.loads((a.native/'report.json').read_text('utf8'));rows=[]
 assert producer['same_present_ready'],'Callback/clock/state timing has not been paired.'
 assert not any(c['mismatches']for c in producer.get('cursor_trajectory',{}).values()),'Cursor positions or scale are unpaired.'
 assert sha(ROOT/'build/prepared-resources/manifest.json')==producer['manifest_sha256']
 assert meta['capture_complete']and json.loads((a.original/'worker-restored.json').read_text())['private_files_restored']
 if producer.get('through'):
  names=[c['name'] for c in meta['cases']]
  meta['cases']=meta['cases'][:names.index(producer['through'])+1]
 assert [c['name']for c in meta['cases']]==list(producer['cases'])
 for c in meta['cases']:
  name=c['name'];packet=a.native/(name+'.packet');assert sha(packet)==producer['cases'][name]['packet_sha256'];ref=a.original/'reference'/name/'draw/framebuffer.bin';expected=np.frombuffer(ref.read_bytes(),np.uint8,offset=44).reshape(720,1280,4)[:,:,[2,1,0,3]]
  with tempfile.TemporaryDirectory(prefix='frame-',dir=out)as tmp:
   frame=Path(tmp)/'frame.rgba';cmd=[str(ROOT/'bin/th155-native.exe'),str(ROOT/'build/prepared-resources'),'--offscreen','--render-packet',str(packet),'--capture',str(frame)];r=subprocess.run(cmd,capture_output=True,timeout=30);(out/(name+'.stderr')).write_bytes(r.stderr);assert r.returncode==0,r.stderr
   graphics=json.loads(r.stdout);actual=np.frombuffer(frame.read_bytes(),np.uint8).reshape(720,1280,4);d=np.abs(actual.astype(np.int16)-expected.astype(np.int16));mask=d[:,:,:3].any(2);ys,xs=np.nonzero(mask);row=dict(name=name,changed_rgb_pixels=int(mask.sum()),max_rgb=int(d[:,:,:3].max()),changed_alpha_pixels=int(np.count_nonzero(d[:,:,3])),max_alpha=int(d[:,:,3].max()),bbox=[int(xs.min()),int(ys.min()),int(xs.max()),int(ys.max())]if len(xs)else None,original_sha256=sha(ref),packet_sha256=sha(packet),native_sha256=sha(frame),graphics=graphics)
   if row['changed_rgb_pixels']:
    Image.fromarray(np.concatenate([expected[:,:,:3],actual[:,:,:3],np.minimum(d[:,:,:3]*5,255).astype(np.uint8)],axis=1)).resize((1920,360)).save(out/(name+'-comparison.png'))
   rows.append(row);print(json.dumps(row),flush=True)
 rgb_passed=all(r['changed_rgb_pixels']==0 for r in rows);rgba_passed=all(r['changed_rgb_pixels']==r['changed_alpha_pixels']==0 for r in rows);channels_present=all(r['graphics']['last_missing_visual_channels']==0 for r in rows);passed=rgba_passed and channels_present;report=dict(passed=passed,passed_RGB=rgb_passed,passed_RGBA=rgba_passed,all_visual_channels_present=channels_present,scope=__doc__,rows=rows,RGB_exact=sum(r['changed_rgb_pixels']==0 for r in rows),total=len(rows),RGBA_exact=sum(r['changed_rgb_pixels']==r['changed_alpha_pixels']==0 for r in rows),producer=producer,original_instrumented=True,original_no_clock_or_state_override=not meta.get('clock_state_or_RNG_overrides',False),serial_effects=producer.get('serial_effects',False),native_controlled_initial_seed_clocks_input=True,mid_state_restored=False,particles_substituted=False,natural_task_order=producer['natural_task_order'],op_callback_schedule_replayed=producer.get('op_callback_schedule_replayed',False),cursor_callback_schedule_replayed=producer.get('cursor_callback_schedule_replayed',False),window_sha256=sha(ROOT/'bin/th155-native.exe'),verifier_sha256=sha(Path(__file__)))
 (out/'report.json').write_bytes((json.dumps(report,indent=2)+'\n').encode());return 0 if passed else 1
if __name__=='__main__':raise SystemExit(main())
