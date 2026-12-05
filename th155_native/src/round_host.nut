// VS round decisions execute the effective retail closure. This adapter owns
// the local group clock/mask and exposes the existing command and HUD hosts.
return function(actors,initialCount) {
    local b=::battle,hudTeams=b.team;
    ::trophy <- {};loadfile("/30f25ad1.bin").call(::trophy);
    ::talk <- dofile("/result_message.nut")();
    if("NativeFontHost" in getroottable())dofile("/talk_host.nut")(::talk,actors);
    loadfile("/f6cb92a1.bin").call(b);
    local fresh=initialCount==0;
    b.round=fresh?0:1;b.state=fresh?0:8;b.time=fresh?8910:9361-initialCount;
    b.count <- initialCount;b.demoCount <- fresh?0:190;
    b.enableTimeCount <- true;b.enable_contact_test <- true;b.is_time_stop <- false;
    b.endWinDemo <- [!fresh,!fresh];b.endLoseDemo <- [false,false];b.skipDemo <- [false,false];
    b.battleUpdate <- b.Game_BattleUpdate;
    b.infoActor <- null;
    b.SetTimeStop <- function(value){time_stop_count=value;};
    b.SetSlow <- function(value){slow_count=value;};
    b.task <- {};
    b.AddTask <- function(object){task[object.tostring()] <- object;};
    b.DeleteTask <- function(object){local key=object.tostring();if(key in task)delete task[key];};
    if("NativeReplayMode" in getroottable() && ::NativeReplayMode) {
        // Select the unmodified replay BeginResult override. Its menu/pause
        // monitor belongs to the replay UI, outside this battle-only host.
        local replay={AddTask=function(object){this.monitor <- object;}};
        loadfile("/9fbfcc21.bin").call(replay);
        b.BeginResult=replay.BeginResult;
        b.End <- ::NativeEndBattle;
    }
    else if("replay"in getroottable() && ::replay.GetState()==::replay.PLAY)
        loadfile("/9fbfcc21.bin").call(b);
    if("sound"in getroottable())::sound.PlaySE=::PlaySE;
    else ::sound <- {PlaySE=::PlaySE};
    foreach(p in actors) {
        p.team.CheckKO <- ::PlayerTeamData.CheckKO;
    }
    return {
        begin=function() {
            loadfile("/bgm-title.bin").call(b);
            b.team=[actors[0].team,actors[1].team];b.Begin();b.team=hudTeams;
        },
        beginFrame=function(tick) {
            b.count=tick-1;
            b.is_time_stop=b.time_stop_count>0;
            if(b.is_time_stop)--b.time_stop_count;
            else if(b.slow_count>0){--b.slow_count;b.is_time_stop=(b.slow_count&1)!=0;}
            return b.is_time_stop;
        },
        afterCollision=function(tick) {
            b.team=[actors[0].team,actors[1].team];
            b.battleUpdate();
            // Round/victory closures can change the current role after the
            // player update pass. Publish that original selection this frame.
            foreach(i,p in actors)if(p!=p.team.current) {
                p.isActive=false;actors[i]=p.team.current;actors[i].isActive=true;
                actors[0].opponent=actors[1];actors[1].opponent=actors[0];
            }
            if(b.time_stop_count>0)foreach(p in actors){p.vx=0.0;p.vy=0.0;}
            b.team=hudTeams;b.count=tick;
        },
        endFrame=function(){foreach(object in b.task)object.Update();}
    };
};
