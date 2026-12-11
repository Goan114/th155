"""Clean source build for the portable handoff; requires the pinned v140 environment."""
import argparse,concurrent.futures,hashlib,json,os,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--jobs',type=int,default=4);a=p.parse_args()
 os.chdir(ROOT);out=ROOT/'build/delivery';out.mkdir(parents=True,exist_ok=True);(ROOT/'bin').mkdir(exist_ok=True)
 check=out/'toolchain.cpp';check.write_text('#include <cstdio>\n#if _MSC_FULL_VER != 190024210 || !defined(_M_IX86)\n#error Requires VS2015 Update3 build24210 x86\n#endif\nint main(){std::printf("Compiler %d x86\\n",_MSC_FULL_VER);}\n','ascii')
 subprocess.run(['cl','/nologo','/MT','/O2',str(check),'/Fo'+str(out/'toolchain.obj'),'/Fe'+str(out/'toolchain.exe'),'/link','/nodefaultlib:OLDNAMES'],check=True)
 subprocess.run([str(out/'toolchain.exe')],check=True)
 sources=list(Path('reference/SQUIRREL3/squirrel').glob('*.cpp'))+list(Path('reference/SQUIRREL3/sqstdlib').glob('*.cpp'))
 sources += [s for s in Path('reference/bullet-2.83.7/src').rglob('*.cpp')if s.stem!='btCollisionWorldImporter']
 for folder in ['Dynamics','ConstraintSolver']:sources+=list(Path('reference/bullet-dynamics-2.83.7/src/BulletDynamics',folder).glob('*.cpp'))
 project=['battle_runtime','native_asset_io','native_audio_vm','native_fade_vm','native_text_input','native_replay_vm','native_actor_images','native_music','native_renderer','native_font_renderer','native_audio','native_input']
 sources += [Path('src',s+'.cpp')for s in project]
 sources += [Path('reference/zlib-1.2.8',s+'.c')for s in ['adler32','compress','uncompr','crc32','deflate','trees','zutil','inflate','inftrees','inffast']]
 common=['/nologo','/c','/O2','/EHsc','/MT','/DNDEBUG','/fp:strict','/FImath.h','/Ireference/SQUIRREL3/include','/Ireference/bullet-2.83.7/src','/Ireference/bullet-dynamics-2.83.7/src','/Ireference/zlib-1.2.8','/Isrc','/Ishaders','/Igenerated/shaders']
 def compile_unit(row):
  index,source=row;obj=out/(str(index)+'-'+source.stem+'.obj');flags=list(common)
  if source.stem=='btGjkEpa2':flags[flags.index('/fp:strict')]='/fp:fast'
  if source.stem=='sqstdio':flags+=['/FInative_asset_io.h']
  if source.stem=='sqstdmath':flags+=['/FIstock_random.h']
  if source.suffix=='.c':flags=['/nologo','/c','/O2','/MT','/DNDEBUG','/D_CRT_SECURE_NO_WARNINGS','/Ireference/zlib-1.2.8']
  command=['cl',*flags,str(source),'/Fo'+str(obj)];log=out/(obj.stem+'.log')
  with log.open('wb')as f:code=subprocess.run(command,stdout=f,stderr=subprocess.STDOUT).returncode
  if code:raise RuntimeError('Compile failed: '+str(source)+'; see '+str(log))
  return obj
 started=time.monotonic();objects=[]
 with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs)as pool:
  for i,obj in enumerate(pool.map(compile_unit,enumerate(sources)),1):
   objects.append(obj)
   if i%25==0:print('Compiled %d/%d'%(i,len(sources)),flush=True)
 rsp=out/'objects.rsp';rsp.write_text('\n'.join('"'+str(p)+'"'for p in objects)+'\n','utf8')
 headless=out/'headless.rsp';headless.write_text('\n'.join('"'+str(obj)+'"'for s,obj in zip(sources,objects)if s.stem not in ['native_music','native_renderer','native_font_renderer','native_audio','native_input'])+'\n','utf8')
 for source,name,libs in [(Path('tests/native_input_session.cpp'),'th155-input.exe',['winmm.lib']),(Path('src/native_window.cpp'),'th155-native.exe',['d3d11.lib','dxgi.lib','user32.lib','dsound.lib','dinput8.lib','dxguid.lib','winmm.lib'])]:
  obj=compile_unit((len(sources)+len(name),source))
  command=['link','/nologo','/out:'+str(ROOT/'bin'/name),'@'+str(headless if name=='th155-input.exe'else rsp),str(obj),*libs,'/nodefaultlib:OLDNAMES']
  subprocess.run(command,check=True)
 report=dict(compiler='VS2015 Update3 190024210 x86',floating_point='strict; btGjkEpa2 only fast',translation_units=len(sources)+2,seconds=time.monotonic()-started,executables={p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in (ROOT/'bin').glob('*.exe')})
 (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report),flush=True)
if __name__=='__main__':main()
