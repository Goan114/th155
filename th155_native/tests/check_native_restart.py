"""Check same-VM match restart and a separate retail fresh-entry state trace.

The first match still enters at calibrated count861. The original fresh trace
starts at87,so this does not claim original startup counts0..86 or full pixels.
"""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from replay_info import read_tracks


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def load(path):return json.loads(path.read_text('utf8'))


def overlay(assets,destination):
    destination.mkdir()
    for source in assets.iterdir():
        # Tests start from declared fixture preferences,not mutable user output.
        if source.is_file()and source.name not in ['battle_host.nut','native-session.nut','system.dat','score.dat','config.ini']:
            os.link(source,destination/source.name)
    (destination/'native-session.nut').write_bytes((assets/'native-session.nut').read_bytes())


@contextmanager
def running(core,assets,inputs,error):
    with error.open('wb')as log:
        proc=subprocess.Popen([str(core),str(assets),str(inputs),'--state'],stdout=subprocess.PIPE,stderr=log)
        try:yield proc
        finally:
            if proc.poll()is None:proc.kill()
            proc.wait();proc.stdout.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets',type=Path,default=ROOT/'build/native/restart-assets')
    parser.add_argument('--core',type=Path,default=ROOT/'build/native/select-battle.exe')
    parser.add_argument('--window',type=Path,default=ROOT/'build/native/restart-window.exe')
    parser.add_argument('--original',type=Path,default=ROOT/'artifacts/restart104-original-entry.json')
    parser.add_argument('--summary',type=Path,required=True)
    parser.add_argument('--third-match',action='store_true',help='continue confirmations into a third match and exercise intro skip')
    parser.add_argument('--config',action='store_true',help='also require the full replay preference table to survive every world replacement')
    parser.add_argument('--title-parent',action='store_true',help='require the reconstructed retained title below selection')
    parser.add_argument('--audio',action='store_true',help='require SE requests and stable live bank counts after second/third worlds')
    parser.add_argument('--session-entry',help='explicit prepared calibrated entry for packages whose default starts at boot/title')
    parser.add_argument('--fresh-only',action='store_true',help='stop after the original fresh-world component comparison')
    args=parser.parse_args();assets=args.assets.resolve();core=args.core.resolve();window=args.window.resolve()
    for name,pin in load(assets/'manifest.json').items():
        if sha(assets/name)!=pin:raise ValueError('asset changed: '+name)
    original=load(args.original)
    if original['original_exe_sha256']!='fc6708094b53afa3c00584ecb6e9be14bbf57c2fcd568ef8017af27f8b8ee1f8'or not original['read_only']:
        raise ValueError('fresh trace provenance changed')
    if [r['round']['count']for r in original['rows']]!=list(range(87,951)):
        raise ValueError('fresh original trace must cover87..950 without gaps')
    with tempfile.TemporaryDirectory(dir=ROOT/'artifacts')as directory:
        work=Path(directory).resolve();component=work/'fresh';overlay(assets,component)
        (component/'battle_host.nut').write_text('''
local create=dofile("/battle_world.nut"),world=create();
::AdvanceLocalBattle <- dofile("/session_host.nut")(world,create);
local selected=menu.character_select,ui=NativeUI;
loop.End();selected.Suspend();sound.PreLoadBGM(101);
world=create.call(getroottable(),{count=0,seed=9534,fade=world.fade});
::AdvanceLocalBattle=function(l,r,f){world.step(l,r,f);world.fade.update();return "fresh";};
collectgarbage();
if(selected!=menu.character_select || ui!=NativeUI)
    throw "fresh component replaced shared services";
''','ascii')
        inputs=work/'inputs.txt';inputs.write_text('0 0 60\n'*950,'ascii');error=work/'error.log'
        expected={r['round']['count']:r for r in original['rows']};compared=0;words=0
        with running(core,component,inputs,error)as proc:
            for line in proc.stdout:
                _,raw=line.rstrip().split(b'\t');state=json.loads(raw);tick=state['tick']
                if tick not in expected:continue
                row=expected[tick]
                for key,value in row['round'].items():
                    if state['round'][key]!=value:raise ValueError(f'fresh{tick} round.{key}: {state["round"][key]} != {value}')
                    words+=len(value)if isinstance(value,list)else 1
                for side,wanted in enumerate(row['fighters']):
                    p=state['fighters'][side]['primary']
                    actual=['master'if p[5]==1-side else'slave',*p[:5],*p[6:]]
                    for index,(got,want)in enumerate(zip(actual,wanted,strict=True)):
                        equal=struct.pack('<f',got)==struct.pack('<f',want)if 1<=index<=5 else got==want
                        if not equal:raise ValueError(f'fresh{tick} p{side}.{index}: {got} != {want}')
                        words+=1
                compared+=1
            if proc.wait():raise ValueError(error.read_text(errors='replace')[-2000:])
        if compared!=864:raise ValueError('incomplete fresh trace comparison')
        fresh_report=dict(passed=True,original_frames=compared,scalar_values=words,
            assets_manifest_sha256=sha(assets/'manifest.json'),core_sha256=sha(core),scope='Fresh world component,not default boot or title timing')
        args.summary.with_suffix('.fresh.json').write_text(json.dumps(fresh_report,indent=2)+'\n','utf8')
        if args.fresh_only:
            args.summary.write_text(json.dumps(fresh_report,indent=2)+'\n','utf8')
            print(f'PASS: {compared} original fresh frames/{words} scalar values; no session/window acceptance')
            return
        # Genuine first-match result and original selection BeginBattle/Fade.
        # Repeat the known battle inputs in the newly created world; no scene
        # pop,win flag,life or recorder intervention is used by this case.
        replay=ROOT/'artifacts/roundmatch68.rep';_,tracks=read_tracks(replay.read_bytes())
        samples=[[0,0]]+[[tracks[0][t-1],tracks[1][t-1]]if t<6813 else[16 if t in[7040,7120]else 0,0]for t in range(863,7541)]
        for t in [7370,7380,7390,7400,7410,7490,7510]:samples[t-862]=[16,0]
        for t in [7420,7430,7440,7450,7460]:samples[t-862]=[0,16]
        for absolute in range(7541,16101 if args.third_match else 15201):
            tick=max(0,absolute-7543)
            samples.append([tracks[0][tick-1],tracks[1][tick-1]]if 0<tick<6813 else[16 if tick>=7040 and (tick-7040)%80==0 else 0,0])
        inputs.write_text(''.join(f'{a} {b} 60\n'for a,b in samples),'ascii')
        session=work/'session';overlay(assets,session)
        source=(session/'native-session.nut').read_bytes()
        (session/'native-session.nut').write_bytes(b'local s=(function(){'+source+b'})();s.save_mode=0;return s;')
        session_entry=args.session_entry or 'battle_host.nut'
        if Path(session_entry).name!=session_entry:raise ValueError('session entry must name a prepared root file')
        (session/'battle_host.nut').write_bytes((assets/session_entry).read_bytes()+(ROOT/'tests/restart_session_probe.nut').read_bytes())
        transitions=[];phase=None;restarts=0;menus=0;updates=0;new_metadata=None;new_matches=[];third_ready_tick=None;audio_worlds=[];last_audio=None
        with running(core,session,inputs,error)as proc:
            for index,line in enumerate(proc.stdout):
                wire,raw=line.rstrip().split(b'\t');meta=json.loads(wire);state=json.loads(raw);updates+=1
                if index==0 and meta['depth']!=(3 if args.title_parent else 2):raise ValueError('initial retained parent stack differs')
                if not meta['same_parent']:raise ValueError('parent/cursor/UI instance changed')
                if args.config and meta['replay_options']!=[0,1,False,False]:raise ValueError('session replay preferences changed across worlds')
                if args.audio:
                    last_audio=meta['audio_stats']
                    if last_audio is None or not last_audio['players']:raise ValueError('session did not retain live audio banks')
                if meta['kind']!=phase:
                    transitions.append(dict(input=index+1,kind=meta['kind'],tick=state['tick'],round_state=state['round']['state']))
                    phase=meta['kind']
                if phase=='menu':
                    menus+=1
                    if state['objects']or state['talk']['active']or state['talk']['objects']:
                        raise ValueError('objects/dialogue survived world termination')
                    if meta['depth']!=(2 if args.title_parent else 1):raise ValueError('parent did not become top scene')
                if phase=='new':
                    if args.audio:audio_worlds.append(meta['audio_stats'])
                    restarts+=1;new_metadata=meta['metadata']
                    new_matches.append(new_metadata)
                    if state['tick']!=0 or state['round']['round']!=0 or state['round']['win']!=[0,0]or state['round']['time']!=8910:
                        raise ValueError('new world retained old round state')
                    if meta['recorded']!=[0,0]or not meta['old_fighter_released']or not meta['old_scene_released']:
                        raise ValueError('old world/recorder survived replacement')
                    if any(p['primary'][10:12]!=[9999,1000]for p in state['fighters']):raise ValueError('new resources not reset')
                if restarts and meta['recorded']!=[state['tick']]*2:raise ValueError('fresh recorder not aligned with fresh logic count')
                if restarts==2 and state['round']['state']==4 and third_ready_tick is None:third_ready_tick=state['tick']
            if proc.wait():raise ValueError(error.read_text(errors='replace')[-2000:])
        expected=['battle','menu','new','battle','menu']+(['new','battle']if args.third_match else[])
        if updates!=len(samples)or restarts!=(2 if args.third_match else 1)or [t['kind']for t in transitions]!=expected:
            raise ValueError('two matches did not complete through the retained parent: '+str(transitions))
        if args.third_match and(third_ready_tick is None or third_ready_tick>=261):raise ValueError('third match did not exercise early intro skip')
        if args.audio and(not last_audio['requests']or (args.third_match and audio_worlds[0]['players']!=audio_worlds[1]['players'])):
            raise ValueError('SE bank lifetime or command flow differs across worlds')
        new_metadata=new_matches[0]
        if new_metadata['background_id']!=1 or new_metadata['bgm_id']!=101:raise ValueError('stage family/music restore changed actual selection')
        saved=sorted((session/'replay').rglob('*.rep'));saved_reports=[]
        if len(saved)!=2:raise ValueError('both complete matches must save distinct replay files')
        for path in saved:
            metadata,recorded=read_tracks(path.read_bytes());fresh=metadata['seed']==new_metadata['seed']
            if fresh:
                # The seed changes victory-message choice/length,so the second
                # conversation gets repeated fresh confirmation presses.
                n=len(recorded[0]);start=7544-862
                wanted=[[v[side]for v in samples[start:start+n]]for side in [0,1]]
            else:
                n=len(recorded[0]);wanted=[[0]*861+[v[side]for v in samples[:n-861]]for side in [0,1]]
            if recorded!=wanted:
                differences=[(side,i+1,a,b)for side in [0,1]for i,(a,b)in enumerate(zip(recorded[side],wanted[side],strict=True))if a!=b]
                raise ValueError('recorded tracks differ from per-world inputs: '+str((metadata['seed'],differences[:3])))
            if fresh:
                for key in ['seed','master_name','slave_name','master_color','slave_color','spell','background_id','bgm_id','game_mode']:
                    if metadata[key]!=new_metadata[key]:raise ValueError('new replay lost '+key)
            saved_reports.append(dict(sha256=sha(path),seed=metadata['seed'],track_lengths=[len(t)for t in recorded],fresh=fresh))
        args.summary.with_suffix('.session.json').write_text(json.dumps(dict(passed=True,session_entry=session_entry,
            session_entry_sha256=sha(assets/session_entry),updates=updates,transitions=transitions,replays=saved_reports,
            scope='Calibrated retained-parent session;separate from default boot and renderer'),indent=2)+'\n','utf8')
        # Render the uninstrumented production scripts,including NEW reset.
        production=work/'production';overlay(assets,production)
        (production/'battle_host.nut').write_bytes((assets/session_entry).read_bytes())
        (production/'native-session.nut').write_bytes((session/'native-session.nut').read_bytes())
        renderer_preferences_sha256=sha(production/'native-session.nut')
        draw_inputs=work/'draw.txt';draw_inputs.write_text(''.join(f'{a} {b} 60\n'for a,b in samples[:7738]),'ascii')
        result=subprocess.run([str(window),str(production),'--offscreen','--inputs',str(draw_inputs)],capture_output=True,timeout=90)
        if result.returncode:raise ValueError(result.stderr.decode(errors='replace')[-2000:])
        runtime=json.loads(result.stdout)
        if runtime['updates']!=7738 or runtime['logic_tick']!=1056 or runtime['frames_with_missing_visuals']or runtime['battle_ended']:
            raise ValueError('fresh native window failed: '+str(runtime))
    report=dict(passed=True,first_version_complete=False,whole_scene_pixel_exact=False,
        scope='Optional calibrated count861 entry; actual first result -> original select/Fade -> genuinely fresh count0 second match -> second result and retained menu. Fixed teams,palettes,spell0,stage1. Fresh original state comparison is a separate component with seed9534,not same-input original menu timing.',
        fresh_original_frames=compared,fresh_original_scalar_values=words,original_trace_sha256=sha(args.original),
        original_exe_sha256=original['original_exe_sha256'],original_observer_sha256=original['observer_sha256'],
        session_updates=updates,menu_frames=menus,transitions=transitions,new_metadata=new_metadata,
        third_match_exercised=args.third_match,new_matches=new_matches,third_match_ready_tick=third_ready_tick,
        config_replay_preferences_retained=args.config,config_preference_samples=updates if args.config else 0,
        retained_title_parent=args.title_parent,
        audio_exercised=args.audio,audio_world_entries=audio_worlds,audio_final=last_audio,
        old_fighter_and_scene_collected=True,same_parent_cursor_instances=14,saved_replays=saved_reports,native_window=runtime,
        pins={str(p.relative_to(ROOT)):sha(p)for p in [core,window,assets/'manifest.json',assets/'visuals.bin',replay]},
        sources={str(p.relative_to(ROOT)):sha(p)for p in [ROOT/'src'/n for n in ['battle_host.nut','battle_world.nut','session_host.nut','gauge_host.nut','parent_select.nut','round_host.nut','replay_host.nut','player_free.nut','select_host.nut','talk_host.nut','result_message.nut','native_renderer.cpp','native_window.cpp']]+[Path(__file__).resolve(),ROOT/'tests/restart_session_probe.nut',ROOT/'tools/build_local_battle.py']})
    report['session_entry']=session_entry
    report['session_entry_sha256']=sha(assets/session_entry)
    report['default_boot_entry_verified']=False
    report['renderer_uses_same_calibrated_entry_and_save_fixture']=True
    report['renderer_preferences_sha256']=renderer_preferences_sha256
    report['sources_scope']='Worktree snapshot only,not proof of compiled/loaded source identity'
    report['runtime_script_sha256']={n:sha(assets/n)for n in load(assets/'manifest.json')if n.endswith('.nut')}
    args.summary.write_text(json.dumps(report,indent=2)+'\n','utf8')
    print(f'PASS: {compared} original fresh frames/{words} scalar values; two complete matches/{updates} inputs; two independent recorder files; old world collected; native window7738 updates/no missing visuals')


if __name__=='__main__':main()
