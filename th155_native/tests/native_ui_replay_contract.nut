// Execute the complete production recorder host and real native input devices.
::manbow <- {};::config <- {replay={save_mode=1}};
::network <- {inst=null};::NativeReplayMode <- false;
dofile("/replay_host.nut")(null);
local absent=manbow.InputRecorder();absent.BeginRecord(0);
local missingIgnored=NativeReplayHost.Frames(absent.handle).len()==0;
local bound=manbow.InputRecorder();bound.SetDevice(0,NativePlayerInputHost.InputSingle());
local boundFrames=NativeReplayHost.Frames(bound.handle);
local nativeReady=boundFrames.len()==1 && boundFrames[0]==0 && bound.IsFinished(0);
local manualBound=manbow.InputRecorder();manualBound.SetDevice(0,{mask=0,b10=0});
local manualFrames=NativeReplayHost.Frames(manualBound.handle);
local manualReady=manualFrames.len()==1 && manualFrames[0]==0 && manualBound.IsFinished(0);
print("UI_REPLAY_SLOTS missing="+missingIgnored+" native="+nativeReady+" manual="+manualReady+"\n");
if(!missingIgnored || !nativeReady || !manualReady)throw "recorder slot creation differs";
manualBound.BeginRecord(0);manualBound.Update();
if(NativeReplayHost.Frames(manualBound.handle)[0]!=1)throw "manual recording did not append";
local device=NativePlayerInputHost.InputSingle(),mapping=NativePlayerInputHost.DeviceMapping();
mapping.device=-1;mapping.b0=44;mapping.b10=1;device.SetDeviceAssign(mapping);
local recorder=manbow.InputRecorder();recorder.SetDevice(0,device);recorder.BeginRecord(0);
local idleDevice=NativePlayerInputHost.InputSingle(),idleMapping=NativePlayerInputHost.DeviceMapping();
idleMapping.device=-1;idleDevice.SetDeviceAssign(idleMapping);
recorder.SetDevice(1,idleDevice);recorder.BeginRecord(1);
local nextCalls=0,next=NativeReplayHost.Next;
NativeReplayHost.Next=function(handle){++nextCalls;return next(handle);};
local observed=[],frame=0,manualMasks=[];
::NativeTalkInput <- function(l,r){manualMasks.append([l,r]);};
::AdvanceLocalBattle <- function(l,r,f){
    ++frame;
    device.Update();idleDevice.Update();recorder.Update();
    local value=[device.b0,device.b10];
    if(frame<=64)observed.append(value);
    else if(frame<=128){
        local original=observed[frame-65];
        if(value[0]!=original[0] || value[1]!=original[1])throw "automatic held counters differ";
    }
    else if(value[0]!=observed[63][0] || value[1]!=observed[63][1])throw "EOF changed device state";
    local snapshot=NativeReplayHost.Snapshot(recorder.handle)[0];
    if(frame<=64 && snapshot[1]!=frame)throw "automatic recording duplicated or dropped an update";
    if(frame>64 && snapshot[0]!=(frame-64<64?frame-64:64))throw "automatic playback consumed twice";
    if(frame==64){
        recorder.userdata={game_mode=1};
        if(!recorder.Save("owned.rep",1551210))throw "record save failed";
        recorder.BeginPlay(0);recorder.BeginPlay(1);
    }
    if(frame==130){
        if(nextCalls!=0 || !recorder.IsFinished(0))throw "automatic/manual consumption mixed";
        // Manual fallback exercises bit14 -> session bit10 without the native bridge.
        local manual=manbow.InputRecorder();
        if(!manual.Load("owned.rep",1551210))throw "saved file load failed";
        manual.SetDevice(0,{mask=0,b10=0});manual.SetDevice(1,{mask=0,b10=0});
        manual.BeginPlay(0);manual.BeginPlay(1);
        for(local i=0;i<64;++i)manual.Update();
        foreach(i,word in manualMasks){
            local expected=(i>=10 && i<45?16:0)|(i>=20 && i<30?1024:0);
            if(word[0]!=expected || word[1]!=0)throw "manual pause mapping differs";
        }
        if(manualMasks.len()!=64 || nextCalls!=64)throw "manual sampling count differs";
        print("UI_REPLAY_CONTRACT passed automatic64 manual64 eof2\n");
    }
    return "";
};
