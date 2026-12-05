// Retain retail ed/staffroll and event commands. This installer creates no
// battle world and never advances battle.Update. Natural STORY completion and
// same-state pixels require their own references; direct leaf entry is diagnostic.
return function() {
    local data=dofile("/ending-data.nut"),compile=::manbow.CompileFile,loadCSV=::manbow.LoadCSV;
    if(::NativeReplayHost.Readable("ending-type1-data.nut")){
        local extra=dofile("/ending-type1-data.nut");
        foreach(name,value in extra.events)data.events[name] <- value;
        foreach(name,value in extra.textures)data.textures[name] <- value;
        data.scenarios.extend(extra.scenarios);data.staffroll_types.extend(extra.staffroll_types);
        foreach(id,value in extra.effects)::NativeExtraMenuEffects[id] <- value;
    }
    ::manbow.CompileFile=function(path,env) {
        if(path in data.scripts)return loadfile(data.scripts[path]).call(env);
        return compile(path,env);
    };
    ::manbow.LoadCSV=function(path) {
        if(path in data.csv)return ::NativeCSV.Load(data.csv[path]);
        if(path in data.events)return ::NativeCSV.LoadText(data.events[path]);
        return loadCSV(path);
    };
    foreach(path,entry in data.textures)::NativeUI.addTexture(path,entry);

    ::ed <- {};
    loadfile(data.scripts["data/system/ed/ed.nut"]).call(::ed);
    local staffInitialize=::ed.staffroll.Initialize;
    ::ed.staffroll.Initialize=function(type) {
        local types=("staffroll_types"in data)?data.staffroll_types:[0];
        if(types.find(type)==null)throw "staffroll type outside prepared ending resource set";
        return staffInitialize.call(this,type);
    };
    local initialize=::ed.Initialize;
    ::ed.Initialize=function() {
        if(data.scenarios.find(::story.name)==null)
            throw "ending scenario outside prepared nonbattle resource set: "+::story.name;
        // Defining optional ending UI must not change the title's task bag.
        // talk.Begin/End need these original collection operations only when
        // an ending is entered; never create or advance a battle world.
        if(!("task"in ::battle))::battle.task <- {};
        if(!("AddTask"in ::battle))::battle.AddTask <- loadfile("/ending-battle-AddTask.bin");
        if(!("DeleteTask"in ::battle))::battle.DeleteTask <- loadfile("/ending-battle-DeleteTask.bin");
        // Reuse a real device already installed by the STORY/player path.
        // Cold leaf entry alone needs the isolated retail Z/X/C+pad mapping.
        if(!::NativePlayerInputHost.IsDevice(::input_talk))
            dofile("/player_input_host.nut")(dofile("/actor-definitions.nut").input_methods);
        return initialize.call(this);
    };
};
