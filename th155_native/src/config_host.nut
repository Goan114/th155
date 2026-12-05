// Original configuration model/menu; native adapters own display and storage.
return function(saveMode) {
    local files=dofile("/menu-files.nut"),language=::config.lang,fresh=!NativeReplayHost.Readable("system.dat");
    ::config <- {};loadfile(files.scripts["data/script/config.nut"]).call(::config);
    local save=::config.Save;
    ::config.Save=function(){save.call(this);::NativeInputHost.ApplyBindings(input);};
    ::NativeInputHost.ApplyBindings(::config.input);
    // The original module loads/saves its defaults on entry. Preserve the
    // established native language/save preference only on the first launch.
    if(fresh){::config.lang=language;::config.replay.save_mode=saveMode;::config.Save();}
    local volumeSE=("NativeAudioInitialized"in getroottable())?::sound.SetVolumeSE:null;
    ::sound.SetVolumeSE <- function(value){::NativeAudioVolumeSE <- value;if(volumeSE!=null)volumeSE.call(::sound,value);};
    local volumeBGM=("NativeMusicInitialized"in getroottable())?::sound.SetVolumeBGM:null;
    ::sound.SetVolumeBGM <- function(value){::NativeAudioVolumeBGM <- value;if(volumeBGM!=null)volumeBGM.call(::sound,value);};
    ::SetWindowMode <- function(width,height,fullscreen,vsync,extra) {
        if(width || height || extra)throw "display adapter supports the original fixed-resolution config request";
        NativeWindowHost.SetMode(fullscreen!=0,vsync!=0);
    };
    ::config.Apply();
    ::menu.config <- {};loadfile(files.scripts["data/system/config/config.nut"]).call(::menu.config);
    ::menu.key_config <- {};loadfile(files.scripts["data/system/key_config/key_config.nut"]).call(::menu.key_config);
    ::manbow.GetKeyboardState <- ::NativeInputHost.GetKeyboardState;
    ::manbow.GetPadButtonState <- ::NativeInputHost.GetPadButtonState;
    if("NativeTextInputHost"in getroottable())foreach(name in ["SetIMEText","SetIMECursor","BeginIME","EndIME",
        "GetIMEState","IsFinishedIME","IsKeyDown","GetClipboardString"])::manbow[name] <- ::NativeTextInputHost[name];
    local pages=[::menu.config,::menu.key_config];
    foreach(page in pages) {
    page._anime_task <- {anime=page.anime.weakref(),count=0,Update=loadfile("/menu-anime-task.bin")};
    page.BeginAnime <- loadfile("/menu-BeginAnime.bin");page.EndAnime <- loadfile("/menu-EndAnime.bin");
    local delayed=loadfile("/menu-EndAnimeDelayed.bin");
    page.EndAnimeDelayed <- function(count=30){delayed.call(this,count);};
    }
};
