// Original player factories use native devices. UI migration is separate.
return function(files) {
    local engine=clone ::manbow;
    foreach(name in ["DeviceMapping","InputSingle","InputMulti"])engine[name] <- ::NativePlayerInputHost[name];
    engine.GetJoyNum <- ::NativeInputHost.PadCount;
    local tasks=[],root={manbow=engine,loop={AddTask=function(task){tasks.append(task);}}};root.setdelegate(getroottable());
    local module={button_list={up=0,down=0,left=0,right=0,b0=0,b1=1,b2=2,b3=3,b4=4,b10=10}};
    foreach(name,path in files)module[name] <- loadfile(path);
    // Retail input_talk has its own keyboard/pad mapping,independent of the
    // configured player keys. Keep the menu devices in their existing scope.
    root.input <- module;
    if(!::NativePlayerInputHost.IsDevice(::input_talk)) {
        ::NativePlayerInputHost.Call(root,loadfile("/player-input-module.bin"),module,[]);
        ::input_talk=root.input_talk;
        foreach(task in tasks)::loop.AddTask({Update=function(){::NativePlayerInputHost.Call(root,task.Update,task,[]);}});
    }
    local call=function(name,args){return ::NativePlayerInputHost.Call(root,module[name],module,args);};
    ::input.CreatePlayerInputDevice <- function(side,id){return call("CreatePlayerInputDevice",[side,id]);};
    ::input.CreatePlayerInputDeviceLocal <- function(side,id){return call("CreatePlayerInputDeviceLocal",[side,id]);};
    ::input.CreatePlayerInputDevicePractice2P <- function(id){return call("CreatePlayerInputDevicePractice2P",[id]);};
    local assign=::input.SetDeviceAssign,clear=::input.ClearDeviceAssign;
    ::input.SetDeviceAssign=function(side,id,device){
        if(::NativePlayerInputHost.IsDevice(device))return call("SetDeviceAssign",[side,id,device]);
        return assign(side,id,device);
    };
    ::input.ClearDeviceAssign=function(device){
        if(device==null || ::NativePlayerInputHost.IsDevice(device))return call("ClearDeviceAssign",[device]);
        return clear(device);
    };
    ::input.SetDeviceAssignPractice2P <- function(id,device){return call("SetDeviceAssignPractice2P",[id,device]);};
};
