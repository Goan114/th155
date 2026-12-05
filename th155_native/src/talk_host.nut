// Run the original dialogue parser/coroutines. Texture completion is dispatched
// at the next local frame boundary; its original asynchronous timing is pending.
return function(environment,actors) {
    local scripts=dofile("/talk-script-files.nut"),compile=::manbow.CompileFile;
    if(!("NativeTalkResources"in getroottable())) {
    ::NativeTalkResources <- dofile("/talk_resources.nut");
    ::manbow.CompileFile = function(path,env) {
        if(path in scripts)loadfile(scripts[path]).call(env);
        else compile(path,env);
    };
    ::manbow.Vector3 <- ::BattleVector3;
    ::Vector3 <- ::manbow.Vector3;
    }
    ::actor.LoadAnimationData <- ::NativeTalkResources;
    local mask=0,devices=[];
    foreach(i,p in actors) {
        local device={assigned_side=i,device_id=-1,mask=0,b0=0,b1=0,b2=0,b3=0,b4=0,b5=0,b10=0,
            Lock=function(){::NativeLockInput();}};
        devices.append(device);p.team.input <- device;
    }
    ::NativeInputDevices <- devices;
    ::input_talk <- {
        b0=0,b1=0,b2=0,
        Update=function() {b0=(mask&16)?b0+1:0;b1=(mask&32)?b1+1:0;b2=(mask&64)?b2+1:0;},
        Clear=function(){b0=b1=b2=0;}
    };
    ::NativeTalkInput <- function(left,right) {
        mask=0;
        foreach(i,device in devices) {
            local bits=device.assigned_side==null?0:device.assigned_side==0?left:right;
            device.mask=bits&1023;mask=mask|device.mask;
            foreach(j,key in ["b0","b1","b2","b3","b4","b5"])devices[i][key]=(bits&(16<<j))?devices[i][key]+1:0;
            device.b10=(bits&1024)?device.b10+1:0;
        }
    };
    loadfile(scripts["data/script/talk/talk.nut"]).call(environment);
};
