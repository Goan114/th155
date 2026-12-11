"""Cold original replay with external read-only field polling; private worker restored.

Rootless offline Wine, immutable EXE/PAK mounts, no injection, VM calls, process
writes or clock replacement. Physical input navigates menus and optionally checks screenshot recovery.
"""
import argparse,hashlib,json,msvcrt,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
RUN_TEMPLATE=r'''#!/bin/sh
set -eu
exec >/results/runtime.log 2>&1
export DISPLAY=:71 WINEARCH=win32 WINEPREFIX=/tmp/th155-main-reference WINEDEBUG=-all LP_NUM_THREADS=4 PYTHONDONTWRITEBYTECODE=1
Xvfb :71 -screen 0 1320x800x24 >/results/x11.log 2>&1 &
printf 'pcm.!default { type null }\n' >/tmp/th155-main-asound.conf
export ALSA_CONFIG_PATH=/tmp/th155-main-asound.conf
wineboot -i >/results/wineboot.log 2>&1
wine reg add 'HKCU\Software\Wine\Drivers' /v Audio /d alsa /f >/dev/null
wineserver -w
wine ./th155.exe >/results/game.log 2>&1 &
game_pid=$!
status=0
python3 /results/frozen-tools/observe_retail_spellA_replay.py /results/reference --timeout 240 --observe-motion 4019 >/results/observer-stdout.txt 2>/results/observer-stderr.txt || status=$?
echo "$status" >/results/observer-exit.txt
wineserver -k
wait "$game_pid" || true
exit "$status"
'''
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):p.write_bytes((json.dumps(v,indent=2)+'\n').encode())

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--replay',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
 p.add_argument('--fixture',type=Path,default=ROOT/'profiles/default');p.add_argument('--timeout',type=int,default=300)
 p.add_argument('--stable-snapshots',action='store_true')
 p.add_argument('--observe-miko',action='store_true')
 p.add_argument('--sample-phase',type=int,choices=range(6),default=2)
 p.add_argument('--empty-profiles',action='store_true')
 p.add_argument('--invalid-replays',type=Path,help='Owned malformed-header fixture directory with report.json hashes.')
 p.add_argument('--screenshot-missing-dir',action='store_true')
 p.add_argument('--container',required=True);p.add_argument('--podman',type=Path,default=Path(r'C:\Users\ZHANGBaoHang\AppData\Local\Programs\Podman\podman.exe'))
 a=p.parse_args();out=a.output.resolve();assert out.is_relative_to(ROOT/'artifacts');out.mkdir()
 (out/'runner.py').write_bytes(Path(__file__).read_bytes())
 assert a.container.startswith('th155-main-')and all(c.isalnum()or c=='-'for c in a.container)
 worker=ROOT/'sandbox/retail-worker';bank=worker/'game';shared=ROOT/'sandbox/binaries';fixture=a.fixture.resolve()
 lock=(worker/'lease.lock').open('a+b');lock.seek(0,2)
 if not lock.tell():lock.write(b'0');lock.flush()
 lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
 names=['system.dat','score.dat','config.ini','th155.exe.log','replay/phase1.rep']
 invalid={}
 if a.invalid_replays:
  invalid=json.loads((a.invalid_replays/'report.json').read_text())['fixtures']
  for name,pin in invalid.items():
   assert Path(name).name==name and sha(a.invalid_replays/name)==pin
   names.append('replay/'+name)
 before={n:(bank/n).read_bytes()if(bank/n).exists()else None for n in names}
 saved=out/'previous-worker';saved.mkdir()
 for n,raw in before.items():
  if raw is not None:
   target=saved/n;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
 frozen=out/'frozen-tools';frozen.mkdir()
 for n in ['observe_retail_spellA_replay.py','idle_observer.py','reaction_observer.py','replay_info.py']:
  shutil.copyfile(ROOT/'tools'/n,frozen/n)
 if a.screenshot_missing_dir:shutil.copyfile(ROOT/'build/native/dialog-query.exe',out/'dialog-query.exe')
 pins=json.loads((ROOT/'evidence/version.json').read_text())['files']
 originals={n:sha(shared/n)for n in ['th155.exe','th155.pak','th155b.pak']}
 assert all(h==pins[n]['sha256']for n,h in originals.items())
 script=RUN_TEMPLATE
 old='--timeout 240 --observe-motion 4019';assert script.count(old)==1
 script=script.replace(old,'--timeout '+str(a.timeout)+' --observe-team-resources --sample-phase '+str(a.sample_phase)+(' --stable-snapshots'if a.stable_snapshots else'')+(' --observe-miko'if a.observe_miko else''))
 if a.invalid_replays:script=script.replace(' --observe-team-resources',' --malformed-replays --observe-team-resources')
 if a.screenshot_missing_dir:script=script.replace(' --observe-team-resources',' --screenshot-missing-dir --observe-team-resources')
 (out/'run.sh').write_bytes(script.replace('\r\n','\n').encode())
 command=[str(a.podman),'run','--rm','--detach','--name',a.container,'--network=none','--workdir','/game',
  '-v',str(bank)+':/game:rw','-v',str(out)+':/results:rw']
 for n in originals:command+=['-v',str(shared/n)+':/game/'+n+':ro']
 command+=['cc7f941f1a2d','sh','/results/run.sh']
 plan=dict(scope=__doc__,command=command,replay_sha256=sha(a.replay),original_files=originals,
  fixture_sha256={n:hashlib.sha256(b'').hexdigest()if a.empty_profiles else sha(fixture/n)for n in ['system.dat','score.dat']},source_fixture_sha256={n:sha(fixture/n)for n in ['system.dat','score.dat']},empty_profiles=a.empty_profiles,invalid_replays=invalid,frozen_tools={n.name:sha(n)for n in frozen.iterdir()},run_sha256=sha(out/'run.sh'),
  rootless=True,network='none',injection=False,process_writes=0,VM_calls=0,full_resource_copies=0,stable_snapshots=a.stable_snapshots,sample_phase=a.sample_phase,verifier_sha256=sha(Path(__file__)))
 write(out/'plan.json',plan);started=False
 try:
  for n in ['system.dat','score.dat','config.ini','replay/phase1.rep']:
   data=a.replay.read_bytes()if n.startswith('replay/')else(Path(r'D:\Touhou-project\Game\th155-1.21b')/n).read_bytes()if n=='config.ini'else(fixture/n).read_bytes()
   if a.empty_profiles and n in ['system.dat','score.dat']:data=b''
   target=bank/n;temp=target.with_name(target.name+'.readonly.tmp');assert not temp.exists();temp.write_bytes(data);temp.replace(target)
  for name in invalid:
   target=bank/'replay'/name;assert not target.exists();target.write_bytes((a.invalid_replays/name).read_bytes())
  run=subprocess.run(command,capture_output=True,timeout=60);(out/'start-stdout.txt').write_bytes(run.stdout);(out/'start-stderr.txt').write_bytes(run.stderr)
  assert run.returncode==0,run.stderr.decode('utf8','replace');started=True
  done=subprocess.run([str(a.podman),'wait',a.container],capture_output=True,timeout=a.timeout+160)
  (out/'wait-stdout.txt').write_bytes(done.stdout);(out/'wait-stderr.txt').write_bytes(done.stderr)
 finally:
  if started:
   # The exact owned container may already have auto-removed itself.
   running=subprocess.run([str(a.podman),'ps','--format','{{.Names}}'],capture_output=True,timeout=15)
   if a.container in running.stdout.decode().splitlines():subprocess.run([str(a.podman),'stop','--time','5',a.container],capture_output=True,timeout=20)
  ss_backup=bank/'ss.owned-error-backup'
  if ss_backup.exists():
   assert not(bank/'ss').exists();ss_backup.rename(bank/'ss')
  for n,raw in before.items():
   target=bank/n;assert target.resolve().is_relative_to(bank.resolve())
   if raw is None:
    if target.exists():target.unlink()
   else:
    temp=target.with_name(target.name+'.restore.tmp');assert not temp.exists();temp.write_bytes(raw);temp.replace(target)
  restored=all(((bank/n).read_bytes()if(bank/n).exists()else None)==raw for n,raw in before.items())
  write(out/'worker-restored.json',dict(all_private_files_restored=restored,paths=names))
  lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1);lock.close()
 report=json.loads((out/'reference/report.json').read_text());passed=report['passed']and restored
 print(json.dumps(dict(passed=passed,maxcount=report.get('maxcount'),samples=report.get('samples'),error=report.get('error'),private_files_restored=restored)))
 return 0 if passed else 1
if __name__=='__main__':raise SystemExit(main())
