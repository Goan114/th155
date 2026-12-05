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

::MatchFlow <- {frame=0,entered=false,result=false,saves=[],chosen=null,previous="",configDone=false};
local json;json=function(v){local t=typeof v;if(t=="null")return "null";if(t=="bool")return v?"true":"false";
 if(t=="integer"||t=="float")return v.tostring();if(t=="string")return "\""+v+"\"";
 local s=t=="array"?"[":"{",comma="";foreach(k,x in v){s+=comma+(t=="array"?"":"\""+k+"\":")+json(x);comma=",";}return s+(t=="array"?"]":"}");};
local save=NativeReplayHost.Save;
NativeReplayHost.Save=function(handle,path,version,data){local result=save(handle,path,version,data);
 local row={frame=MatchFlow.frame,path=path,saved=result};MatchFlow.saves.append(row);print("MATCH_SAVE "+json(row)+"\n");return result;};
local reset=replay.Reset;replay.Reset=function(){NativeBehaviorTrace(false);return reset.call(this);};
local initializeVS=vs.Initialize;
vs.Initialize=function(param){local result=initializeVS.call(this,param);
 local beginResult=battle.BeginResult;
 battle.BeginResult=function(){MatchFlow.result=true;print("MATCH_RESULT "+json({frame=MatchFlow.frame,round=battle.round,win=battle.win})+"\n");return beginResult.call(this);};
 return result;};
local advance=AdvanceLocalBattle,serialize=FontRenderPacket,sceneNames={title="title",config="config",character_select="select"};
::FontRenderPacket=function(){return true && (MatchFlow.frame%120==0 || MatchFlow.frame==10981)?serialize():"[]";};
::AdvanceLocalBattle=function(l,r,f){Now+=16;++MatchFlow.frame;local packet=advance(l,r,f),top=loop.GetCurrentScene();
 if(top==vs)MatchFlow.entered=true;
 if(MatchFlow.chosen==null && replay.recorder!=null && replay.recorder.userdata!=null){local data=replay.recorder.userdata,row={};
  foreach(k in ["game_mode","master_name","slave_name","spell","device_id","background_id","bgm_id","seed"])if(k in data)row[k] <- data[k];
  MatchFlow.chosen=row;print("MATCH_CHOSEN "+json(row)+"\n");}
 NativeBehaviorTrace(false);
 local scene=top==vs?"vs":"other";foreach(name,label in sceneNames)if(name in menu && top==menu[name])scene=label;
 local state=(top==vs && "state"in battle)?battle.state:-1;
 local menuState=scene=="config"?menu.config.cursor_item.val+":"+menu.config.state+":"+config.replay.save_mode:"";
 local key=scene+":"+state+":"+menuState;
 if(key!=MatchFlow.previous || MatchFlow.frame%240==0){MatchFlow.previous=key;local row={frame=MatchFlow.frame,scene=scene,state=state,save_mode=config.replay.save_mode};
  if(scene=="config"){row.cursor <- menu.config.cursor_item.val;row.editing <- menu.config.Update!=menu.config.UpdateMain;row.replay_cursor <- menu.config.cursor_replay_save.val;}
  if(scene=="vs"){row.round <- battle.round;row.win <- battle.win;row.life <- [battle.team[0].life,battle.team[1].life];}
  print("MATCH_FLOW "+json(row)+"\n");}
 return packet;
};
