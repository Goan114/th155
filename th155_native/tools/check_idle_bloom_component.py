"""Validate the original blur/extraction component against one captured stage.

Use the original local DXBC and a bounded stage image, not a restored game.
Passing this component does not accept the natural flow or whole scene.
"""
import argparse,hashlib,json,struct,subprocess,sys
from pathlib import Path
import numpy as np
from effect_shader import read_va
ROOT=Path(__file__).resolve().parents[1]
SHADERS=[(0x7ea338,1376,'e144c747315cfee4b09722be56ee4beed9b01aca630b5923c6b4e2b29133cb1b'),(0x7e4e58,2248,'61cb757840da013b009614f4eea9d1669ab2f505013c0b27b3cbd1336833826f'),(0x7eb038,548,'458d1d672b4560f0698d3a2c69f5452f7b5e5bb910ab76b42e37484f8a811a52'),(0x7e47a8,856,'bb110ac8a52684968133f83bac87b471384bddb9736d1f4d708d361687796dc0')]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--capture',type=Path,required=True);p.add_argument('--output',type=lambda v:Path(v).resolve(),required=True);p.add_argument('--windows',action='store_true');a=p.parse_args();out=a.output;assert out.is_relative_to(ROOT/'artifacts');out.mkdir()
 exe=ROOT/'sandbox/binaries/th155.exe';assert sha(exe)==json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files']['th155.exe']['sha256'];code=exe.read_bytes()
 for i,(address,size,expected)in enumerate(SHADERS):
  b=read_va(code,address,size);assert hashlib.sha256(b).hexdigest()==expected;(out/('shader%d.bin'%i)).write_bytes(b)
 stage=(a.capture/'draw-056-after.bin').read_bytes();assert struct.unpack_from('<5I',stage)==(1280,720,1,1,28)
 weights=(a.capture/'draw-058-vs0.bin').read_bytes()[:32];(out/'frame.bin').write_bytes(weights+stage[44:]);(out/'probe.exe').write_bytes((ROOT/'build/native/bloom-pixels.exe').read_bytes())
 arguments=['probe.exe','shader0.bin','shader1.bin','frame.bin','output.bin','shader2.bin','shader3.bin','--stage-black'];container='th155-main-bloom-'+out.name[-30:];podman=str(Path.home()/'AppData/Local/Programs/Podman/podman.exe')
 if a.windows:run=subprocess.run([str(out/'probe.exe'),*arguments[1:]],cwd=out,capture_output=True,timeout=30)
 else:
  script='set -eu\nXvfb :71 -screen 0 1280x720x24 >xvfb.log 2>&1 &\nwineboot -i >wineboot.log 2>&1\nwine '+' '.join(arguments)+'\n';(out/'run.sh').write_bytes(script.encode())
  command=[podman,'run','--rm','--name',container,'--network','none','-v',str(out)+':/work:rw','-w','/work','-e','DISPLAY=:71','-e','LIBGL_ALWAYS_SOFTWARE=1','-e','LP_NUM_THREADS=4','-e','WINEARCH=win32','-e','WINEPREFIX=/tmp/idle-bloom','-e','WINEDEBUG=-all','cc7f941f1a2d','sh','run.sh']
  try:run=subprocess.run(command,capture_output=True,timeout=60)
  except subprocess.TimeoutExpired:
   subprocess.run([podman,'stop','--time','2',container],capture_output=True,timeout=15);raise
 (out/'runtime.log').write_bytes(run.stdout+run.stderr);run.check_returncode();actual=np.fromfile(out/'output.bin',np.uint8).reshape(6,72,128,4)[-1];expected=np.frombuffer((a.capture/'draw-059-after.bin').read_bytes(),np.uint8,offset=44).reshape(actual.shape);d=np.abs(actual.astype('i2')-expected.astype('i2'))
 report=dict(scope=__doc__,passed=not d.any(),backend='Windows hardware'if a.windows else'Wine/Mesa reference',RGB_different_pixels=int(d[:,:,:3].any(2).sum()),RGBA_different_pixels=int(d.any(2).sum()),max_RGBA=d.max((0,1)).tolist(),mean_absolute_RGBA=d.mean((0,1)).tolist(),input_sha256=sha(out/'frame.bin'),output_sha256=sha(out/'output.bin'),probe_sha256=sha(out/'probe.exe'),source_sha256=sha(ROOT/'tests/native_bloom_pixels.cpp'),original_executable_sha256=sha(exe),full_scene_accepted=False,controlled_component_history=True,presents=96)
 (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report));return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
