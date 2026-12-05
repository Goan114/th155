// Install the original practice menu without inventing a practice battle.
// Call after config_host and the shared menu/UI installer. The caller owns
// the real practice scene and its battle/input interfaces.
return function() {
    local files=dofile("/menu-files.nut");
    if(!("practice"in ::config))throw "practice UI requires the original config.practice model";
    // The scene's top level defines the original option arrays consumed by
    // the page. Its Initialize/world-creation method is deliberately not run.
    ::practice <- {};
    loadfile(files.scripts["data/script/scene/practice.nut"]).call(::practice);
    ::menu.practice <- {};
    loadfile(files.scripts["data/system/practice/practice.nut"]).call(::menu.practice);
    local page=::menu.practice;
    page._anime_task <- {anime=page.anime.weakref(),count=0,Update=loadfile("/menu-anime-task.bin")};
    page.BeginAnime <- loadfile("/menu-BeginAnime.bin");
    page.EndAnime <- loadfile("/menu-EndAnime.bin");
    local delayed=loadfile("/menu-EndAnimeDelayed.bin");
    page.EndAnimeDelayed <- function(count=30){delayed.call(this,count);};

    local initialize=page.Initialize;
    page.Initialize=function() {
        if(!("team"in ::battle) || ::battle.team.len()!=2 || !("macro_state"in ::battle))
            throw "practice UI boundary: a real practice battle/team/macro state is required";
        foreach(team in ::battle.team)
            if(!("master_name"in team) || !("slave_name"in team))
                throw "practice UI boundary: real selected team names are required";
        if(::battle.macro_state && !("StopMacro"in ::battle))
            throw "practice UI boundary: missing battle.StopMacro";
        return initialize.call(this);
    };
    // Check before the original Terminate writes config or assigns devices.
    // These APIs belong to the practice battle; no no-op adapters are added.
    local terminate=page.Terminate;
    page.Terminate=function() {
        foreach(name in ["macro_state","Apply"])
            if(!(name in ::battle))throw "practice UI boundary: missing battle."+name;
        if(::battle.macro_state) {
            if(!("PracticeRestart"in ::battle))throw "practice UI boundary: missing battle.PracticeRestart";
        }
        else foreach(name in ["ClearDeviceAssign","SetDeviceAssign","SetDeviceAssignPractice2P"])
            if(!(name in ::input))throw "practice UI boundary: missing input."+name;
        return terminate.call(this);
    };
    local guarded=function(callback,required) {
        return function() {
            if(!(required in ::battle))throw "practice UI boundary: missing battle."+required;
            return callback.call(this);
        };
    };
    foreach(key,method in {reset="PracticeRestart",macro_play="PlayMacro",macro_record="RecordMacro"})
        page.proc[key]=guarded(page.proc[key],method);
    return page;
};
