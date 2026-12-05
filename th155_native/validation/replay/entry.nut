::Now <- 1000;NativeWindowHost.TimeMS <- function(){return Now;};NativeWindowHost.SleepMS <- function(ms){Now+=ms;};
// Normal play follows the boot/title/select scene stack. Bounded replay
// diagnostics retain their explicitly prepared replay-battle-entry module.
dofile("/boot_host.nut");

::NativeBehaviorLastCursor <- 0;
::NativeBehaviorPrint <- ::print;
local nativeBehaviorRecorder=null;
::NativeBehaviorSegment <- 0;
::NativeBehaviorTrace <- function(playing){
 if(replay.recorder==null){nativeBehaviorRecorder=null;NativeBehaviorLastCursor=0;return;}
 if(nativeBehaviorRecorder==null || nativeBehaviorRecorder.ref()!=replay.recorder){
  nativeBehaviorRecorder=replay.recorder.weakref();NativeBehaviorLastCursor=0;++NativeBehaviorSegment;
  NativeBehaviorPrint(format("BEHAVIOR_SEGMENT %d\n",NativeBehaviorSegment));
 }
 if(!("team"in battle) || battle.team.len()!=2)return;
 local tracks=NativeReplayHost.Snapshot(replay.recorder.handle);
 if(tracks.len()!=2)return;
 local n=tracks[0][playing?0:1];
 if(n<=NativeBehaviorLastCursor)return;
 foreach(t in battle.team)if(t==null || t.master==null || t.slave==null)return;
 NativeBehaviorLastCursor=n;
 foreach(side,t in battle.team)foreach(kind,a in [t.master,t.slave])
  NativeBehaviorPrint(format("BEHAVIOR_ROW %d %d %d %d %d %d %d %.9g %.9g %.9g %.9g %.9g %d %d %d\n",
   n,battle.count,battle.state,battle.round,side,kind,t.life,
   a.x,a.y,a.vx,a.vy,a.direction,a.motion,a.keyTake,a.keyFrame));
};

::REPLAY_GPU <- true;::REPLAY_DRAW_EVERY <- 120;::REPLAY_BEHAVIOR_TRACE <- true;::REPLAY_ORIGINAL_RESULT_END <- true;::REPLAY_BROWSER_FRAME <- 706;::REPLAY_FINAL_FRAME <- 10124;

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
 if(done)foreach(side,row in NativeReplayHost.Snapshot(handle))
  print(format("REPLAY_TRACK %d %d %d %d %d\n",frames,side,row[0],row[1],row[2]));
 return done;};
NativeReplayHost.BeginPlay=function(handle,slot){local result=begin(handle,slot);begun[slot]=true;return result;};
NativeReplayHost.Next=function(handle){local masks=next(handle);++steps;
 foreach(side,value in masks)if(value!=0)++active[side];return masks;};
local advance=AdvanceLocalBattle,serialize=FontRenderPacket;
::FontRenderPacket=function(){return REPLAY_GPU && (frames%REPLAY_DRAW_EVERY==0 || frames==REPLAY_FINAL_FRAME)?serialize():"[]";};
::AdvanceLocalBattle=function(l,r,f){Now+=16;++frames;local packet=advance(l,r,f);
 if(REPLAY_BEHAVIOR_TRACE)NativeBehaviorTrace(true);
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
