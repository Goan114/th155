"""Bounded original idle battle capture using the existing leased retail worker."""
import argparse,ast,hashlib,json,msvcrt,shutil,subprocess
from pathlib import Path
from check_retail_readonly_replay import RUN_TEMPLATE
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--stage-switch',action='store_true',help='Controlled bg46 component only. Not natural STORY coverage.');p.add_argument('--script-clock',action='store_true');p.add_argument('--mesh-source',action='store_true');p.add_argument('--replay',type=Path,required=True);p.add_argument('--prefix-draw',type=int,action='append',default=[]);p.add_argument('--mesa-setup-trace',action='store_true');p.add_argument('--mesa-setup-draw',type=int);p.add_argument('--probe-uv',type=int,nargs=3);p.add_argument('--packed-constants',action='store_true');p.add_argument('--effect-vertices',action='store_true');p.add_argument('--effect-trace',action='store_true',help='Observe startup seed and random draws through sampled battle Presents');p.add_argument('--serial-effects',action='store_true',help='Controlled effect dispatch only, requires --effect-trace');p.add_argument('--observe-return',action='store_true');p.add_argument('--flow-counts',nargs='+',type=int,help='Multiple ascending pre-update counts in a real battle');p.add_argument('--case',choices=['idle','round1'],default='idle');p.add_argument('--target-count',type=int,default=1200);p.add_argument('--output',type=lambda v:Path(v).resolve(),required=True);a=p.parse_args();assert len(a.prefix_draw)<=8 and all(0<=i<256 for i in a.prefix_draw);out=a.output;assert out.is_relative_to(ROOT/'artifacts');out.mkdir()
 bank=ROOT/'sandbox/retail-worker/game';lock=(bank.parent/'lease.lock').open('r+b');msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
 if a.observe_return:assert a.flow_counts
 if a.flow_counts:
  assert a.case=='idle' and not any([a.stage_switch,a.probe_uv,a.mesh_source,a.script_clock,a.mesa_setup_trace])
  assert not a.prefix_draw or len(a.flow_counts)==1
  assert 0<len(a.flow_counts)<=20 and a.flow_counts[0]>0 and all(j-i>=20 for i,j in zip(a.flow_counts,a.flow_counts[1:]))
  a.packed_constants=True
 if a.effect_trace:assert a.flow_counts
 if a.serial_effects:assert a.effect_trace
 random_names=['draw-capture.effects-rng','draw-capture.random-consumers','draw-capture.random-window','draw-capture.random-arm']
 names=random_names+['draw-capture.effect-vertices','ui-present.trace','draw-capture.serial-effects','draw-capture.battle-rng','draw-capture.pending','system.dat','score.dat','config.ini','replay/phase1.rep','th155.exe.log','draw-capture.inject','draw-capture.timeline','draw-capture.request','draw-capture.attached','draw-capture.compact','draw-capture-addresses.txt','draw-capture.ui-prefixes','round-present.trace','draw-capture.background','draw-capture.mesa-setup','draw-capture.mesa-draw','draw-capture.ui-uv-probe','draw-capture.ui-uv-active','draw-capture.packed-constants','draw-capture.mesh-source','draw-capture.script-clock','draw-capture.bg46-switch']
 before={n:(bank/n).read_bytes()if(bank/n).exists()else None for n in names};started=False;podman=str(Path.home()/'AppData/Local/Programs/Podman/podman.exe');container='th155-main-idle-pixels'
 try:
  frozen=out/'frozen-tools';frozen.mkdir();pending=['observe_idle_battle_pixels.py'];copied=set()
  while pending:
   n=pending.pop()
   if n in copied:continue
   raw=(ROOT/'tools'/n).read_bytes();(frozen/n).write_bytes(raw);copied.add(n)
   for node in ast.walk(ast.parse(raw)):
    mods=[node.module]if isinstance(node,ast.ImportFrom)and node.module else[x.name for x in node.names]if isinstance(node,ast.Import)else[]
    for m in mods:
     q=m.split('.')[0]+'.py'
     if(ROOT/'tools'/q).is_file():pending.append(q)
  for n in ['draw-capture.exe','draw-capture.dll']:shutil.copyfile(ROOT/'build/native'/('ui-pixel-capture.dll'if n=='draw-capture.dll'else n),out/n)
  for n in ['system.dat','score.dat']:(bank/n).write_bytes((ROOT/'profiles/default'/n).read_bytes())
  (bank/'config.ini').write_bytes(b'[updater]\r\nversion=1103\r\n');(bank/'replay/phase1.rep').write_bytes(a.replay.read_bytes())
  for n in ['draw-capture.inject','draw-capture.timeline','draw-capture.compact']:(bank/n).write_bytes(b'')
  if not a.flow_counts:(bank/'draw-capture.background').write_bytes(b'')
  (bank/'draw-capture.bg46-switch').unlink(missing_ok=True)
  if a.stage_switch:
   assert a.case=='idle'and a.target_count==1200 and a.script_clock
   (bank/'draw-capture.bg46-switch').write_bytes(b'')
  if a.script_clock:(bank/'draw-capture.script-clock').write_bytes(b'')
  if a.mesh_source:
   assert len(a.prefix_draw)==1
   (bank/'draw-capture.mesh-source').write_bytes(b'')
  if a.effect_vertices:(bank/'draw-capture.effect-vertices').write_bytes(b'')
  if a.effect_trace:
   (out/'rng').mkdir()
   (bank/'ui-present.trace').write_bytes(b'Z:\\results\\rng\\ui.txt\n')
   (bank/'draw-capture.script-clock').write_bytes(b'')
   (bank/'draw-capture.battle-rng').write_bytes(b'')
   if a.serial_effects:(bank/'draw-capture.serial-effects').write_bytes(b'')
   for n in random_names[:-1]:(bank/n).write_bytes(b'')
   (bank/random_names[-1]).write_bytes(b'Z:\\results\\rng\n')
  if a.packed_constants:(bank/'draw-capture.packed-constants').write_bytes(b'')
  if a.probe_uv:
   assert 0<=a.probe_uv[0]<256 and 0<=a.probe_uv[1]<1280 and 0<=a.probe_uv[2]<720;(bank/'draw-capture.ui-uv-active').write_bytes(b'');(bank/'draw-capture.ui-uv-probe').write_text(' '.join(map(str,a.probe_uv)),'ascii')
  if a.mesa_setup_draw is not None:
   assert a.mesa_setup_trace and 0<=a.mesa_setup_draw<256;(bank/'draw-capture.mesa-draw').write_text(str(a.mesa_setup_draw),'ascii')
  if a.case=='round1':(bank/'round-present.trace').write_text('Z:\\results\\round-timeline.txt\n','ascii')
  if a.prefix_draw:(bank/'draw-capture.ui-prefixes').write_text(' '.join(map(str,a.prefix_draw)),'ascii')
  source=RUN_TEMPLATE.replace('wine ./th155.exe','wine /results/draw-capture.exe spawn Z:\\\\results\\\\draw-capture.dll');old='python3 /results/frozen-tools/observe_retail_spellA_replay.py /results/reference --timeout 240 --observe-motion 4019';assert old in source;source=source.replace(old,'python3 /results/frozen-tools/observe_idle_battle_pixels.py /results/reference --case %s --target-count %d'%(a.case,a.target_count)+(' --flow-counts '+' '.join(map(str,a.flow_counts)) if a.flow_counts else '')+(' --observe-return' if a.observe_return else ''));(out/'run.sh').write_bytes(source.encode())
  if a.stage_switch:
   source=source.replace('set -eu','set -eu\nexport TH155_STAGE_SWITCH=1');(out/'run.sh').write_bytes(source.encode())
  if a.mesa_setup_trace:
   shutil.copyfile(ROOT/'build/native/ui-mesa-trace/setup-trace.so',out/'setup-trace.so');(out/'setup-trace.shared').write_bytes(bytes(4));(bank/'draw-capture.mesa-setup').write_bytes(b'')
   source=source.replace('wine /results/draw-capture.exe spawn','LD_PRELOAD=/results/setup-trace.so TH155_SETUP_TRACE_ARM=/results/setup-trace.shared TH155_SETUP_TRACE_OUTPUT=/results/setup-trace.bin TH155_SETUP_VARIANTS=/results/setup-variants.txt wine /results/draw-capture.exe spawn');(out/'run.sh').write_bytes(source.encode())
  if a.probe_uv:source=source.replace('set -eu','set -eu\nexport TH155_UV_DIAGNOSTIC=1');(out/'run.sh').write_bytes(source.encode())
  command=[podman,'run','--rm','--detach','--name',container,'--network=none','--workdir','/game','-v',str(bank)+':/game:rw','-v',str(out)+':/results:rw']
  pins=json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files']
  for n in ['th155.exe','th155.pak','th155b.pak']:command+=['-v',str(ROOT/'sandbox/binaries'/n)+':/game/'+n+':ro']
  command+=['cc7f941f1a2d','sh','/results/run.sh'];(out/'plan.json').write_text(json.dumps(dict(command=command,original_versions=pins,replay_sha256=hashlib.sha256(a.replay.read_bytes()).hexdigest(),full_resource_bank_created=False,observer_sources={n:hashlib.sha256((frozen/n).read_bytes()).hexdigest()for n in copied}),indent=2)+'\n')
  q=subprocess.run(command,capture_output=True,timeout=30);(out/'start.txt').write_bytes(q.stdout+q.stderr);q.check_returncode();started=True
  q=subprocess.run([podman,'wait',container],capture_output=True,timeout=900 if a.flow_counts else 240);(out/'wait.txt').write_bytes(q.stdout+q.stderr)
  q.check_returncode()
  # The DLL finishes readback before the observer validates the Present.
  # A completed texture alone can still be an invalid FPS or state pair.
  if (out/'observer-exit.txt').read_text().strip()!='0':
   raise RuntimeError((out/'observer-stderr.txt').read_text(errors='replace'))
  for case in map(str,a.flow_counts or [a.case]):
   ref=out/'reference'/case
   if not (ref/'draw/complete.txt').is_file() or not json.loads((ref/'metadata.json').read_text('utf8')).get('capture_complete'):
    raise RuntimeError('Observer did not validate capture')
 finally:
  if started:
   q=subprocess.run([podman,'ps','--format','{{.Names}}'],capture_output=True,timeout=15)
   if container in q.stdout.decode().splitlines():subprocess.run([podman,'stop','--time','3',container],capture_output=True,timeout=20)
  for n,b in before.items():
   if b is None:(bank/n).unlink(missing_ok=True)
   else:(bank/n).write_bytes(b)
  restored=all(((bank/n).read_bytes()if(bank/n).exists()else None)==b for n,b in before.items());msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1);lock.close();assert restored
  (out/'private-restored.json').write_text(json.dumps(dict(private_files_restored=restored)))
if __name__=='__main__':main()
