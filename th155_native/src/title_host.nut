// Reconstruct the retained title beneath a calibrated VS selection parent.
// Return-to-title uses retail Resume; cold-start OP is a separate lifecycle.
return function(cold=false,begin=true) {
    local files=dofile("/menu-files.nut"),profile=dofile("/title-profile.nut");
    ::graphics.CreateSprite <- loadfile("/graphics-create-sprite.bin");
    ::current_version <- profile.updater_version;
    ::GetUpdaterVersion <- loadfile("/title-GetUpdaterVersion.bin");
    ::GetVersionString <- loadfile("/title-GetVersionString.bin");
    // Offline INFORMATION DLL state: no request object and cached version-1.
    // This adapter does not implement online updater traffic.
    ::INFORMATION <- {
        GetNewestVersion=function(){return profile.offline_newest_version;},
        // The native candidate keeps the offline updater boundary. No network
        // request is created;its settled cached version remains-1.
        UpdateNewestVersion=function(product){if(product!="th155")throw "unexpected updater product";}
    };
    ::ExitGame <- ::NativeEndBattle;
    ::menu.title <- {};loadfile(files.scripts["data/system/title/title.nut"]).call(::menu.title);
    local title=::menu.title;
    if(cold) {
        // Retail initialize.nut lines55..57 seed the gameplay/menu CRT stream
        // from timeGetTime after loading modules. The effect pool is separate.
        // The loading scene reads a module clock between the start timer
        // and srand. Its value is unused by the offline module adapter.
        // Without it the wait loop still consumes the same total reads,
        // but the CRT seed comes from the preceding timestamp.
        if(!begin)::manbow.timeGetTime();
        srand(::manbow.timeGetTime());
        if(begin)title.Initialize();
    }
    else {
        title.Update <- title.UpdateMain;title.cursor.val=title.item.find("vs_player");
        ::loop.env_stack.insert(0,title);
    }
    return title;
};
