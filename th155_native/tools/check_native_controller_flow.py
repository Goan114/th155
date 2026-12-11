"""Cold native controller integration; late discovery/menu input while background.

Synthetic SDK providers, not real hardware or desktop focus.
"""
import argparse,hashlib,json,re,subprocess,time
from pathlib import Path
from native_replay_workspace import Lease,PRIVATE
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,v):p.write_bytes((json.dumps(v,indent=2)+'\n').encode())

PROBE=r'''
local controllerStep=AdvanceLocalBattle,controllerFrame=0;
::AdvanceLocalBattle=function(l,r,f){
    local packet=controllerStep(l,r,f);++controllerFrame;
    if(controllerFrame>FROZEN_FRAMES){
        local top=loop.GetCurrentScene();
        print("CONTROLLER_ATTACH "+json({frame=controllerFrame,
            title=top==menu.title,cursor=menu.title.cursor.val,pads=NativeInputHost.PadCount(),
            last_device=input_all.GetLastDevice(),y=input_all.y})+"\n");
    }
    return packet;
};
'''
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--assets',type=Path,default=ROOT/'build/prepared-resources')
    p.add_argument('--workspace',type=Path,default=ROOT/'sandbox/replay-worker')
    p.add_argument('--fixture',type=Path,default=ROOT/'profiles/default')
    p.add_argument('--producer',type=Path,default=ROOT/'artifacts/system-menu-input-independent-join')
    p.add_argument('--driver',type=Path,default=ROOT/'build/native/controller-flow-test.exe')
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();assert out.is_relative_to(ROOT/'artifacts');out.mkdir()
    source=json.loads((a.producer/'report.json').read_text());plan=json.loads((a.producer/'plan.json').read_text())
    physical=(a.producer/'physical.bin').resolve();entry=a.producer/'entry.nut'
    assert source['passed'] and sha(physical)==source['physical_sha256'] and sha(entry)==plan['entry_sha256']
    assert all(sha(a.fixture/n)==pin for n,pin in plan['fixture_sha256'].items())
    boot=entry.read_bytes()+PROBE.replace('FROZEN_FRAMES',str(source['frames'])).encode()
    (out/'entry.nut').write_bytes(boot)
    bank=a.workspace.resolve()/'assets'
    before={name:(bank/name).read_bytes() if(bank/name).exists()else None for name in PRIVATE}
    def replace(name,raw):
        target=bank/name;assert target.resolve().parent==bank.resolve() and Path(name).name==name
        temporary=bank/(name+'.controller.tmp');assert not temporary.exists();temporary.write_bytes(raw);temporary.replace(target)
    lease=Lease(a.workspace,a.assets);started=time.monotonic()
    command=[str(a.driver.resolve()),str(bank),str(physical)]
    try:
        for n in ['system.dat','score.dat']:replace(n,(a.fixture/n).read_bytes())
        replace('battle_host.nut',boot)
        run=subprocess.run(command,capture_output=True,timeout=120)
    finally:
        for name,raw in before.items():
            if raw is None:
                target=bank/name;assert target.resolve().parent==bank.resolve()
                if target.exists():target.unlink()
            else:replace(name,raw)
        lease.close()
    restored=all(((bank/n).read_bytes()if(bank/n).exists()else None)==raw for n,raw in before.items())
    def rows(prefix):return [json.loads(line[len(prefix):].decode('cp932'))for line in run.stderr.splitlines()if line.startswith(prefix)]
    events=rows(b'DUEL_EVENT ');states=rows(b'DUEL_STATE ');attachment=rows(b'CONTROLLER_ATTACH ')
    errors=re.findall(rb'AN ERROR HAS OCCUR(?:E|RE)D \[([^\r\n]*)\]',run.stderr)
    summary=json.loads(run.stdout.decode())if run.stdout.strip().startswith(b'{')else None
    checks=dict(process=run.returncode==0,no_VM_error=not errors,driver_input_bytes=bool(summary and summary['passed']and summary['all_frozen_320_byte_inputs_equal']),
        completed_frozen_updates=bool(summary and summary['frozen_updates']==source['frames']),
        background_controller_updates=bool(summary and summary['background_controller_updates']==16),
        separate_devices_joined=any(s.get('selection_device_ids')==[-1,0]for s in states),
        battle_entered=any(e.get('scene')=='battle'for e in events),
        returned_to_title=bool(events and events[-1].get('scene')=='title'and events[-1].get('live_count')==0),
        appended_controller_seen=len(attachment)==16 and all(r['pads']==2 and r['title']for r in attachment),
        appended_controller_menu_input=any(r['last_device']==1 and r['y']>0 for r in attachment)and any(r['last_device']==1 and r['y']<0 for r in attachment),
        appended_controller_moves_cursor=len({r['cursor']for r in attachment})>1,
        private_files_restored=restored,fixture_unchanged=all(sha(a.fixture/n)==pin for n,pin in plan['fixture_sha256'].items()))
    report=dict(passed=all(checks.values()),scope=__doc__,checks=checks,command=command,summary=summary,
        elapsed_seconds=time.monotonic()-started,exitcode=run.returncode,errors=[e.decode('cp932','replace')for e in errors],
        source_producer=str(a.producer),source_plan_sha256=sha(a.producer/'plan.json'),source_report_sha256=sha(a.producer/'report.json'),physical_sha256=sha(physical),
        source_entry_sha256=sha(entry),entry_sha256=sha(out/'entry.nut'),driver_sha256=sha(a.driver),
        verifier_sha256=sha(__file__),fixture_sha256=plan['fixture_sha256'],manifest_sha256=sha(a.assets/'manifest.json'),
        provider_source_sha256=sha(ROOT/'src/native_input.cpp'),XInput_source_sha256=sha(ROOT/'src/native_xinput.h'),
        fixture_header_sha256=sha(ROOT/'tests/native_xinput_fixture.h'),driver_source_sha256=sha(ROOT/'tests/native_controller_flow.cpp'),
        event_count=len(events),state_count=len(states),scene_events=[e for e in events if e.get('scene')in['title','select','pause']],attachment=attachment,
        full_resource_copy=False,battle_state_restored=False,original_process_or_pixels_compared=False,
        limits=['Synthetic DirectInput/XInput/focus providers; no real hardware or desktop input is accessed.',
        'Frozen physical inputs are converted losslessly and compared byte-for-byte after actual NativeInput.poll; normal startup/selection/battle/return runs in the production VM from private initial files.',
        'Reuses the historical observer with a fixed16ms clock and suppressed font draw serialization. No actor/device/outcome writes into the VM; no same-Present/GPU or original natural flow comparison.',
        'Late second slot discovery/disconnect/reconnect and menu input occur with simulated background focus. System-task menu response is checked, not arbitrary drivers or actual Windows hotplug.'])
    write(out/'report.json',report)
    (out/'diagnostic-tail.txt').write_bytes(run.stderr[-3000:]if not report['passed']else b'')
    print(json.dumps({k:report[k]for k in ['passed','checks','summary','elapsed_seconds','errors']}))
    return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
