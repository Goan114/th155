"""Cold native startup with all three writable directories initially absent."""
import argparse,hashlib,json,shutil,subprocess
from pathlib import Path
from native_replay_workspace import Lease

ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['assets','driver','output']:p.add_argument('--'+name,type=Path,required=True)
 a=p.parse_args();out=a.output.resolve();out.mkdir();(out/'verifier.py').write_bytes(Path(__file__).read_bytes())
 lease=Lease(ROOT/'sandbox/replay-worker',a.assets);moved=[];owned=[];names=['ss','replay','macro']
 try:
  for name in names:
   target=lease.bank/name;backup=lease.bank/(name+'.owned-bootstrap-backup')
   assert target.resolve().is_relative_to(lease.bank)and backup.resolve().is_relative_to(lease.bank)
   assert not backup.exists()
   if target.exists():
    assert target.is_dir();target.rename(backup);moved.append((target,backup))
   owned.append(target)
  for name in ['system.dat','score.dat']:shutil.copyfile(ROOT/'profiles/default'/name,lease.bank/name)
  (lease.bank/'battle_host.nut').write_bytes((a.assets/'battle_host.nut').read_bytes())
  command=[str(a.driver.resolve()),str(lease.bank),'--offscreen','--frames','1']
  run=subprocess.run(command,capture_output=True,timeout=90)
  (out/'stdout.txt').write_bytes(run.stdout);(out/'stderr.txt').write_bytes(run.stderr)
  created={name:(lease.bank/name).is_dir()for name in names}
  report=dict(passed=run.returncode==0 and all(created.values()),exit_code=run.returncode,created=created,
   command=command,driver_sha256=sha(a.driver),manifest_sha256=sha(a.assets/'manifest.json'),
   full_resource_copies=0,cold_process=True,battle_state_restored=False,
   graphics=json.loads(run.stdout)if run.returncode==0 else None,
   scope='Directory creation and one normal startup update; not full UI, actor or pixel acceptance.')
  (out/'report.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps(report))
  return 0 if report['passed']else 1
 finally:
  # rmdir only removes empty directories created by this run; never recursive cleanup.
  try:
   for target in owned:
    if target.is_dir():target.rmdir()
   for target,backup in moved:backup.rename(target)
  finally:lease.close()

if __name__=='__main__':raise SystemExit(main())
