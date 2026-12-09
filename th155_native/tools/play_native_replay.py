"""Play an unchanged replay through the indexed current native title/browser path."""
import argparse,json,subprocess,sys,uuid
from pathlib import Path
from check_native_production_replay import ROOT,sha
from replay_info import read_tracks


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('replay',type=Path)
    parser.add_argument('--offscreen',action='store_true');parser.add_argument('--output',type=Path)
    parser.add_argument('--fixture',type=Path,help='Private preferences/score source;default uses the current private player profile.')
    parser.add_argument('--workspace',type=Path,default=ROOT/'sandbox/replay-worker',help='Reusable isolated resource bank; one cold game process per run')
    args=parser.parse_args();metadata,tracks=read_tracks(args.replay.read_bytes())
    if len(tracks)!=2 or not all(tracks):parser.error('Expected two nonempty replay tracks')
    # Use this checkout's current production entry,not historical evidence paths.
    assets=ROOT/'runtime/assets';driver=ROOT/'bin/th155-native.exe'
    if not(assets/'manifest.json').is_file()or not driver.is_file():parser.error('Build and configure the local runtime before playing a replay')
    fixture=args.fixture
    if fixture is None:
        fixture=assets
    from native_replay_workspace import prepare
    if not args.workspace.exists():prepare(assets,args.workspace)
    output=args.output or ROOT/'artifacts'/('native-replay-'+sha(args.replay)[:12]+'-'+uuid.uuid4().hex[:8])
    command=[sys.executable,str(ROOT/'tools/check_native_production_replay.py'),'--assets',str(assets),'--driver',str(driver),'--fixture',str(fixture.resolve()),'--replay',str(args.replay.resolve()),'--output',str(output.resolve()),'--workspace',str(args.workspace.resolve()),'--gpu','--render-every','120'if args.offscreen else'1','--timeout',str(max(240,(max(map(len,tracks))+1607)/30+60))]
    if not args.offscreen:command.append('--visible')
    if metadata.get('game_mode')in [0,1]:command.append('--original-terminal')
    print(json.dumps(dict(current_window=str(driver),current_assets=str(assets),replay_sha256=sha(args.replay),output=str(output.resolve()),manifest_sha256=sha(assets/'manifest.json'),driver_sha256=sha(driver))),flush=True)
    return subprocess.run(command,cwd=ROOT).returncode


if __name__=='__main__':raise SystemExit(main())
