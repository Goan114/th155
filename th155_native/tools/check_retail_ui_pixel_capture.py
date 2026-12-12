"""Capture one original UI page in the locked, isolated Wine worker.

EXE/PAKs are read-only; diagnostic draw hooks forward original calls. Copies only
observer sources/configuration, never a resource bank. Choose a fresh output.
"""
import argparse,ast,hashlib,json,msvcrt,shutil,subprocess
from pathlib import Path
from check_retail_readonly_replay import RUN_TEMPLATE
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--output',type=lambda v:Path(v).resolve(),required=True)
 p.add_argument('--observer',default='observe_config_draw.py')
 p.add_argument('--ui-trace',action='store_true')
 p.add_argument('--full-case',action='append',default=[])
 p.add_argument('--op-only',action='store_true')
 p.add_argument('--rng-trace',action='store_true')
 p.add_argument('--serial-effects',action='store_true',help='Diagnostic only. Use the existing serial dispatch switch in the isolated process.')
 p.add_argument('--full-flow-rng',action='store_true',help='Keep tracing RNG through settings and selection instead of stopping at the title.')
 p.add_argument('--route',choices=['standard','animation','browser','local-vs','story','story-fight','story-next-stage','story-ending','practice','practice-random'],default='standard')
 p.add_argument('--select-state',action='store_true')
 p.add_argument('--select-only',action='store_true')
 p.add_argument('--prefix-draw',type=int,action='append',default=[])
 p.add_argument('--probe-uv',type=int,nargs=3)
 p.add_argument('--select-count',type=int,default=0)
 p.add_argument('--gate-rot-word',type=lambda v:int(v,0),default=0)
 p.add_argument('--uv-compact',action='store_true')
 p.add_argument('--disable-linear-raster',action='store_true')
 p.add_argument('--mesa-setup-trace',action='store_true')
 a=p.parse_args()
 assert not a.mesa_setup_trace or (a.ui_trace and a.select_only and not a.probe_uv)
 assert not a.uv_compact or a.probe_uv
 assert a.gate_rot_word==0 or (a.select_only and a.select_state and 0x3e000000<a.gate_rot_word<0x40000000)
 assert a.select_count==0 or (a.select_only and a.select_state and a.select_count>=100)
 assert a.probe_uv is None or (a.ui_trace and a.select_only and ('select-master'in a.full_case or a.uv_compact) and 0<=a.probe_uv[0]<256 and 0<=a.probe_uv[1]<1280 and 0<=a.probe_uv[2]<720)
 assert len(a.prefix_draw)<=8 and all(0<=n<256 for n in a.prefix_draw)
 out=a.output
 assert out.is_relative_to(ROOT/'artifacts');out.mkdir()
 if a.route!='standard':assert a.full_flow_rng
 if a.serial_effects:assert a.full_flow_rng
 if a.full_flow_rng:
  assert a.ui_trace and not a.op_only and not a.select_only and a.observer=='observe_ui_pixel_sequence.py'
  a.rng_trace=True
 worker=ROOT/'sandbox/retail-worker';bank=worker/'game';lock=(worker/'lease.lock').open('r+b');msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
 names=['draw-capture.serial-effects','draw-capture.packed-constants','draw-capture.mesa-setup','draw-capture.ui-uv-active','draw-capture.ui-uv-probe','draw-capture.ui-prefixes','system.dat','score.dat','config.ini','th155.exe.log','draw-capture.inject','draw-capture.timeline','draw-capture.fullscreen','draw-capture.request','draw-capture.attached','draw-capture.particles','draw-capture-addresses.txt','ui-present.trace','draw-capture.compact','draw-capture.script-clock','draw-capture.tasks','draw-capture.effects-rng','draw-capture.random-consumers','draw-capture.random-window','draw-capture.random-arm']
 if a.route=='browser':
  assert [f.name for f in (bank/'replay').iterdir()]==['phase1.rep']
  names.append('replay/phase1.rep')
  (out/'phase1.rep').write_bytes((bank/'replay/phase1.rep').read_bytes())
 before={n:(bank/n).read_bytes()if(bank/n).exists()else None for n in names}
 assert not any(before[n]is not None for n in names if n.startswith('draw-capture.')and n!='draw-capture.timeline')
 frozen=out/'frozen-tools';frozen.mkdir();pending=[a.observer];copied=set()
 while pending:
  name=pending.pop()
  if name in copied:continue
  source=ROOT/'tools'/name;assert source.is_file()and source.parent==ROOT/'tools';raw=source.read_bytes();copied.add(name);(frozen/name).write_bytes(raw)
  for node in ast.walk(ast.parse(raw)):
   mods=[node.module]if isinstance(node,ast.ImportFrom)and node.module else[n.name for n in node.names]if isinstance(node,ast.Import)else[]
   for mod in mods:
    file=mod.split('.')[0]+'.py'
    if(ROOT/'tools'/file).is_file():pending.append(file)
 for n in ['draw-capture.exe','draw-capture.dll']:shutil.copyfile(ROOT/'build/native'/('ui-pixel-capture.dll'if a.ui_trace and n=='draw-capture.dll'else n),out/n)
 source=RUN_TEMPLATE.replace('wine ./th155.exe','wine /results/draw-capture.exe spawn Z:\\\\results\\\\draw-capture.dll')
 old='python3 /results/frozen-tools/observe_retail_spellA_replay.py /results/reference --timeout 240 --observe-motion 4019'
 assert old in source;source=source.replace(old,'python3 /results/frozen-tools/'+a.observer+' /results/reference')
 assert all(n in ['select-master','config','key-config','title','title-return']for n in a.full_case)
 source=source.replace('set -eu','set -eu\nexport TH155_UI_SELECT_ROT_WORD='+str(a.gate_rot_word)+'\nexport TH155_UI_UV_COMPACT='+str(int(a.uv_compact))+'\nexport TH155_UI_SELECT_COUNT='+str(a.select_count)+'\nexport TH155_UI_SELECT_ONLY='+str(int(a.select_only))+'\nexport TH155_UI_SELECT_STATE='+str(int(a.select_state))+'\nexport TH155_UI_RNG_TITLE='+str(int(a.rng_trace))+'\nexport TH155_UI_OP_ONLY='+str(int(a.op_only or (a.rng_trace and not a.full_flow_rng)))+'\nexport TH155_UI_FULL_CASES='+','.join(a.full_case))
 source=source.replace('set -eu','set -eu\nexport TH155_UI_ROUTE='+a.route)
 if a.disable_linear_raster:source=source.replace('set -eu','set -eu\nexport LP_PERF=no_rast_linear')
 if a.mesa_setup_trace:
  shutil.copyfile(ROOT/'build/native/ui-mesa-trace/setup-trace.so',out/'setup-trace.so')
  (out/'setup-trace.shared').write_bytes(bytes(4))
  source=source.replace('set -eu','set -eu\nexport TH155_UI_MESA_SETUP=1')
  original='wine /results/draw-capture.exe spawn';assert original in source;source=source.replace(original,'LD_PRELOAD=/results/setup-trace.so TH155_SETUP_TRACE_ARM=/results/setup-trace.shared TH155_SETUP_TRACE_OUTPUT=/results/setup-trace.bin TH155_SETUP_VARIANTS=/results/setup-variants.txt '+original)
 (out/'run.sh').write_bytes(source.encode())
 podman=r'C:\Users\ZHANGBaoHang\AppData\Local\Programs\Podman\podman.exe';container='th155-main-ui-pixel-config';cmd=[podman,'run','--rm','--detach','--name',container,'--network=none','--workdir','/game','-v',str(bank)+':/game:rw','-v',str(out)+':/results:rw']
 pins=json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files']
 for n in ['th155.exe','th155.pak','th155b.pak']:cmd+=['-v',str(ROOT/'sandbox/binaries'/n)+':/game/'+n+':ro']
 if a.route in ('local-vs','story-ending','story-next-stage'):
  private_replay=out/'private-replay';private_replay.mkdir()
  cmd+=['-v',str(private_replay)+':/game/replay:rw']
 cmd+=['cc7f941f1a2d','sh','/results/run.sh'];started=False
 try:
  for n in ['system.dat','score.dat']:(bank/n).write_bytes((ROOT/'profiles/default'/n).read_bytes())
  if a.route=='story-ending':
   # Only borrow the delivered checkpoint profile. No endpoint script or tape.
   score=ROOT/'validation/ending/score.dat'
   (bank/'score.dat').write_bytes(score.read_bytes())
   (out/'checkpoint.sha256').write_text(sha(score))
  (bank/'config.ini').write_bytes(b'[updater]\r\nversion=1103\r\n')
  for n in ['draw-capture.inject','draw-capture.timeline']:(bank/n).write_bytes(b'')
  if a.ui_trace:
   (bank/'ui-present.trace').write_bytes(b'Z:\\results\\ui-present.tsv\n')
   for n in ['draw-capture.compact','draw-capture.script-clock']+(['draw-capture.tasks']if a.op_only else []):(bank/n).write_bytes(b'')
  if a.probe_uv:(bank/'draw-capture.ui-uv-probe').write_text(' '.join(map(str,a.probe_uv)),'ascii')
  if a.prefix_draw:(bank/'draw-capture.ui-prefixes').write_text(' '.join(map(str,a.prefix_draw)),'ascii')
  if a.serial_effects:(bank/'draw-capture.serial-effects').touch()
  if a.full_flow_rng:(bank/'draw-capture.packed-constants').touch()
  if a.rng_trace:
   assert a.ui_trace
   (out/'rng').mkdir()
   for n in ['draw-capture.effects-rng','draw-capture.random-consumers','draw-capture.random-window']:(bank/n).write_bytes(b'')
   (bank/'draw-capture.random-arm').write_bytes(b'Z:\\results\\rng\n')
  plan=dict(route=a.route,scope=__doc__,command=cmd,observer=a.observer,frozen_tools={n:sha(frozen/n)for n in sorted(copied)},binaries={n:sha(out/n)for n in ['draw-capture.exe','draw-capture.dll']},original_files={n:pins[n]['sha256']for n in ['th155.exe','th155.pak','th155b.pak']},source_sha256=sha(Path(__file__)),rng_trace=a.rng_trace,full_flow_rng=a.full_flow_rng,serial_effects=a.serial_effects,select_only=a.select_only,target_select_count=a.select_count,gate_rot_word=a.gate_rot_word,uv_compact=a.uv_compact,backend_controls={'LP_PERF':'no_rast_linear'}if a.disable_linear_raster else{},prefix_draws=a.prefix_draw,probe_uv=a.probe_uv,temporary_pipeline_probe=bool(a.probe_uv),mesa_setup_trace=a.mesa_setup_trace,mesa_observer_sha256=sha(out/'setup-trace.so')if a.mesa_setup_trace else None,select_state=a.select_state,op_only=a.op_only,full_cases=a.full_case,full_resource_copy=False,clock_or_state_overrides=a.serial_effects)
  (out/'plan.json').write_bytes((json.dumps(plan,indent=2)+'\n').encode());r=subprocess.run(cmd,capture_output=True,timeout=30);(out/'start.txt').write_bytes(r.stdout+r.stderr);assert r.returncode==0,r.stderr;started=True
  r=subprocess.run([podman,'wait',container],capture_output=True,timeout=1000 if a.route in ('local-vs','story-next-stage','story-ending') else 240);(out/'wait.txt').write_bytes(r.stdout+r.stderr)
 finally:
  if started:
   q=subprocess.run([podman,'ps','--format','{{.Names}}'],capture_output=True,timeout=15)
   if container in q.stdout.decode().splitlines():subprocess.run([podman,'stop','--time','5',container],capture_output=True,timeout=20)
  for n,raw in before.items():
   dst=bank/n;assert dst.resolve().is_relative_to(bank.resolve())
   if raw is None:
    if dst.exists():dst.unlink()
   else:temp=dst.with_name(dst.name+'.ui-pixel.tmp');assert not temp.exists();temp.write_bytes(raw);temp.replace(dst)
  restored=all(((bank/n).read_bytes()if(bank/n).exists()else None)==raw for n,raw in before.items());lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1);lock.close();(out/'worker-restored.json').write_bytes((json.dumps(dict(private_files_restored=restored))+'\n').encode())
 report=out/'reference/capture.json';passed=report.exists()and ((out/'reference/draw/complete.txt').exists()or bool(json.loads(report.read_text('utf8')).get('capture_complete')))and restored;print(json.dumps(dict(capture_complete=passed,private_files_restored=restored)));return 0 if passed else 1
if __name__=='__main__':raise SystemExit(main())
