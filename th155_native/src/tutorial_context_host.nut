// Retain the original tutorial scene on current unrestricted native services.
return function() {
    ::tutorial <- {};
    loadfile("/tutorial-context-scene.bin").call(::tutorial);
    local initialize=::tutorial.Initialize;
    ::tutorial.Initialize=function() {
        dofile("/native_battle_services.nut")();
        local compile=::manbow.CompileFile;
        ::manbow.CompileFile=function(path,env) {
            // Preparation proves this optional original path absent from both PAKs.
            if(path=="data/actor/reimu_tutorial_init.nut")return false;
            return compile(path,env);
        };
        return initialize.call(this);
    };
};
