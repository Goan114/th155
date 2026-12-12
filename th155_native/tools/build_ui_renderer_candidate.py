"""Build one bounded renderer candidate; reuse current delivery objects."""
import hashlib,json,subprocess,argparse,shutil,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--gpu-input-trace',action='store_true');parser.add_argument('--fxc',type=Path);args=parser.parse_args()
 out=ROOT/'build/native/ui-render-candidate';out.mkdir(exist_ok=True)
 fxc=args.fxc or shutil.which('fxc')
 if not fxc:
  installed=sorted((Path(os.environ['ProgramFiles(x86)'])/'Windows Kits/10/bin').glob('*/x86/fxc.exe'));assert installed,'Provide --fxc for the installed shader compiler';fxc=installed[-1]
 shaders=out/'shaders';shaders.mkdir(exist_ok=True)
 subprocess.run([str(fxc),'/nologo','/O3','/Gis','/T','ps_4_0','/E','MenuParticlePS','/Vn','NativeMenuParticlePS','/Fh',str(shaders/'render_menu_particle_ps.h'),'src/native_render.hlsl'],cwd=ROOT,check=True)
 obj=out/'renderer.obj'
 command=['cl','/nologo','/c','/O2','/EHsc','/MT','/DNDEBUG','/fp:strict','/FImath.h','/Ireference/SQUIRREL3/include','/Ireference/bullet-2.83.7/src','/Ireference/bullet-dynamics-2.83.7/src','/Ireference/zlib-1.2.8','/Isrc','/Ibuild/native/ui-render-candidate/shaders','/Ishaders','/Igenerated/shaders','src/native_renderer.cpp','/Fo'+str(obj)]
 if args.gpu_input_trace:command.insert(1,'/DTH155_TEST_UI_GPU_INPUT_TRACE')
 subprocess.run(command,cwd=ROOT,check=True)
 objects=[Path(line.strip().strip('"'))for line in(ROOT/'build/delivery/objects.rsp').read_text('utf8').splitlines()if line.strip()]
 selected=[p for p in objects if p.stem.endswith('-native_renderer')];assert len(selected)==1
 entry,=(ROOT/'build/delivery').glob('*-native_window.obj')
 objects=[obj if p==selected[0]else p for p in objects]+[entry];assert all(p.is_file()for p in objects)
 rsp=out/'objects.rsp';rsp.write_text('\n'.join('"'+str(p)+'"'for p in objects)+'\n','utf8')
 exe=out/'native-window.exe';subprocess.run(['link','/nologo','/out:'+str(exe),'@'+str(rsp),'d3d11.lib','dxgi.lib','user32.lib','dsound.lib','dinput8.lib','dxguid.lib','winmm.lib','/nodefaultlib:OLDNAMES'],check=True)
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 (out/'build.json').write_text(json.dumps(dict(compiler='VS2015 Update3 190024210 x86',floating_point='strict; shared EPA retains its existing setting',source_sha256=sha(ROOT/'src/native_renderer.cpp'),shader_source_sha256=sha(ROOT/'src/native_render.hlsl'),shader_header_sha256=sha(shaders/'render_menu_particle_ps.h'),shader_compiler_sha256=sha(Path(fxc)),executable_sha256=sha(exe)),indent=2)+'\n')
if __name__=='__main__':main()
