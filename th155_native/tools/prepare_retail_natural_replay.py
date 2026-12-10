"""Prepare one owned,network-disabled rootless original replay reference run."""
import argparse,hashlib,json,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):
    with p.open('rb')as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def linux(p):
    p=p.resolve();assert len(p.drive)==2 and p.drive[1]==':';return '/mnt/'+p.drive[0].lower()+'/'+p.as_posix()[3:]
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['fixture','replay','output','private-game']:p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--state-dll',type=Path,help='Explicit read-only Present observer DLL; requires its actual --state-source.')
    p.add_argument('--state-source',type=Path)
    p.add_argument('--container',required=True);p.add_argument('--start',action='store_true');p.add_argument('--playback-timeout',type=int,default=900)
    p.add_argument('--playback-repeat',type=int,default=1,help='Repeat through the same process; use the stream observer with --repeat support.')
    p.add_argument('--podman-runtime',help='Owned Linux runtime directory with a separate rootless store; reuse existing images read-only')
    p.add_argument('--observer',type=Path,help='Explicit observer controller; source is frozen with the experiment')
    p.add_argument('--reuse-private',action='store_true',help='Reuse an owned private worker; archive previous observer markers/stream before starting.')
    p.add_argument('--podman-exe',type=Path,help='Windows Podman client; bypass the historical WSL machine name.')
    p.add_argument('--image',default='localhost/th16-native-replay:gl')
    a=p.parse_args();assert a.playback_timeout>0 and a.playback_repeat>0
    assert bool(a.state_dll)==bool(a.state_source),'Explicit observer DLL and source must be paired'
    state_dll=a.state_dll or ROOT/'build/native/logic3052-retail-replay-state.dll'
    state_source=a.state_source or ROOT/'tests/retail_replay_state_stream.cpp'
    assert a.output.resolve().is_relative_to(ROOT/'artifacts')and a.private_game.resolve().is_relative_to(ROOT/'sandbox')
    assert a.container.startswith('th155-main-')and all(c.isalnum()or c=='-'for c in a.container)
    a.output.mkdir();a.private_game.mkdir(exist_ok=a.reuse_private);frozen=a.output/'frozen-tools';frozen.mkdir()
    previous=[]
    if a.reuse_private:
        for name in ['retail-replay-state.tsv','retail-state-stream.attached','draw-capture.inject','draw-capture.timeline']:
            old=a.private_game/name
            if old.exists():
                archive=a.output/'previous-worker-metadata';archive.mkdir(exist_ok=True)
                previous.append(dict(name=name,sha256=sha(old),bytes=old.stat().st_size));old.rename(archive/name)
    files=json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files'];original=Path('D:/Touhou-project/Game/th155-1.21b');shared=ROOT/'sandbox/binaries'
    pins={}
    for name in ['th155.exe','th155.pak','th155b.pak']:
        path=shared/name;pin=sha(path);assert pin==files[name]['sha256'];pins[name]=dict(path=str(path),sha256=pin,mount_read_only=True)
    for name in ['system.dat','score.dat']:
        temporary=a.private_game/(name+'.prepare.tmp');shutil.copyfile(a.fixture/name,temporary);temporary.replace(a.private_game/name)
    temporary=a.private_game/'config.ini.prepare.tmp';shutil.copyfile(original/'config.ini',temporary);temporary.replace(a.private_game/'config.ini')
    (a.private_game/'replay').mkdir(exist_ok=a.reuse_private);shutil.copyfile(a.replay,a.private_game/'replay/phase1.rep')
    for name in ['observe_retail_natural_replay.py','idle_observer.py']:shutil.copyfile(ROOT/'tools'/name,frozen/name)
    if a.observer:shutil.copyfile(a.observer,frozen/'observe_retail_natural_replay.py')
    shutil.copyfile(ROOT/'build/native/draw-capture.exe',a.private_game/'draw-capture.exe');shutil.copyfile(state_dll,a.private_game/'retail-replay-state.dll')
    shutil.copyfile(state_source,a.output/'state-source.cpp')
    run='''#!/bin/sh
set -eu
exec >/results/runtime.log 2>&1
export DISPLAY=:71 WINEARCH=win32 WINEPREFIX=/tmp/th155-main-reference WINEDEBUG=-all LP_NUM_THREADS=4 PYTHONDONTWRITEBYTECODE=1
Xvfb :71 -screen 0 1320x800x24 >/results/x11.log 2>&1 &
printf 'pcm.!default { type null }\\n' >/tmp/th155-main-asound.conf
export ALSA_CONFIG_PATH=/tmp/th155-main-asound.conf
wineboot -i >/results/wineboot.log 2>&1
wine reg add 'HKCU\\Software\\Wine\\Drivers' /v Audio /d alsa /f >/dev/null
wineserver -w
wine ./draw-capture.exe spawn ./retail-replay-state.dll >/results/injector.log 2>&1 &
injector=$!
status=0
python3 /results/frozen-tools/observe_retail_natural_replay.py /results/reference >/results/observer-stdout.txt 2>/results/observer-stderr.txt || status=$?
echo "$status" >/results/observer-exit.txt
wineserver -k
wait "$injector" || true
if [ -f /game/retail-replay-state.tsv ]; then mv /game/retail-replay-state.tsv /results/retail-replay-state.tsv; fi
exit "$status"
'''
    run=run.replace('/results/reference >/results/observer-stdout.txt',f'/results/reference --playback-timeout {a.playback_timeout} >/results/observer-stdout.txt')
    if a.playback_repeat>1:run=run.replace(f'--playback-timeout {a.playback_timeout}',f'--playback-timeout {a.playback_timeout} --repeat {a.playback_repeat}')
    (a.output/'run.sh').write_text(run,'ascii',newline='\n')
    command=['wsl','-d','podman-th13-dev','--','podman','run','--rm','--detach','--name',a.container,'--network=none','--workdir','/game','-v',linux(a.private_game)+':/game:rw','-v',linux(a.output)+':/results:rw']
    if a.podman_runtime:
        runtime=a.podman_runtime;assert runtime.startswith('/tmp/th155-')and all(c.isalnum()or c in '/-_'for c in runtime)
        command[4:6]=['env','XDG_RUNTIME_DIR='+runtime,'podman','--root',runtime+'/store','--runroot',runtime+'/run','--storage-driver','overlay','--storage-opt','additionalimagestore=/home/user/.local/share/containers/storage','run']
    for name in pins:command+=['-v',linux(shared/name)+':/game/'+name+':ro']
    command+=[a.image,'sh','/results/run.sh']
    if a.podman_exe:
        assert not a.podman_runtime,'Choose one Podman backend'
        command=[str(a.podman_exe.resolve()),'run','--rm','--detach','--name',a.container,'--network=none','--workdir','/game','-v',str(a.private_game.resolve())+':/game:rw','-v',str(a.output.resolve())+':/results:rw']
        for name in pins:command+=['-v',str((shared/name).resolve())+':/game/'+name+':ro']
        command+=[a.image,'sh','/results/run.sh']
    plan=dict(scope=__doc__,command=command,original_tuple=pins,private_game=str(a.private_game.resolve()),fixture=str(a.fixture.resolve()),fixture_sha256={n:sha(a.fixture/n)for n in ['system.dat','score.dat']},replay=str(a.replay.resolve()),replay_sha256=sha(a.replay),DLL_sha256=sha(a.private_game/'retail-replay-state.dll'),DLL_source_sha256=sha(state_source),DLL_source=str(state_source),injector_sha256=sha(a.private_game/'draw-capture.exe'),frozen_tools_sha256={n.name:sha(n)for n in frozen.iterdir()},run_script_sha256=sha(a.output/'run.sh'),rootless=True,elevation_requested=False,extra_capabilities=[],other_containers_modified=False,original_files_or_scripts_modified=False)
    plan['playback_timeout_seconds']=a.playback_timeout
    plan['playback_repeat']=a.playback_repeat
    plan['private_worker_reused']=a.reuse_private;plan['previous_worker_metadata']=previous
    (a.output/'plan.json').write_text(json.dumps(plan,indent=2)+'\n','utf8');shutil.copyfile(Path(__file__),a.output/'prepare.py')
    if a.start:
        result=subprocess.run(command,capture_output=True,timeout=90);(a.output/'start-stdout.bin').write_bytes(result.stdout);(a.output/'start-stderr.bin').write_bytes(result.stderr)
        print(dict(exit_code=result.returncode,stdout=result.stdout.decode('utf8',errors='replace')));return result.returncode
    print(json.dumps(plan));return 0
if __name__=='__main__':raise SystemExit(main())
