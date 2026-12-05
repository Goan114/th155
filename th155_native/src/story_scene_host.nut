// Retail STORY owns its parameters, stage rows and role/palette/mode decisions.
// The actor-definition boundary is installed when a story is actually started.
local files=dofile("/actor-definitions.nut");
if(!("NativeStoryDialogueFiles" in getroottable())) {
    ::NativeStoryDialogueFiles <- dofile("/native-dialogue-files.nut");
    local previous=::manbow.LoadCSV;
    ::manbow.LoadCSV=function(path) {
        if(path in ::NativeStoryDialogueFiles)
            return NativeCSV.LoadText(::NativeStoryDialogueFiles[path]);
        return previous(path);
    };
}
::story <- {};
loadfile(files.scripts["data/script/scene/story.nut"]).call(::story);
local initialize=::story.Initialize;
local spellTables=::NativeReplayHost.Readable("native-story-spell-tables.nut")?dofile("/native-story-spell-tables.nut"):null;
::story.Initialize=function(param) {
    if(spellTables!=null)::NativeSelect.registerCSV(spellTables);
    dofile("/native_battle_services.nut")();
    initialize.call(this,param);
};
