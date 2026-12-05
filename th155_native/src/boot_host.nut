// Shared native UI/services without constructing a calibrated fight or recorder.
::manbow <- {CompileFile=function(path,env){throw "unprepared startup script: "+path;}};
::battle <- {};
// Load the UI types/resources;the returned HUD world initializer is not called.
dofile("/gauge_host.nut");
dofile("/3d3cbe56.bin");
::trophy <- {};loadfile("/30f25ad1.bin").call(::trophy);
dofile("/reimu_volley.nut");
::talk <- dofile("/result_message.nut")();
dofile("/talk_host.nut")(::talk,[]);
local fade=dofile("/screen_fade.nut")();
::NativeBattleEffectCreate <- dofile("/combat_effect_host.nut")();
::effect <- {Create=function(id,pos,args,slot,order,flags){return ::NativeBattleEffectCreate(id,pos,args,slot,order,flags);}};
::PlaySE <- function(id){::NativeAudioPlay(id);};
::NativeAudioPlay <- function(id){};
dofile("/audio_host.nut");
::manbow.timeGetTime <- ::NativeWindowHost.TimeMS;
local files=dofile("/boot-files.nut");
::NativeExtraMenuEffects <- files.effects;
foreach(path,entry in files.textures)::NativeUI.addTexture(path,entry);
local loadCSV=::manbow.LoadCSV;
::manbow.LoadCSV=function(path){return path in files.csv?NativeCSV.Load(files.csv[path]):loadCSV(path);};
local createWorld=dofile("/battle_world.nut");
local startup={scene=null,count=null,fade=fade};
if("loading" in files)startup.startLoading <- dofile(files.loading);
::AdvanceLocalBattle <- dofile("/session_host.nut")(startup,createWorld);
