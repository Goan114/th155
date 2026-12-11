"""Isolate one selected original menu update and its rendering.

Explicit component restoration: never count as cold natural UI acceptance.
Reuse the leased bank; create only two small temporary VM data files.
"""
import argparse,hashlib,json,os,struct,subprocess,sys,tempfile
from pathlib import Path
import numpy as np
from PIL import Image
from native_replay_workspace import Lease,PRIVATE
from talk_resources import expression
from check_native_table import decode,data_only
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from check_native_select_present import values,pixels,difference
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['original','output']:p.add_argument('--'+name,type=lambda v:Path(v).resolve(),required=True)
 p.add_argument('--host-override',action='append',type=lambda v:Path(v).resolve(),default=[])
 a=p.parse_args();out=a.output;assert out.is_relative_to(ROOT/'artifacts');out.mkdir()
 capture=a.original/'reference/select-master/draw';metadata=a.original/'reference/select-master/metadata.json'
 meta=json.loads(metadata.read_text('utf8'));fields={r['label']:r for r in meta['fields']}
 assert meta['discovery_read_only']and meta['original_dll_instrumented_capture']
 assert meta['original_exe_sha256']==json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files']['th155.exe']['sha256']
 before=values(capture/'state-before.txt',fields);after=values(capture/'state-after.txt',fields)
 assert after['selection/count']==before['selection/count']+1
 restored=[];poses={}
 for r in meta['fields']:
  v=before[r['label']]
  if r['kind']=='native':poses.setdefault('/'.join(map(str,r['path'][:-1])),{'path':r['path'][:-1]})[r['path'][-1]]=v
  else:restored.append([r['kind'],r['path'],v,r['label']])
 assets=ROOT/'build/prepared-resources';work=ROOT/'sandbox/replay-worker';bank=work/'assets'
 saved={n:(bank/n).read_bytes()if(bank/n).exists()else None for n in PRIVATE}
 data={'ui-component-restore.nut':('return '+expression(restored)+';').encode('ascii'),'ui-component-poses.nut':('return '+expression(list(poses.values()))+';').encode('ascii')}
 assert all(not(bank/n).exists()for n in data)
 probe=(ROOT/'tests/select_present_probe.nut').read_bytes().replace(b'::NativeSelect <- dofile("/select_host.nut")();loop.env_stack.clear();',b'if("boot"in getroottable())boot.Terminate();loop.env_stack.clear();loop.DeleteTask(graphics.fade_task);graphics.fade_rect.alpha=0.0;graphics.fade_rect.visible=false;').replace(b'/restore.nut',b'/ui-component-restore.nut').replace(b'/poses.nut',b'/ui-component-poses.nut')
 probe=probe.replace(b'menu.character_select.Initialize(1,0);',('menu.character_select.Initialize(%d,%d);'%(before['selection/game_mode'],0)).encode())
 setup,probe=probe.split(b'\n',1)
 probe=b'local uiWarmup=0,uiNaturalAdvance=AdvanceLocalBattle;\n'+probe
 probe=probe.replace(b'::AdvanceLocalBattle=function(l,r,f){',b'::AdvanceLocalBattle=function(l,r,f){if(uiWarmup++<3){uiNaturalAdvance(l,r,f);return "null";}\nif(frame==0){'+setup+b'}')
 entry=(assets/'battle_host.nut').read_bytes()+b'\n'+probe;(out/'entry.nut').write_bytes(entry)
 keys=next(k for k in data_only(decode(ROOT/'profiles/default/system.dat'))[b'input'][b'key']if all(0<=k[n]<256 for n in [b'b0',b'down']))
 raw=bytearray(304*256);raw[keys[b'b0']]=128;raw[256+keys[b'b0']]=128
 physical=out/'physical.bin';physical.write_bytes(b'TH155INP'+struct.pack('<II',304,0)+raw)
 host_backups={}
 for host in a.host_override:
  assert host.name.endswith('.nut') and sha(bank/host.name)==json.loads((assets/'manifest.json').read_text('utf8'))[host.name]
  previous=out/('previous-'+host.name);os.link(bank/host.name,previous);host_backups[host.name]=previous
 lease=Lease(work,assets)
 try:
  for host in a.host_override:
   temporary=bank/(host.name+'.ui-component-host.tmp');assert not temporary.exists();temporary.write_bytes(host.read_bytes());temporary.replace(bank/host.name)
  settings=(assets/'native-session.nut').read_bytes()
  (bank/'native-session.nut').write_bytes(settings)
  (bank/'battle_host.nut').write_bytes(entry)
  for n in ['system.dat','score.dat']:(bank/n).write_bytes((ROOT/'profiles/default'/n).read_bytes())
  for n,b in data.items():(bank/n).write_bytes(b)
  with(out/'stdout.txt').open('wb')as stdout,(out/'stderr.txt').open('wb')as stderr:
   run=subprocess.run([str(ROOT/'bin/th155-input.exe'),str(bank),str(physical)],stdout=stdout,stderr=stderr,timeout=60)
 finally:
  for n,b in saved.items():
   target=bank/n
   if b is None:
    if target.exists():target.unlink()
   else:tmp=target.with_name(target.name+'.ui-component.tmp');assert not tmp.exists();tmp.write_bytes(b);tmp.replace(target)
  for n in data:
   target=bank/n;assert target.resolve().is_relative_to(bank.resolve())
   if target.exists():target.unlink()
  for name,previous in host_backups.items():
   temporary=bank/(name+'.ui-component-host-restore.tmp');assert not temporary.exists();os.link(previous,temporary);temporary.replace(bank/name)
  private_restored=all(sha(bank/name)==sha(previous)for name,previous in host_backups.items())and all(((bank/n).read_bytes()if(bank/n).exists()else None)==b for n,b in saved.items());lease.close()
 assert run.returncode==0,(out/'stderr.txt').read_text('cp932','replace')[-2200:]
 lines=(out/'stdout.txt').read_bytes().splitlines();assert len(lines)==304 and all(x==b'null'for x in lines[:-1])
 packet,raw=lines[-1].split(b'\t');actual=json.loads(raw);assert set(actual)=={r[3]for r in restored}
 mismatches=[]
 for name,v in actual.items():
  expected=after[name];same=struct.pack('<f',v)==struct.pack('<f',expected)if fields[name]['tag']==0x05000004 else v==expected
  if not same:mismatches.append(dict(field=name,original=expected,native=v))
 request=out/'select.packet';request.write_bytes(packet);expected=pixels(capture/'framebuffer.bin')
 with tempfile.TemporaryDirectory(prefix='render-',dir=out)as tmp:
  target=Path(tmp)/'frame.rgba';render=subprocess.run([str(ROOT/'bin/th155-native.exe'),str(assets),'--offscreen','--render-packet',str(request),'--capture',str(target)],capture_output=True,check=True,timeout=30)
  actual=np.fromfile(target,np.uint8).reshape(720,1280,4);d=np.abs(actual.astype(np.int16)-expected.astype(np.int16));mask=d[:,:,:3].any(2)
  if mask.any():Image.fromarray(np.concatenate([expected[:,:,:3],actual[:,:,:3],np.minimum(d[:,:,:3]*10,255).astype(np.uint8)],axis=1)).resize((1920,360)).save(out/'comparison.png')
  image_sha=sha(target)
 report=dict(host_overrides={host.name:sha(host)for host in a.host_override},scope=__doc__,passed=not mismatches and not d.any()and private_restored,RGB_exact=not mask.any(),RGBA_exact=not d.any(),state_fields_compared=len(restored),script_fields_compared=len(restored),state_mismatches=len(mismatches),first_state_mismatches=mismatches[:25],different_rgb_pixels=int(mask.sum()),max_rgb=int(d[:,:,:3].max()),different_alpha_pixels=int(np.count_nonzero(d[:,:,3])),max_alpha=int(d[:,:,3].max()),graphics=json.loads(render.stdout),private_files_restored=private_restored,controlled_state_restoration=True,natural_full_flow=False,metadata_sha256=sha(metadata),packet_sha256=sha(request),native_rgba_sha256=image_sha,manifest_sha256=sha(assets/'manifest.json'),driver_sha256=sha(ROOT/'bin/th155-input.exe'),renderer_sha256=sha(ROOT/'bin/th155-native.exe'),verifier_sha256=sha(Path(__file__)))
 (out/'report.json').write_bytes((json.dumps(report,indent=2)+'\n').encode());print(json.dumps(report));return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
