// One session owns the loop,menu,input and fades across replaceable worlds.
return function(world,createWorld) {
    local left=0,right=0,fps=60,systemMask=0;
    // The normal window already supplies its measured display rate. The
    // retained offline HUD helper's private initial60 is not that source.
    ::GetFPS <- function(){return fps;};
    local settings=dofile("/native-session.nut"),parent=null,newWorld=false;
    local cold=world.scene==null;
    ::input_all <- {
        x=0,y=0,b0=0,b1=0,b2=0,b3=0,b4=0,b5=0,b10=0,locked=false,
        Lock=function(){locked=true;x=y=b0=b1=b2=b3=b4=b5=b10=0;},
        Update=function() {
            if(locked){if(systemMask!=0)return;locked=false;}
            local dx=((systemMask&2)?1:0)-((systemMask&1)?1:0);
            local dy=((systemMask&8)?1:0)-((systemMask&4)?1:0);
            x=dx==0?0:x*dx>0?x+dx:dx;y=dy==0?0:y*dy>0?y+dy:dy;
            foreach(i,key in ["b0","b1","b2","b3","b4","b5"])this[key]=(systemMask&(16<<i))?this[key]+1:0;
            b10=(systemMask&1024)?b10+1:0;
        }
    };
    ::manbow.SetUpdateFunction <- function(callback){::NativeSceneUpdate <- callback;};
    ::manbow.SetTerminateFunction <- ::NativeWindowHost.SetTerminateFunction;
    ::loop <- {};loadfile("/086d0345.bin").call(::loop);
    ::GeneratorTask <- ::loop.GeneratorTask;
    dofile("/replay_host.nut")(world.count);
    ::NativeAudioStopRequest <- 0;
    if(!("NativeMusicInitialized"in getroottable()))
        ::sound.StopBGM <- function(milliseconds){::NativeAudioStopRequest=milliseconds;};
    local beginWorld=function() {
        local b=world.scene;
        if(parent!=null)b.native_stage <- dofile("/stage_host.nut")();
        foreach(i,p in world.read().fighters) {
            b.team[i].input <- p.team.input;b.team[i].device_id <- -1;
        }
        b.End <- loadfile("/battle-end.bin");
        b.Update <- function() {
            // PLAY owns device sampling; live sampling would reset held counts.
            if(::replay.GetState()!=::replay.PLAY)::NativeTalkInput(left,right);
            if(::replay.recorder!=null)::replay.recorder.Update();
            world.step(::NativeInputDevices[0].mask,::NativeInputDevices[1].mask,fps);
            // Retail UpdateMain PC178..219 samples pause after combat/HUD
            // and suppresses it while the graphics fade rectangle is visible.
            if(parent!=null && !::graphics.IsFading() &&
                (::NativeInputDevices[0].b10==1 || ::NativeInputDevices[1].b10==1)) {
                foreach(device in ::NativeInputDevices)device.Lock();
                b.Pause();
            }
        };
        b.Terminate <- function(){
            ::talk.End();
            if("native_stage"in b && "actor"in b.native_stage.background)b.native_stage.background.actor.DisconnectRenderSlot();
            ::graphics.simpleBackground <- false;
            if(parent!=null)world.clear();
            // Release the old world before resetting RECORD or PLAY.
            if(!::NativeReplayMode && (parent!=null || ::replay.GetState()==::replay.PLAY))::replay.Reset();
            if(parent==null)::NativeEndBattle();
        };
        ::loop.Begin(b);
        if(::NativeReplayMode)b.End=::NativeEndBattle;
    };
    dofile("/menu_host.nut");
    if(!::NativeReplayMode && "parent_select"in settings && settings.parent_select) {
        if(cold){::NativeSelect <- dofile("/select_host.nut")();parent=::NativeSelect;}
        else {parent=dofile("/parent_select.nut")(settings.metadata);::sound.PreLoadBGM(settings.metadata.bgm_id);}
        ::input.ClearDeviceAssign <- function(device){if(device.assigned_side!=null)::NativeInputHost.AssignDevice(device.assigned_side,-2);device.assigned_side=null;};
        ::input.SetDeviceAssign <- function(side,id,device){device.assigned_side=side;device.device_id=id;::NativeInputHost.AssignDevice(side,id);};
        dofile("/config_host.nut")(settings.save_mode);
        if(NativeReplayHost.Readable("practice_ui_host.nut"))dofile("/practice_ui_host.nut")();
        if(NativeReplayHost.Readable("tutorial_ui_host.nut"))dofile("/tutorial_ui_host.nut")();
        if(NativeReplayHost.Readable("ending_host.nut"))dofile("/ending_host.nut")();
        // Calibrated entry861 has no preceding music cursor capture. Begin
        // the selected track here; subsequent worlds use retail BeginBattle.
        if(!cold && "NativeMusicInitialized"in getroottable())::sound.PlayBGM(settings.metadata.bgm_id);
        if("title_parent"in settings && settings.title_parent) {
            local prepareTitle=dofile("/title_host.nut");
            if("startLoading" in world)world.startLoading(prepareTitle);
            else prepareTitle(cold);
        }
        ::vs <- {};loadfile("/vs-scene.bin").call(::vs);
        // The original scene owns player creation,stage choice and loop entry.
        local initializeVS=::vs.Initialize;
        ::vs.Initialize=function(param) {
            dofile("/native_battle_services.nut")();
            initializeVS.call(this,param);
        };
        if(NativeReplayHost.Readable("tutorial_context_host.nut"))dofile("/tutorial_context_host.nut")();
    }
    if(!cold)beginWorld();
    return function(l,r,rate) {
        // Input adapters retain bit10 for the end-of-update pause decision;
        // their recorder/world masks contain only the ten fighter bits.
        left=l;right=r;fps=rate;systemMask=l|r;
        if(parent!=null) {
            parent.advanceInputs(l,r);
            local sampled=parent.inputs();left=sampled[0];right=sampled[1];
        }
        ::NativeUI.completeLoads();::NativeSceneUpdate();
        if("NativeActUI"in getroottable())::NativeActUI.advance();
        ::NativeMenuEffects.advance();
        if(!("uses_loop_tasks"in world.fade) || !world.fade.uses_loop_tasks)world.fade.update();
        // Confirm dialogs temporarily sit above battle; preserve its picture.
        if(parent!=null && ::loop.env_stack.find(world.scene)==null) {
            parent.advanceObjects();
            // Retail title EXIT empties the scene stack before its FadeOut
            // callback calls ExitGame. Keep presenting/updating that fade.
            return parent.packet()+"|"+world.fade.packet();
        }
        local packet=world.packet();
        if(newWorld){newWorld=false;return "NEW|"+packet;}
        return packet;
    };
};
