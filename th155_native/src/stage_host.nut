// The supported shrine follows retail stage.Load's graphics.background branch.
// The selection is made on stage load, not while a paused option is edited.
return function() {
    local stage={background={id=1}};
    local simple=::config.graphics.background!=0;
    ::graphics.simpleBackground <- simple;
    if(simple)loadfile("/bg-min.bin").call(stage.background);
    else if(NativeReplayHost.Readable("stage3d_host.nut")) {
        if(!("NativeStage3D"in getroottable()))dofile("/stage3d_host.nut");
        NativeStage3D.Reset();
        loadfile("/stage3d-bg01.bin").call(stage.background);
    }
    return stage;
};
