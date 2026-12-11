"""Three unchanged replays through one boot/browser process; no battle state restore."""
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import time

from check_native_production_replay import ROOT,sha,original_terminal_target
from check_native_table import decode,data_only
from native_behavior_trace import SCRIPT as BEHAVIOR
from native_team_resource_trace import DETAIL_FIELDS,script as team_script
from native_replay_workspace import Lease,prepare
from replay_info import read_tracks

PROBE=br'''
local frames=0,segment=0,playing=false,oldRecorders=[];
local begin=NativeReplayHost.BeginPlay,reset=replay.Reset,finished=NativeReplayHost.IsFinished;
local initialize=vs.Initialize,advance=AdvanceLocalBattle,serialize=FontRenderPacket;
local actors=function(label,index){
 local live=NativeActorHost.LiveActors(),pinned=0,attached=0,rendered=0;
 foreach(a in live){pinned+=a.script_pinned;attached+=a.group_attached;rendered+=a.render_connected;
  print(format("CHAIN_ACTOR %s %d %d %d %d %d\n",label,index,a.serial,a.script_pinned,a.group_attached,a.render_connected));}
 print(format("CHAIN_COUNTS %s %d %d %d %d %d\n",label,index,live.len(),pinned,attached,rendered));
};
NativeReplayHost.BeginPlay=function(h,slot){
 if(slot==0){++segment;playing=true;print(format("CHAIN_START %d %d\n",segment,frames));}
 local result=begin(h,slot);
 foreach(side,t in NativeReplayHost.Snapshot(h))if(side==slot)
  print(format("CHAIN_BEGIN %d %d %d %d %d\n",segment,side,t[0],t[1],t[2]));
 return result;
};
vs.Initialize=function(param){local result=initialize.call(this,param);
 if(replay.GetState()==replay.PLAY){
  local beginResult=battle.BeginResult;
  battle.BeginResult=function(){print(format("CHAIN_RESULT %d %d %d %d %d %d %d\n",segment,frames,battle.count,battle.state,battle.round,battle.win[0],battle.win[1]));return beginResult.call(this);};
  actors("playing",segment);
  if(CHAIN_WATCH_AUDIO)ObserveChainAudio("playing",segment,frames);
  if(CHAIN_WATCH_COMMANDS)foreach(side,t in battle.team)foreach(role,a in [t.master,t.slave])
   print(format("CHAIN_COMMAND %d %d %d %d %d %d %d %d %d %d\n",segment,side,role,
    a.N6N6,a.N4N4,a.N6N6A,a.N6N6B,a.BB,a.DD,a.EE));
 }
 return result;
};
NativeReplayHost.IsFinished=function(h,slot){local done=finished(h,slot);
 if(done)print(format("CHAIN_FINISHED %d %d %d %d %d %d %d\n",segment,frames,battle.count,battle.state,battle.round,slot,replay.slot_offset));
 return done;
};
replay.Reset=function(){
 NativeBehaviorTrace(true);
 if(playing && replay.GetState()==replay.PLAY && replay.recorder!=null){
  foreach(side,t in NativeReplayHost.Snapshot(replay.recorder.handle))
   print(format("CHAIN_TRACK %d %d %d %d %d\n",segment,side,t[0],t[1],t[2]));
  print(format("CHAIN_END %d %d %d %d %d\n",segment,frames,battle.count,battle.state,battle.round));playing=false;
  oldRecorders.append(replay.recorder.weakref());
 }
 return reset.call(this);
};
::FontRenderPacket=function(){return frames%120==0 || frames==CHAIN_FINAL_FRAME?serialize():"[]";};
::AdvanceLocalBattle=function(l,r,f){Now+=16;++frames;local packet=advance(l,r,f);NativeBehaviorTrace(true);
 if(frames in CHAIN_CHECKPOINTS){
  local index=CHAIN_CHECKPOINTS[frames],p=menu.replay_select;
  actors("idle",index);
  if(CHAIN_WATCH_AUDIO)ObserveChainAudio("idle",index,frames);
  print(format("CHAIN_IDLE %d %d %s %s %d %s %d %d %d %d\n",index,frames,
   (loop.GetCurrentScene()==p).tostring(),(loop.GetCurrentScene()==menu.title).tostring(),replay.GetState(),(replay.recorder==null).tostring(),loop.env_stack.len(),p.cursor.val,p.all.len(),p.read_list.len()));
  // Array iteration resolves Squirrel weak references to the object or null.
  local alive=0;foreach(r in oldRecorders)if(r!=null)++alive;
  print(format("CHAIN_RECORDER_LIVE %d %d\n",index,alive));
  foreach(i,row in p.all)print(format("CHAIN_FILE %d %d %s\n",index,i,row.name));
  print(format("CHAIN_IDLE_END %d\n",index));
 }
 return packet;
};
'''


