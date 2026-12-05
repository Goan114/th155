// Install the byte-preserved tutorial page and ACT lifecycle methods.
// This does not create the tutorial battle or replace title.proc.tutorial.
return function() {
    dofile("/act_ui_host.nut");
    ::menu.tutorial <- {};
    ::manbow.CompileFile("data/system/tutorial/tutorial.nut",::menu.tutorial);
    local page=::menu.tutorial;
    page._act_task <- {act=page.act.weakref(),count=0,Update=loadfile("/menu-act-task.bin")};
    page.BeginAct <- loadfile("/menu-BeginAct.bin");
    page.EndAct <- loadfile("/menu-EndAct.bin");
    local delayed=loadfile("/menu-EndActDelayed.bin");
    page.EndActDelayed <- function(count=30){delayed.call(this,count);};
    local requireContext=function() {
        if(!("battle"in getroottable()) || !("team"in ::battle) || ::battle.team.len()!=2)
            throw "tutorial UI boundary: a real battle/team context is required";
        if(!("SetDeviceAssign"in ::input))throw "tutorial UI boundary: missing input.SetDeviceAssign";
        foreach(team in ::battle.team)
            if(!("input"in team) || !("device_id"in team))
                throw "tutorial UI boundary: real team inputs and device IDs are required";
    };
    local initialize=page.Initialize,terminate=page.Terminate;
    page.Initialize=function(){requireContext();return initialize.call(this);};
    page.Terminate=function(){requireContext();return terminate.call(this);};
    return page;
};
