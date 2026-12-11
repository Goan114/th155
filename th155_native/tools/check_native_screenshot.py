"""Bounded cold GPU Print Screen probe; one raw frame verifies PNG content."""
import argparse,hashlib,json,shutil,struct,subprocess
from pathlib import Path
from PIL import Image
from native_replay_workspace import Lease

ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['assets','driver','output']:p.add_argument('--'+name,type=Path,required=True)
 a=p.parse_args();out=a.output.resolve();out.mkdir();(out/'verifier.py').write_bytes(Path(__file__).read_bytes())
 rows=[]
 for i in range(450):
  keys=bytearray(256)
  if i==149:keys[44]=128
  if 399<=i<420 or i==449:keys[0xb7]=128
  rows.append(bytes(keys))
 physical=out/'physical.bin';physical.write_bytes(b'TH155INP'+struct.pack('<II',len(rows),0)+b''.join(rows))
 lease=Lease(ROOT/'sandbox/replay-worker',a.assets);folder=lease.bank/'ss';owned=[]
 try:
  folder.mkdir(exist_ok=True);assert not list(folder.iterdir()),'Existing snapshots retained; this probe needs the private worker ss directory empty.'
  for name in ['00001.png','00003.png']:
   path=folder/name;path.write_bytes(b'owned snapshot filename placeholder\n');owned.append(path)
  for name in ['system.dat','score.dat']:shutil.copyfile(ROOT/'profiles/default'/name,lease.bank/name)
  clock=b'::Now <- 1000;NativeWindowHost.TimeMS <- function(){return Now;};NativeWindowHost.SleepMS <- function(ms){Now+=ms;};\n'
  step=b'\nlocal screenshotAdvance=AdvanceLocalBattle;::AdvanceLocalBattle=function(l,r,f){Now+=16;return screenshotAdvance(l,r,f);};\n'
  entry=clock+a.assets.joinpath('battle_host.nut').read_bytes()+step
  (lease.bank/'battle_host.nut').write_bytes(entry);(out/'entry.nut').write_bytes(entry)
  command=[str(a.driver.resolve()),str(lease.bank),'--offscreen','--physical-inputs',str(physical),'--frames','450','--render-every','120','--capture',str(out/'final.rgba')]
  run=subprocess.run(command,capture_output=True,timeout=90);(out/'stdout.txt').write_bytes(run.stdout);(out/'stderr.txt').write_bytes(run.stderr)
  (out/'command.json').write_text(json.dumps(command,indent=2)+'\n','utf8')
  actual=sorted(p.name for p in folder.iterdir());pngs=[]
  for name in ['00002.png','00004.png']:
   path=folder/name
   if not path.exists():continue
   owned.append(path);shutil.copyfile(path,out/name);im=Image.open(path);im.load()
   pngs.append(dict(name=name,size=list(im.size),mode=im.mode,sha256=sha(path)))
  raw=(out/'final.rgba').read_bytes()if(out/'final.rgba').exists()else b''
  reference=Image.frombytes('RGBA',(1280,720),raw).convert('RGB').tobytes()if len(raw)==1280*720*4 else b''
  last=Image.open(out/'00004.png').tobytes()if(out/'00004.png').exists()else b'PNG absent'
  preserved=all((folder/name).read_bytes()==b'owned snapshot filename placeholder\n'for name in ['00001.png','00003.png'])
  report=dict(passed=run.returncode==0 and actual==['00001.png','00002.png','00003.png','00004.png']and len(pngs)==2 and all(p['size']==[1280,720]and p['mode']=='RGB'for p in pngs)and last==reference and preserved,
   exit_code=run.returncode,files=actual,images=pngs,PNG_matches_same_native_frame=last==reference,
   raw_capture_sha256=sha(out/'final.rgba')if(out/'final.rgba').exists()else None,
   driver_sha256=sha(a.driver),manifest_sha256=sha(a.assets/'manifest.json'),physical_sha256=sha(physical),
   long_hold_updates=21,expected_files=2,full_resource_copies=0,original_pixels_compared=False,
   declared_clock='16ms/update',
   seed_files_preserved=preserved,
   graphics=json.loads(run.stdout)if run.returncode==0 else None)
  (out/'report.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps(report));return 0 if report['passed']else 1
 finally:
  for path in owned:
   if path.exists():path.unlink()
  lease.close()

if __name__=='__main__':raise SystemExit(main())