class MemoryCounters(ctypes.Structure):
    _fields_=[('cb',wintypes.DWORD),('faults',wintypes.DWORD)]+[(n,ctypes.c_size_t)for n in
        ['peak_working','working','peak_paged','paged','peak_nonpaged','nonpaged','pagefile','peak_pagefile','private']]


def memory(process):
    counters=MemoryCounters();counters.cb=ctypes.sizeof(counters)
    call=ctypes.WinDLL('psapi',use_last_error=True).GetProcessMemoryInfo
    call.argtypes=[wintypes.HANDLE,ctypes.POINTER(MemoryCounters),wintypes.DWORD];call.restype=wintypes.BOOL
    if not call(int(process._handle),ctypes.byref(counters),counters.cb):raise ctypes.WinError(ctypes.get_last_error())
    return dict(private_bytes=counters.private,working_set_bytes=counters.working)


def digest_rows(rows):
    return hashlib.sha256(('\n'.join(rows)+'\n').encode('ascii')).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['assets','driver','fixture','output']:p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--replay',type=Path,action='append',required=True)
    p.add_argument('--baseline',type=Path,action='append',required=True)
    p.add_argument('--workspace',type=Path,default=ROOT/'sandbox/replay-worker')
    p.add_argument('--timeout',type=float,default=180)
    p.add_argument('--command-registry',action='store_true',help='Read the seven declared command IDs on all actors at each natural match entry.')
    p.add_argument('--audio-trace',action='store_true',help='Observe actual BGM/SE state and weak player lifetimes at entry/idle.')
    a=p.parse_args();assert len(a.replay)==len(a.baseline)==3
    assert a.output.resolve().is_relative_to(ROOT/'artifacts') and not a.output.exists()
    metadata_tracks=[read_tracks(r.read_bytes())for r in a.replay]
    baselines=[json.loads((b/'report.json').read_text('utf8'))for b in a.baseline]
    for r,b in zip(a.replay,baselines):
        assert b['passed'] and b['replay_sha256']==sha(r) and b['driver_sha256']==sha(a.driver)
        assert b['base_manifest_sha256']==sha(a.assets/'manifest.json') and b['team_trace']['fields']==DETAIL_FIELDS
        assert b['fixture_sha256']=={n:sha(a.fixture/n)for n in ['system.dat','score.dat']}
    preferences=data_only(decode(a.fixture/'system.dat'))
    keyboard=next(k for k in preferences[b'input'][b'key']if all(0<=k[n]<256 for n in [b'b0',b'down']))
    rows=[];checkpoints={}
    def idle(n):rows.extend([bytes(256)]*n)
    def press(key,n=20):
        row=bytearray(256);row[key]=128;rows.append(bytes(row));idle(n)
    idle(150);press(keyboard[b'b0'],299)
    for _ in range(5):press(keyboard[b'down'])
    press(keyboard[b'b0'],300);checkpoints[len(rows)]=0
    for index,(_,tracks)in enumerate(metadata_tracks):
        if index:press(keyboard[b'down'],60)
        press(keyboard[b'b0'],max(map(len,tracks))+1100)
        checkpoints[len(rows)]=index+1
    a.output.mkdir();(a.output/'replays').mkdir()
    physical=a.output/'physical.bin';physical.write_bytes(b'TH155INP'+struct.pack('<II',len(rows),0)+b''.join(rows))
    checkpoint_source='{'+','.join('[%d]=%d'%item for item in checkpoints.items())+'}'
    audio_probe=b''
    if a.audio_trace:
        from native_audio_lifecycle_trace import SCRIPT as audio_probe
        (a.output/'audio-helper.py').write_bytes((ROOT/'tools/native_audio_lifecycle_trace.py').read_bytes())
    entry=(b'::Now <- 1000;NativeWindowHost.TimeMS <- function(){return Now;};NativeWindowHost.SleepMS <- function(ms){Now+=ms;};\n'
        +(a.assets/'battle_host.nut').read_bytes()+BEHAVIOR+team_script(DETAIL_FIELDS)
        +('::CHAIN_CHECKPOINTS <- '+checkpoint_source+';::CHAIN_FINAL_FRAME <- '+str(len(rows))+';::CHAIN_WATCH_COMMANDS <- '+str(a.command_registry).lower()+';::CHAIN_WATCH_AUDIO <- '+str(a.audio_trace).lower()+';\n').encode()+audio_probe+PROBE)
    (a.output/'entry.nut').write_bytes(entry);(a.output/'verifier.py').write_bytes(Path(__file__).read_bytes())
    if not a.workspace.exists():prepare(a.assets,a.workspace)
    lease=Lease(a.workspace,a.assets);bank=lease.bank;extra=[]
    try:
        for n in ['system.dat','score.dat']:shutil.copyfile(a.fixture/n,bank/n)
        for i,r in enumerate(a.replay):
            dest=bank/'replay'/('phase%d.rep'%(i+1));shutil.copyfile(r,dest)
            if i:extra.append(dest)
            else:shutil.copyfile(r,a.output/'replays'/dest.name)
        (bank/'battle_host.nut').write_bytes(entry)
        plan=dict(scope=__doc__,driver_sha256=sha(a.driver),manifest_sha256=sha(a.assets/'manifest.json'),
            fixture_sha256={n:sha(a.fixture/n)for n in ['system.dat','score.dat']},
            replay_sha256=[sha(r)for r in a.replay],baseline_report_sha256=[sha(b/'report.json')for b in a.baseline],
            entry_sha256=sha(a.output/'entry.nut'),physical_sha256=sha(physical),full_resource_copy=False,
            workspace=str(a.workspace.resolve()),process_launches=1,battle_state_restored=False,checkpoint_frames=checkpoints)
        (a.output/'plan.json').write_text(json.dumps(plan,indent=2)+'\n','utf8')
        command=[str(a.driver.resolve()),str(bank.resolve()),'--offscreen','--physical-inputs',str(physical.resolve()),'--frames',str(len(rows)),'--render-every','120']
        started=time.monotonic();memory_samples=[];idle_memory={};timed_out=False
        with(a.output/'stdout.txt').open('wb')as out,(a.output/'stderr.txt').open('wb')as err:
            process=subprocess.Popen(command,stdout=out,stderr=err)
            log_offset=0;pending=''
            while process.poll()is None:
                if time.monotonic()-started>a.timeout:timed_out=True;process.kill();break
                try:
                    sample=dict(seconds=round(time.monotonic()-started,3),**memory(process));memory_samples.append(sample)
                except OSError:
                    if process.poll()is None:raise
                with(a.output/'stderr.txt').open('rb')as log:
                    log.seek(log_offset);chunk=log.read(256*1024);log_offset+=len(chunk)
                complete=(pending+chunk.decode('ascii',errors='ignore')).split('\n');pending=complete.pop()
                for line in complete:
                    match=re.fullmatch(r'CHAIN_IDLE_END (\d+)',line.rstrip('\r'))
                    if match:idle_memory.setdefault(match[1],sample)
                time.sleep(.02)
            code=process.wait()
    finally:
        # Only the two input copies created by this invocation leave the worker.
        # Move them into its small evidence directory; no resource tree removal.
        for path in extra:shutil.move(str(path),str(a.output/'replays'/path.name))
        lease.close()
    text=(a.output/'stderr.txt').read_text('cp932',errors='replace');window=json.loads((a.output/'stdout.txt').read_text())if code==0 else None
    lines=text.splitlines();events={n:[s.split()[1:]for s in lines if s.startswith('CHAIN_'+n+' ')]for n in
        ['START','BEGIN','END','TRACK','RESULT','FINISHED','IDLE','FILE','COUNTS','ACTOR','RECORDER_LIVE','COMMAND','AUDIO']}
    segments=[];behavior=[];teams=[]
    for line in lines:
        if line.startswith('BEHAVIOR_SEGMENT '):
            if behavior:segments.append((behavior,teams))
            behavior=[];teams=[]
        elif line.startswith('BEHAVIOR_ROW '):behavior.append(line.removeprefix('BEHAVIOR_ROW '))
        elif line.startswith('TEAM_ROW '):teams.append(line.removeprefix('TEAM_ROW '))
    if behavior:segments.append((behavior,teams))
    comparisons=[]
    for index,((behavior,teams),baseline)in enumerate(zip(segments,a.baseline),1):
        end_samples={n:[]for n in ['RESULT_BEGIN','END','FINISHED']}
        for source,target in [('RESULT','RESULT_BEGIN'),('END','END'),('FINISHED','FINISHED')]:
            end_samples[target]=[r[1:]for r in events[source]if int(r[0])==index]
        _,tracks=metadata_tracks[index-1]
        policy=baselines[index-1]['original_result_policy']
        # Default cold runs require actual EOF on both tracks, rather than
        # a pinned early original-result policy. EndWithFade still uses30.
        default_eof=policy is None
        target,terminal_ok,branch=original_terminal_target(end_samples,tracks,policy or dict(fade_updates=30))
        end_tracks=[list(map(int,r[1:]))for r in events['TRACK']if int(r[0])==index]
        expected=baselines[index-1]['expected_track_targets']
        if default_eof:terminal_ok &= expected==list(map(len,tracks))and target==len(tracks[0])
        exact_tracks=end_tracks==[[s,expected[s],len(t),sum(v!=0 for v in t[:expected[s]])]for s,t in enumerate(tracks)]
        comparisons.append(dict(segment=index,actor_rows=len(behavior),team_rows=len(teams),
            actor_trace_equal=digest_rows(behavior)==digest_rows((baseline/'behavior.txt').read_text('ascii').splitlines()),
            typed_team_trace_equal=digest_rows(teams)==sha(baseline/'teams.txt'),
            terminal_ok=terminal_ok,terminal_branch=branch,terminal_target=target,default_full_EOF=default_eof,tracks_match=exact_tracks))
    idle_events=events['IDLE'];idle_ok=len(idle_events)==4
    for index,r in enumerate(idle_events):
        expected_ui=['true','false','2']if index==0 else baselines[index-1]['samples']['RETURN'][-1][1:4]
        idle_ok &= [r[2],r[3],r[6]]==expected_ui and r[4:6]==['0','true'] and r[9]=='0'
        idle_ok &= r[8]==('3'if expected_ui[0]=='true'else'0')
    counts=[r for r in events['COUNTS']if r[0]=='idle']
    # Report object serial survival separately; caching and VM GC can retain
    # detached objects without constituting an active battle-state leak.
    idle_ids={int(r[1]):set()for r in counts}
    for label,index,serial,*_ in events['ACTOR']:
        if label=='idle':idle_ids[int(index)].add(int(serial))
    counts_equal=len(counts)==4 and all(r[2:]==counts[0][2:]for r in counts[1:])
    errors=re.findall(r'AN ERROR HAS OCCUR(?:E|RE)D \[([^\r\n]*)\]',text)
    checks=dict(one_process_completed=code==0 and not timed_out,all_updates=bool(window and window['updates']==len(rows)),
        three_playbacks=len(segments)==len(events['START'])==3,three_complete_terminal_branches=len(comparisons)==3 and all(c['terminal_ok']and c['tracks_match']for c in comparisons),
        cold_actor_traces_equal=len(comparisons)==3 and all(c['actor_trace_equal']for c in comparisons),
        cold_team_traces_equal=len(comparisons)==3 and all(c['typed_team_trace_equal']for c in comparisons),
        settled_browser_and_recorder_reset=idle_ok,no_missing_draw_channels=bool(window and window['frames_with_missing_visuals']==0),
        idle_native_actor_count_stable=counts_equal,
        old_recorders_released=len(events['RECORDER_LIVE'])==4 and all(r[1]=='0'for r in events['RECORDER_LIVE']),
        fixture_unchanged=all(sha(a.fixture/n)==h for n,h in plan['fixture_sha256'].items()),no_script_errors=not errors)
    if a.command_registry:
        commands=[list(map(int,row))for row in events['COMMAND']]
        command_keys={(s,side,role)for s in range(1,4)for side in range(2)for role in range(2)}
        checks['command_ids_keep_original_registration']=len(commands)==12 and {tuple(row[:3])for row in commands}==command_keys and all(row[3:]==list(range(7))for row in commands)
    report=dict(passed=all(checks.values()),checks=checks,scope=__doc__,pid=process.pid,process_launches=1,
        comparisons=comparisons,idle_events=idle_events,idle_actor_counts=counts,idle_counts_equal=counts_equal,
        idle_recorder_live=events['RECORDER_LIVE'],
        audio_observed=a.audio_trace,audio_rows=events['AUDIO'],
        command_registry_observed=a.command_registry,command_ids=events['COMMAND'],
        previous_idle_actors_surviving={str(i):len(idle_ids.get(i-1,set())&ids)for i,ids in idle_ids.items()if i},
        memory_samples=memory_samples,idle_memory_approximate=idle_memory,memory_limitations='OS samples and received stdio markers are asynchronous; cache growth is not proof of a leak. Only three plays, not a long soak.',
        errors=errors,window=window,exit_code=code,timed_out=timed_out,command=command,
        original_state_compared='Cold baselines only; see their separately pinned original reports',original_pixels_compared=False,
        elapsed_seconds=time.monotonic()-started,plan_sha256=sha(a.output/'plan.json'),verifier_sha256=sha(a.output/'verifier.py'))
    (a.output/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8')
    print(json.dumps(dict(passed=report['passed'],checks=checks,idle_actor_counts=counts,idle_counts_equal=counts_equal),ensure_ascii=False))
    return 0 if report['passed']else 1


if __name__=='__main__':raise SystemExit(main())
