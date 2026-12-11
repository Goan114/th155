"""Cold boot/select/battle/return with a complete system.dat and bad zlib checksum.

Reuse frozen physical inputs and read-only flow observer. No restored battle state,
new original-process comparison, GPU or pixel acceptance.
"""
import argparse,hashlib,json,re,struct,subprocess,time,zlib
from pathlib import Path
from native_replay_workspace import Lease,PRIVATE

ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

PROBE=r'''
local savedataLoad=NativeTableHost.Load;
NativeTableHost.Load=function(path,destination,option){
 local result=savedataLoad(path,destination,option);
 if(path=="system.dat" || path=="/system.dat")print("SAVEDATA_BOOT_LOAD "+path+" "+result.tostring()+"\n");
 return result;
};
'''

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--assets',type=Path,default=ROOT/'build/prepared-resources')
    p.add_argument('--workspace',type=Path,default=ROOT/'sandbox/replay-worker')
    p.add_argument('--producer',type=Path,default=ROOT/'artifacts/system-menu-input-independent-join')
    p.add_argument('--fixture',type=Path,default=ROOT/'profiles/default')
    p.add_argument('--driver',type=Path,default=ROOT/'bin/th155-input.exe');a=p.parse_args()
    out=a.output.resolve();assert out.is_relative_to(ROOT/'artifacts');out.mkdir()
    source=json.loads((a.producer/'report.json').read_text());plan=json.loads((a.producer/'plan.json').read_text())
    physical=(a.producer/'physical.bin').resolve();entry=a.producer/'entry.nut'
    assert source['passed']and sha(physical)==source['physical_sha256']and sha(entry)==plan['entry_sha256']
    assert all(sha(a.fixture/n)==pin for n,pin in plan['fixture_sha256'].items())
    good=(a.fixture/'system.dat').read_bytes();assert struct.unpack_from('<I',good)[0]==len(good)-4
    zlib.decompress(good[4:]);bad=good[:-1]+bytes([good[-1]^0xff]);corrupt=False
    try:zlib.decompress(bad[4:])
    except zlib.error:corrupt=True
    assert corrupt
    (out/'system.dat').write_bytes(bad);boot=PROBE.encode()+entry.read_bytes();(out/'entry.nut').write_bytes(boot)
    bank=a.workspace.resolve()/'assets'
    before={n:(bank/n).read_bytes()if(bank/n).exists()else None for n in PRIVATE}
    def replace(name,raw):
        target=bank/name;assert target.resolve().parent==bank.resolve()and Path(name).name==name
        temp=bank/(name+'.integrity.tmp');assert not temp.exists();temp.write_bytes(raw);temp.replace(target)
    lease=Lease(a.workspace,a.assets);started=time.monotonic();command=[str(a.driver.resolve()),str(bank),str(physical)]
    try:
        replace('system.dat',bad);replace('score.dat',(a.fixture/'score.dat').read_bytes());replace('battle_host.nut',boot)
        run=subprocess.run(command,capture_output=True,timeout=60)
    finally:
        for n,raw in before.items():
            if raw is not None:replace(n,raw)
            elif(bank/n).exists():(bank/n).unlink()
        lease.close()
    def rows(prefix):return[json.loads(line[len(prefix):].decode('cp932'))for line in run.stderr.splitlines()if line.startswith(prefix)]
    events=rows(b'DUEL_EVENT ');states=rows(b'DUEL_STATE ')
    baseline={key:json.loads((a.producer/(key+'.json')).read_text())for key in ['events','states']}
    loads=[line.decode()for line in run.stderr.splitlines()if line.startswith(b'SAVEDATA_BOOT_LOAD ')]
    updates=[int(line.split()[1])for line in run.stdout.splitlines()if line.startswith(b'DUEL_STEP ')]
    checks=dict(process=run.returncode==0,no_VM_error=not re.search(rb'AN ERROR HAS OCCUR(?:E|RE)D|CALLSTACK',run.stderr),
        all_inputs_completed=updates==list(range(1,source['frames']+1)),
        corrupted_system_loaded=bool(loads)and all(line.endswith(' true')for line in loads),
        full_state_trajectory_equal=states==baseline['states'],flow_events_equal=events==baseline['events'],
        separate_devices_joined=any(s.get('selection_device_ids')==[-1,0]for s in states),
        battle_entered=any(e.get('scene')=='battle'for e in events),
        title_teardown=bool(events and events[-1].get('scene')=='title'and events[-1].get('live_count')==0),
        private_files_restored=all(((bank/n).read_bytes()if(bank/n).exists()else None)==v for n,v in before.items()),
        fixture_unchanged=all(sha(a.fixture/n)==pin for n,pin in plan['fixture_sha256'].items()))
    report=dict(passed=all(checks.values()),scope=__doc__,checks=checks,command=command,exitcode=run.returncode,
        elapsed_seconds=time.monotonic()-started,system_loads=loads,frames=source['frames'],state_rows=len(states),event_rows=len(events),
        source_plan_sha256=sha(a.producer/'plan.json'),source_report_sha256=sha(a.producer/'report.json'),
        driver_sha256=sha(a.driver),manifest_sha256=sha(a.assets/'manifest.json'),physical_sha256=sha(physical),
        source_entry_sha256=sha(entry),entry_sha256=sha(out/'entry.nut'),system_sha256=sha(out/'system.dat'),
        verifier_sha256=sha(Path(__file__)),source_sha256=sha(ROOT/'src/native_replay_vm.cpp'),
        full_resource_banks_copied=0,frame_images=0,fixed_clock_ms=16)
    (out/'report.json').write_bytes((json.dumps(report,indent=2)+'\n').encode())
    (out/'diagnostic-tail.txt').write_bytes(run.stderr[-6000:]if not report['passed']else b'')
    print(json.dumps(dict(passed=report['passed'],checks=checks,system_loads=loads,state_rows=len(states),event_rows=len(events))))
    return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
