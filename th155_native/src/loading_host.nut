// The retail boot scene calls the module loader once, then actor.Initialize.
// Provide the prepared fixed-team title and the two shared PAT timing banks.
return function(prepareTitle) {
    ::Sleep <- ::NativeWindowHost.SleepMS;
    local compile=::manbow.CompileFile;
    ::manbow.CompileFile=function(path,env) {
        if(path!="data/script/initialize.nut")return compile(path,env);
        ::manbow.CompileFile=compile;
        prepareTitle(true,false);
    };
    class StartupActorManager {
        timing=null;charge=null;
        function LoadAnimationData(path,palette) {
            if(path=="data/actor/effect/effect.pat")timing=dofile("/effect-timing.nut");
            else if(path=="data/actor/common/common.pat") {
                timing=dofile("/power-timing.nut");
                charge=dofile("/charge-timing.nut");
            }
            else throw "unprepared actor pattern: "+path;
        }
    }
    ::manbow.Actor2DManager <- StartupActorManager;
    ::actor.effect_mgr <- null;
    ::actor.common_mgr <- null;
    ::actor.story_effect_mgr <- null;
    ::actor.Initialize <- loadfile("/loading-actor-init.bin");
    ::boot <- {};
    loadfile("/loading-scene.bin").call(::boot);
    ::graphics.fade_rect.alpha=1.0;
    ::boot.Initialize();
};
