"""Play unchanged replay bytes through the normal title/browser/VS production path.

Only fixture preferences and the declared clock are controlled. Telemetry wraps
existing recorder calls without changing their arguments, results or ordering.
This is functional playback coverage, not a retail state or pixel comparison.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tests'))
sys.path.insert(0, str(ROOT/'tools'))
from check_native_restart import overlay
from native_behavior_trace import SCRIPT as BEHAVIOR_SCRIPT,save_trace
from native_team_resource_trace import FIELDS as TEAM_FIELDS,DETAIL_FIELDS,script as team_script,save as save_team_trace
from replay_info import read_tracks
from check_native_table import decode,data_only
from talk_resources import expression
import re


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def original_result_target(samples,tracks,policy):
    if len(samples['RESULT_BEGIN'])!=1 or len(samples['END'])!=1:return None,False
    begin=list(map(int,samples['RESULT_BEGIN'][0]));end=list(map(int,samples['END'][0]))
    # BeginResult calls End inside the current battle update. loop.Fade pauses
    # subsequent battle updates while its30 physical updates finish.
    target=begin[1]+1
    valid=(begin[2]==32 and max(begin[4:6])>=2 and end[0]-begin[0]==policy['fade_updates']
           # The result callback can consume the last word of the shorter
           # track. Its observed End/fade and exact cursor gates still apply.
           and end[1:]==[target,32,begin[3]] and target<=min(map(len,tracks)))
    return target,valid


def original_terminal_target(samples,tracks,policy):
    if samples['RESULT_BEGIN']:
        target,valid=original_result_target(samples,tracks,policy)
        return target,valid,'result'
    # Original replay.IsFinished checks slot_offset, not all track lengths.
    # Its AddTask calls EndWithFade before the current battle update. That
    # update completes once; the next30 physical updates pause battle logic.
    if len(samples['FINISHED'])!=1 or len(samples['END'])!=1:return None,False,'eof'
    finished=list(map(int,samples['FINISHED'][0]));end=list(map(int,samples['END'][0]))
    target=len(tracks[0])
    valid=(finished[4:]==[0,0]and finished[1]+1==target
           and end[0]-finished[0]==policy['fade_updates']and end[1:]==[target,*finished[2:4]])
    return target,valid,'eof'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['assets', 'driver', 'replay', 'output']:
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--original-completion',type=Path,help='Pinned original replay/trace/terminal evidence;default requires actual EOF.')
    parser.add_argument('--mamizou-trace',action='store_true',help='Read-only callback candidate scouting; not branch acceptance.')
    parser.add_argument('--futo-trace',action='store_true',help='Read-only occult-ball hit and camera observations.')
    parser.add_argument('--jyoon-trace',action='store_true',help='Read-only owner and Shion child observations.')
    parser.add_argument('--kasen-trace',action='store_true',help='Read-only owner and referenced occult shot observations.')
    parser.add_argument('--koishi-trace',action='store_true',help='Read-only Koishi queue triplets across partner states.')
    parser.add_argument('--behavior-trace',action='store_true',help='Emit read-only semantic state keyed by actual device cursor.')
    parser.add_argument('--team-trace',action='store_true',help='Also observe typed life/regain/MP/OP/SP/maxima; requires --behavior-trace.')
    parser.add_argument('--team-detail-trace',action='store_true',help='Include team stop counters, combo, slave ban and spell state; implies --team-trace.')
    parser.add_argument('--script-state-audit',action='store_true',help='Diagnostic build only: hash all declared actor instance data slots without invoking getters.')
    parser.add_argument('--function-catalog',type=Path,help='Observe source-catalogued input entries on the actual four replay actors; stock pairing remains required.')
    parser.add_argument('--workspace',type=Path,default=ROOT/'sandbox/replay-worker',help='Reusable isolated resource bank; defaults to one shared worker instead of a per-case resource tree.')
    parser.add_argument('--fixture',type=Path,default=ROOT/'artifacts/menu262-fixture',help='Owned persistent player preferences/score;never a restored battle state.')
    parser.add_argument('--gpu',action='store_true',help='Use the stock native window/render driver and preserve production packets.')
    parser.add_argument('--visible',action='store_true',help='Show the GPU replay window instead of an offscreen render target.')
    parser.add_argument('--render-every',type=int,default=120)
    parser.add_argument('--timeout',type=float,default=180,help='Runtime deadline;retain partial logs on timeout.')
    parser.add_argument('--prepare-only',action='store_true',help='Freeze normal inputs/entry and seed private worker, without launching the game.')
    parser.add_argument('--original-result-end',action='store_true',help='Require the pinned original BeginResult -> End ->30-update fade callback,allowing a post-match recording tail.')
    parser.add_argument('--original-terminal',action='store_true',help='Require the original result callback or observed slot_offset EOF -> EndWithFade branch; preserve unequal tracks.')
    args = parser.parse_args()
    if args.team_detail_trace:args.team_trace=True
    team_fields=DETAIL_FIELDS if args.team_detail_trace else TEAM_FIELDS
    assert not args.team_trace or args.behavior_trace
    assert not args.visible or args.gpu
    assert args.render_every>0
    assert not(args.original_result_end and args.original_terminal),'Choose one explicit completion policy'
    fixture_pins={n:sha(args.fixture/n)for n in ['system.dat','score.dat']}
    metadata, tracks = read_tracks(args.replay.read_bytes())
    function_catalog=None
    if args.function_catalog:
        function_catalog=json.loads(args.function_catalog.read_text('utf8'))
        assert function_catalog['source_manifest_sha256']==sha(args.assets/'manifest.json')
    result_policy=None
    if args.original_result_end or args.original_terminal:
        assert not args.original_completion,'Choose one explicit completion policy'
        pins=json.loads((ROOT/'evidence/native_replay_browser.json').read_text('utf8'))
        source='data/script/battle/battle_replay.nut';marker='['+expression(source)+']='
        catalog=(args.assets/'actor-definitions.nut').read_text('ascii');start=catalog.find(marker);assert start>=0
        encoded=catalog[start+len(marker):].split('"',2)[1]
        target=bytes.fromhex(''.join(re.findall(r'\\x([0-9a-f]{2})',encoded))).decode('ascii')
        pin=pins['original_script_sources'][source]['sha256'];assert sha(args.assets/target.lstrip('/'))==pin
        loop_pin='a103fd138dc208a6315e77c2931166e4564c17f61585bc8fc0bd70c3a855693d'
        assert sha(args.assets/'086d0345.bin')==loop_pin
        end_pin='84ba784505d35b3db096001137e07fbd3da50fa403f7e104b638c8bfdf009e3f'
        assert sha(args.assets/'battle-end.bin')==end_pin
        result_policy=dict(original_source=source,loaded_file=target,sha256=pin,loop_sha256=loop_pin,battle_end_sha256=end_pin,fade_updates=30,original_dynamic_execution_compared=False)
        if args.original_terminal:
            recorder=pins['original_script_sources']['data/script/replay.nut']
            assert sha(args.assets/recorder['prepared_file'])==recorder['sha256']
            result_policy.update(recorder_source='data/script/replay.nut',recorder_file=recorder['prepared_file'],recorder_sha256=recorder['sha256'],finished_slot_offset=0)
    completion = None
    if args.original_completion:
        completion=json.loads(args.original_completion.read_text('utf8'))
        pins=completion['original_files']
        for key in ['match_reference','match_trace','match_replay']:
            assert sha(ROOT/pins[key]['file'])==pins[key]['sha256'], 'Original reference changed: '+key
        assert pins['match_replay']['sha256']==sha(args.replay)
        reference=json.loads((ROOT/pins['match_reference']['file']).read_text('utf8'))
        assert reference['exe_sha256']==json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files']['th155.exe']['sha256']
        assert reference['replay_sha256']==sha(args.replay) and reference['trace_sha256']==pins['match_trace']['sha256']
    args.output.mkdir()
    (args.output/'verifier.py').write_bytes(Path(__file__).read_bytes())
    lease=None
    if args.workspace:
        from native_replay_workspace import Lease,prepare
        if not args.workspace.exists():prepare(args.assets,args.workspace)
        lease=Lease(args.workspace,args.assets);bank=lease.bank
        (args.output/'workspace-helper.py').write_bytes((ROOT/'tools/native_replay_workspace.py').read_bytes())
    else:
        bank = args.output/'assets'
        overlay(args.assets, bank)
    for name in ['system.dat', 'score.dat']:
        shutil.copyfile(args.fixture/name, bank/name)
    (bank/'replay').mkdir(exist_ok=lease is not None)
    shutil.copyfile(args.replay, bank/'replay'/'phase1.rep')
    if lease:lease.archive(args.output,args.replay,args.fixture,result_policy)
    rows = []

    def idle(n):
        rows.extend([bytes(256)]*n)

    def press(key, n=20):
        value = bytearray(256)
        value[key] = 128
        rows.append(bytes(value))
        idle(n)

    preferences=data_only(decode(args.fixture/'system.dat'))
    keyboard=next(k for k in preferences[b'input'][b'key']if all(0<=k[n]<256 for n in [b'b0',b'down']))
    idle(150)
    press(keyboard[b'b0'], 299)
    for _ in range(5):
        press(keyboard[b'down'])
    press(keyboard[b'b0'], 150)
    browser_frame = len(rows)
    press(keyboard[b'b0'], max(map(len, tracks))+900)
    physical = args.output/'physical.bin'
    physical.write_bytes(b'TH155INP'+struct.pack('<II', len(rows), 0)+b''.join(rows))
    probe = br'''
local next=NativeReplayHost.Next,begin=NativeReplayHost.BeginPlay;
local steps=0,active=[0,0],begun=[false,false],frames=0,previousFlow="";
local initializeVS=vs.Initialize;
vs.Initialize=function(param){local result=initializeVS.call(this,param);
 if(REPLAY_ORIGINAL_RESULT_END && replay.GetState()==replay.PLAY){
  local beginResult=battle.BeginResult;
  battle.BeginResult=function(){
   print(format("REPLAY_RESULT_BEGIN %d %d %d %d %d %d\n",frames,battle.count,battle.state,battle.round,battle.win[0],battle.win[1]));
   return beginResult.call(this);
  };
 }
 return result;
};
local reset=replay.Reset;
replay.Reset=function(){
 if(REPLAY_BEHAVIOR_TRACE)NativeBehaviorTrace(true);
 if(begun[0] && begun[1] && replay.GetState()==replay.PLAY && replay.recorder!=null){
  foreach(side,row in NativeReplayHost.Snapshot(replay.recorder.handle))
   print(format("REPLAY_TRACK %d %d %d %d %d\n",frames,side,row[0],row[1],row[2]));
  print(format("REPLAY_END %d %d %d %d\n",frames,battle.count,battle.state,battle.round));
 }
 return reset.call(this);
};
local finished=NativeReplayHost.IsFinished;
NativeReplayHost.IsFinished=function(handle,slot){local done=finished(handle,slot);
 if(done && REPLAY_OBSERVE_EOF)print(format("REPLAY_FINISHED %d %d %d %d %d %d\n",frames,battle.count,battle.state,battle.round,slot,replay.slot_offset));
 if(done)foreach(side,row in NativeReplayHost.Snapshot(handle))
  print(format("REPLAY_TRACK %d %d %d %d %d\n",frames,side,row[0],row[1],row[2]));
 return done;};
NativeReplayHost.BeginPlay=function(handle,slot){local result=begin(handle,slot);begun[slot]=true;return result;};
NativeReplayHost.Next=function(handle){local masks=next(handle);++steps;
 foreach(side,value in masks)if(value!=0)++active[side];return masks;};
local advance=AdvanceLocalBattle,serialize=FontRenderPacket;
local scriptAuditCount=-1;
if(REPLAY_SCRIPT_STATE_AUDIT && !("NativeScriptStateAudit"in getroottable()))throw "script-state audit requires its diagnostic driver";
::FontRenderPacket=function(){
 if(!REPLAY_GPU || !(frames%REPLAY_DRAW_EVERY==0 || frames==REPLAY_FINAL_FRAME))return "[]";
 local packet=serialize();
 if(config.graphics.background!=0 && replay.GetState()==replay.PLAY && loop.GetCurrentScene()==vs &&
    stage.background!=null && "actor"in stage.background){
  local bg=stage.background.actor;
  if(bg.takeData!=null && bg.takeData.dynamic!=null){
   local image=bg.takeData.dynamic,marker=format("[-3,%d,%d,",bg.priority,bg.renderSequence);
   print(format("REPLAY_SIMPLE_BG %d %d %d %d %.9g %.9g %s %s\n",frames,stage.background.id,image.atlas,image.bank,image.width,image.height,
    (packet.find(marker)!=null).tostring(),(bg.renderSlotObject==graphics.slot.background2d_0).tostring()));
  }
 }
 return packet;
};
::AdvanceLocalBattle=function(l,r,f){Now+=16;++frames;local packet=advance(l,r,f);
 if(REPLAY_BEHAVIOR_TRACE)NativeBehaviorTrace(true);
 if(REPLAY_SCRIPT_STATE_AUDIT && replay.GetState()==replay.PLAY && "team"in battle && battle.team.len()==2 && battle.count>0 && battle.count!=scriptAuditCount){
  scriptAuditCount=battle.count;foreach(side,t in battle.team)foreach(role,a in [t.master,t.slave])NativeScriptStateAudit.Capture(a,battle.count,side,role);
 }
 if("count"in battle && "team"in battle && battle.team.len()==2){
  local flow=format("%d %d %d %d %d",battle.round,battle.state,battle.winner,battle.win[0],battle.win[1]);
  if(flow!=previousFlow){previousFlow=flow;
   print(format("REPLAY_FLOW %d %d %d %s %d %d\n",frames,battle.count,battle.time,flow,battle.team[0].life,battle.team[1].life));}
 }
 if(frames%120==0 || frames==REPLAY_BROWSER_FRAME || frames==REPLAY_FINAL_FRAME){
  print(format("REPLAY_RUN %d %d %d %d %s %s %d\n",frames,steps,active[0],active[1],begun[0].tostring(),begun[1].tostring(),replay.GetState()));
  if(replay.recorder!=null)foreach(side,row in NativeReplayHost.Snapshot(replay.recorder.handle))
   print(format("REPLAY_TRACK %d %d %d %d %d\n",frames,side,row[0],row[1],row[2]));
  if("count"in battle && "state"in battle)print(format("REPLAY_BATTLE %d %d %d\n",frames,battle.count,battle.state));
  if("team"in battle)foreach(side,team in battle.team)if(team!=null && "life"in team)
   print(format("REPLAY_LIFE %d %d %d\n",frames,side,team.life));
  if(frames==REPLAY_BROWSER_FRAME)print(format("REPLAY_BROWSER %s %d\n",(loop.GetCurrentScene()==menu.replay_select).tostring(),menu.replay_select.all.len()));
  if(begun[0] && begun[1] && replay.GetState()==replay.NONE)
   print(format("REPLAY_RETURN %d %s %s %d\n",frames,(loop.GetCurrentScene()==menu.replay_select).tostring(),(loop.GetCurrentScene()==menu.title).tostring(),loop.env_stack.len()));
 }
 return REPLAY_GPU?packet:format("REPLAY_STEP %d",frames);
};
'''
    clock = b'::Now <- 1000;NativeWindowHost.TimeMS <- function(){return Now;};NativeWindowHost.SleepMS <- function(ms){Now+=ms;};\n'
    observation = BEHAVIOR_SCRIPT+(team_script(team_fields) if args.team_trace else b'')+f'\n::REPLAY_GPU <- {str(args.gpu).lower()};::REPLAY_DRAW_EVERY <- {args.render_every};::REPLAY_BEHAVIOR_TRACE <- {str(args.behavior_trace).lower()};::REPLAY_ORIGINAL_RESULT_END <- {str(args.original_result_end or args.original_terminal).lower()};::REPLAY_OBSERVE_EOF <- {str(args.original_terminal).lower()};::REPLAY_BROWSER_FRAME <- {browser_frame};::REPLAY_FINAL_FRAME <- {len(rows)};\n'.encode()+probe
    if function_catalog is not None:
        from native_replay_entry_trace import observer
        observation+=observer(function_catalog)
        (args.output/'observer.nut').write_bytes(observation)
        (args.output/'catalog.json').write_bytes(args.function_catalog.read_bytes())
        plan=dict(scope='Read-only original input-entry observation during unmodified production-browser replay.',manifest_sha256=sha(args.assets/'manifest.json'),driver_sha256=sha(args.driver),fixture_sha256=fixture_pins,catalog_sha256=sha(args.function_catalog),observer_sha256=sha(args.output/'observer.nut'),replay_sha256=sha(args.replay),physical_sha256=sha(physical),helper_sha256=sha(ROOT/'tools/native_replay_entry_trace.py'),verifier_sha256=sha(args.output/'verifier.py'))
        (args.output/'entry-trace-helper.py').write_bytes((ROOT/'tools/native_replay_entry_trace.py').read_bytes())
        (args.output/'plan.json').write_text(json.dumps(plan,indent=2)+'\n','utf8')
    if args.mamizou_trace:
        from native_mamizou_replay_trace import SCRIPT as MAMIZOU_SCRIPT
        observation+=MAMIZOU_SCRIPT
        (args.output/'mamizou-helper.py').write_bytes((ROOT/'tools/native_mamizou_replay_trace.py').read_bytes())
    if args.futo_trace:
        from native_futo_replay_trace import SCRIPT as FUTO_SCRIPT
        observation+=FUTO_SCRIPT
        (args.output/'futo-helper.py').write_bytes((ROOT/'tools/native_futo_replay_trace.py').read_bytes())
    observation=b'::REPLAY_SCRIPT_STATE_AUDIT <- '+str(args.script_state_audit).lower().encode()+b';\n'+observation
    if args.jyoon_trace:
        from native_jyoon_replay_trace import SCRIPT as JYOON_SCRIPT
        observation+=JYOON_SCRIPT
        (args.output/'jyoon-helper.py').write_bytes((ROOT/'tools/native_jyoon_replay_trace.py').read_bytes())
    if args.kasen_trace:
        from native_kasen_replay_trace import SCRIPT as KASEN_SCRIPT
        observation+=KASEN_SCRIPT
        (args.output/'kasen-helper.py').write_bytes((ROOT/'tools/native_kasen_replay_trace.py').read_bytes())
    if args.koishi_trace:
        from native_koishi_replay_trace import SCRIPT as KOISHI_SCRIPT
        observation+=KOISHI_SCRIPT
        (args.output/'koishi-helper.py').write_bytes((ROOT/'tools/native_koishi_replay_trace.py').read_bytes())
    entry = clock+(args.assets/'battle_host.nut').read_bytes()+observation
    (bank/'battle_host.nut').write_bytes(entry)
    (args.output/'entry.nut').write_bytes(entry)
    command=[str(args.driver.resolve()),str(bank.resolve())]
    if args.gpu:
        if not args.visible:command.append('--offscreen')
        command+=['--physical-inputs',str(physical.resolve()),'--frames',str(len(rows)),'--render-every',str(args.render_every)]
    else:command.append(str(physical.resolve()))
    if args.prepare_only:
        ready=dict(prepared=True,command=command,frames=len(rows),physical=str(physical.resolve()),bank=str(bank.resolve()),replay_sha256=sha(args.replay),driver_sha256=sha(args.driver),manifest_sha256=sha(args.assets/'manifest.json'),fixture_sha256=fixture_pins,verifier_sha256=sha(Path(__file__)))
        (args.output/'preparation.json').write_text(json.dumps(ready,indent=2)+'\n','utf8')
        if lease:lease.close()
        print(json.dumps(ready));return 0
    started=time.monotonic();timed_out=False;exit_code=None
    with(args.output/'stdout.txt').open('wb')as stdout,(args.output/'stderr.txt').open('wb')as stderr:
        try:exit_code=subprocess.run(command,stdout=stdout,stderr=stderr,timeout=args.timeout).returncode
        except subprocess.TimeoutExpired:timed_out=True
    run=subprocess.CompletedProcess(command,exit_code,(args.output/'stdout.txt').read_bytes(),(args.output/'stderr.txt').read_bytes())
    text = run.stderr.decode('cp932', errors='replace').replace('\r\n', '\n')
    if args.script_state_audit:
        audit='\n'.join(line for line in text.splitlines()if line.startswith(('AUDIT ','AUDIT_SCHEMA ','AUDIT_DETAIL ','AUDIT_WATCH ','AUDIT_VALUES ','AUDIT_CHILD ','AUDIT_CHILD_POSE ','AUDIT_ARRAY ','AUDIT_ARRAY_CHILD ','AUDIT_GROUP ','AUDIT_GROUP_SIZE ','AUDIT_ERROR ')))+'\n'
        (args.output/'audit.txt').write_bytes(audit.encode('ascii'))
    samples = {name: [line.split()[1:] for line in text.splitlines() if line.startswith('REPLAY_'+name+' ')] for name in ['RUN', 'TRACK', 'BATTLE', 'LIFE', 'BROWSER', 'RETURN', 'END', 'FLOW', 'RESULT_BEGIN','FINISHED']}
    errors = re.findall(r'AN ERROR HAS OCCUR(?:E|RE)D \[([^\r\n]*)\]', text)
    packets = run.stdout.splitlines()
    window=json.loads(run.stdout)if args.gpu and run.returncode==0 else None
    consumed = {side: max((tuple(map(int,row[2:]))for row in samples['TRACK']if int(row[1])==side),default=(0,0,0))for side in range(len(tracks))}
    target = completion['original_match']['last_count'] if completion else None
    result_callback_valid=False
    terminal_branch=None
    if args.original_terminal:target,result_callback_valid,terminal_branch=original_terminal_target(samples,tracks,result_policy)
    elif result_policy:target,result_callback_valid=original_result_target(samples,tracks,result_policy)
    targets=[min(target,len(t))if args.original_terminal and terminal_branch=='eof'and target is not None else target if target is not None else len(t)for t in tracks]
    coverage = dict(all_inputs_completed=packets==[f'REPLAY_STEP {i}'.encode()for i in range(1,len(rows)+1)], browser_entered=samples['BROWSER']==[['true','1']], both_tracks_started=any(row[4:6]==['true','true']for row in samples['RUN']), expected_track_consumption=all(consumed[i][:2]==(targets[i],len(t))for i,t in enumerate(tracks)), active_inputs_match=all(consumed[i][2]==sum(v!=0 for v in t[:targets[i]])for i,t in enumerate(tracks)), fight_observed=any(row[2]=='8'for row in samples['BATTLE']))
    if completion:
        coverage['original_match_end_count'] = bool(samples['END'] and int(samples['END'][-1][1])==target)
    if result_policy:coverage['pinned_original_terminal_completed'if args.original_terminal else'pinned_original_result_callback_completed']=result_callback_valid
    coverage['returned_to_browser_or_title'] = any(row[1]=='true' or row[2]=='true'for row in samples['RETURN'])
    coverage['source_fixture_unchanged']=all(sha(args.fixture/n)==h for n,h in fixture_pins.items())
    if args.gpu:
        coverage['all_inputs_completed']=bool(window and window['updates']==len(rows))
        if preferences[b'graphics'][b'background']==0:
            coverage['hardware_stage_drew']=bool(window and window['stage_mesh_draw_calls']>0)
        else:
            simple_packets=[dict(frame=int(f),stage=int(stage),atlas=int(atlas),bank=int(bank),width=float(w),height=float(h),emitted=emitted=='true',background_slot=slot=='true')for f,stage,atlas,bank,w,h,emitted,slot in re.findall(r'^REPLAY_SIMPLE_BG (\d+) (\d+) (\d+) (\d+) (\S+) (\S+) (true|false) (true|false)$',text,re.M)]
            coverage['hardware_simple_background_packets']=bool(window and window['rendered_frames']>0 and simple_packets)and all(p['stage']==metadata['background_id']and p['width']>0 and p['height']>0 and p['emitted']and p['background_slot']for p in simple_packets)
        coverage['hardware_no_missing_visuals']=bool(window and window['frames_with_missing_visuals']==0)
    report = dict(passed=not timed_out and run.returncode==0 and not errors and all(coverage.values()), scope=__doc__, coverage=coverage, exit_code=run.returncode, errors=errors, emitted_packets=len(packets), physical_frames=len(rows), track_frames=list(map(len,tracks)), metadata=metadata, samples=samples, replay_sha256=sha(args.replay), loaded_replay_sha256=sha(bank/'replay/phase1.rep'), driver_sha256=sha(args.driver), physical_inputs_sha256=sha(physical), verifier_sha256=sha(args.output/'verifier.py'), base_manifest_sha256=sha(args.assets/'manifest.json'), production_session_sha256=sha(args.assets/'session_host.nut'), used_session_sha256=sha(bank/'session_host.nut'), production_entry_sha256=sha(args.assets/'battle_host.nut'), original_state_compared=False, original_pixels_compared=False, initializer_or_background_overridden=False, scene_stack_modified=False,timed_out=timed_out,timeout_seconds=args.timeout,elapsed_seconds=time.monotonic()-started,render_packets_compared=False)
    report.update(completion_policy='pinned-original-terminal-branch'if args.original_terminal else'pinned-original-result-callback'if result_policy else'pinned-original-match-end'if completion else'exact-EOF',terminal_branch=terminal_branch,expected_track_targets=targets,original_result_policy=result_policy,original_completion_sha256=sha(args.original_completion)if completion else None,consumed_tracks=consumed,unread_tail_words=[len(t)-consumed[i][0]for i,t in enumerate(tracks)])
    report.update(fixture=str(args.fixture.resolve()),fixture_sha256=fixture_pins)
    if args.gpu and preferences[b'graphics'][b'background']!=0:report['simple_background_packets']=simple_packets
    report.update(command=command,window=window,physical_keyboard_map={n.decode('ascii'):keyboard[n]for n in [b'b0',b'down']},fixture_unchanged=coverage['source_fixture_unchanged'])
    if lease:report['reusable_workspace']=json.loads((args.output/'workspace.json').read_text('utf8'))
    if args.behavior_trace:report['behavior_trace']=save_trace(args.output,text)
    if args.team_trace:
        report['team_trace']=save_team_trace(args.output,text,team_fields)
        report['passed']=report['passed']and report['team_trace']['rows']>0 and report['team_trace']['rows']==report['behavior_trace']['rows']//2
    if function_catalog is not None:
        from native_replay_entry_trace import collect
        entry_result=collect(args.output,text,metadata)
        report.update(move_entry_observation=entry_result,state_rows=entry_result['state_rows'],physical_sha256=sha(physical),plan_sha256=sha(args.output/'plan.json'))
        report['passed']=report['passed']and all(entry_result['checks'].values())
    if args.mamizou_trace:
        from native_mamizou_replay_trace import collect as collect_mamizou
        report['mamizou_trace']=collect_mamizou(args.output,text)
        report['mamizou_helper_sha256']=sha(args.output/'mamizou-helper.py')
        report['passed']=report['passed']and report['mamizou_trace']['rows']>0
    if args.jyoon_trace:
        from native_jyoon_replay_trace import collect as collect_jyoon
        report['jyoon_trace']=collect_jyoon(args.output,text)
        report['jyoon_helper_sha256']=sha(args.output/'jyoon-helper.py')
        report['passed']=report['passed']and report['jyoon_trace']['rows']>0
    if args.kasen_trace:
        from native_kasen_replay_trace import collect as collect_kasen
        report['kasen_trace']=collect_kasen(args.output,text)
        report['kasen_helper_sha256']=sha(args.output/'kasen-helper.py')
        report['passed']=report['passed']and report['kasen_trace']['rows']>0
    if args.koishi_trace:
        from native_koishi_replay_trace import collect as collect_koishi
        report['koishi_trace']=collect_koishi(args.output,text)
        report['koishi_helper_sha256']=sha(args.output/'koishi-helper.py')
        report['passed']=report['passed']and report['koishi_trace']['rows']>0
    if args.futo_trace:
        from native_futo_replay_trace import collect as collect_futo
        report['futo_trace']=collect_futo(args.output,text)
        report['futo_helper_sha256']=sha(args.output/'futo-helper.py')
        report['passed']=report['passed']and report['futo_trace']['rows']>0
    assert report['replay_sha256']==report['loaded_replay_sha256']
    assert report['production_session_sha256']==report['used_session_sha256']
    (args.output/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8')
    if lease:lease.close()
    sys.stdout.reconfigure(encoding='utf8')
    print(json.dumps({k:report[k]for k in ['passed','coverage','exit_code','errors','emitted_packets']},ensure_ascii=False))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
