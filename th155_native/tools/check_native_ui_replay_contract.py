"""Check both production recorder paths without replacing the native device backend."""
import argparse,hashlib,json,shutil,struct,subprocess
from pathlib import Path
from replay_info import read_tracks
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['assets','driver','output']:p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();a.output.mkdir();bank=a.output/'assets';bank.mkdir()
    for name in ['native-session.nut','ce73305a.bin','title-GetVersionString.bin']:
        shutil.copyfile(a.assets/name,bank/name)
    shutil.copyfile(ROOT/'src/replay_host.nut',bank/'replay_host.nut')
    shutil.copyfile(ROOT/'tests/native_ui_replay_contract.nut',bank/'battle_host.nut')
    rows=[]
    for frame in range(130):
        keys=bytearray(256)
        if 10<=frame<45:keys[44]=128
        if 20<=frame<30:keys[1]=128
        rows.append(keys)
    physical=a.output/'physical.bin';physical.write_bytes(b'TH155INP'+struct.pack('<II',len(rows),0)+b''.join(rows))
    run=subprocess.run([str(a.driver.resolve()),str(bank.resolve()),str(physical.resolve())],capture_output=True,timeout=30)
    (a.output/'stdout.txt').write_bytes(run.stdout);(a.output/'stderr.txt').write_bytes(run.stderr)
    saved=bank/'owned.rep'
    metadata,tracks=read_tracks(saved.read_bytes())if saved.exists()else ({},[])
    expected=[(16 if 10<=i<45 else 0)|(16384 if 20<=i<30 else 0)for i in range(64)]
    coverage=dict(slot_creation=b'UI_REPLAY_SLOTS missing=true native=true manual=true'in run.stderr,
        script_completed=b'UI_REPLAY_CONTRACT passed automatic64 manual64 eof2'in run.stderr,
        no_script_errors=b'AN ERROR HAS OCCURED'not in run.stderr,actual_saved_words=tracks==[expected,[0]*64],metadata_mode=metadata.get('game_mode')==1)
    result=dict(passed=run.returncode==0 and all(coverage.values()),scope=__doc__,coverage=coverage,exit_code=run.returncode,
        driver_sha256=sha(a.driver),host_sha256=sha(bank/'replay_host.nut'),test_sha256=sha(bank/'battle_host.nut'),physical_sha256=sha(physical),saved_sha256=sha(saved)if saved.exists()else None,
        original_whole_state_compared=False,pixels_compared=False)
    (a.output/'report.json').write_text(json.dumps(result,indent=2)+'\n','utf8');print(json.dumps(result));return 0 if result['passed']else 1
if __name__=='__main__':raise SystemExit(main())
