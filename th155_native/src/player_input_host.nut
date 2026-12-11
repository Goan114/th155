// Original player and system factories use the native counter/merge devices.
return function(files,systemOnly=false) {
    local engine=clone ::manbow;
    foreach(name in ["DeviceMapping","InputSingle","InputMulti"])engine[name] <- ::NativePlayerInputHost[name];
    engine.GetJoyNum <- ::NativeInputHost.PadCount;
    local tasks=[],root={manbow=engine,loop={AddTask=function(task){tasks.append(task);}}};root.setdelegate(getroottable());
    local module={button_list={up=0,down=0,left=0,right=0,b0=0,b1=1,b2=2,b3=3,b4=4,b10=10}};
    foreach(name,path in files)module[name] <- loadfile(path);
    // Retail input_talk has its own keyboard/pad mapping,independent of the
    // configured player keys.
    root.input <- module;
    if(!::NativePlayerInputHost.IsDevice(::input_talk)) {
        ::NativePlayerInputHost.Call(root,loadfile("/player-input-module.bin"),module,[]);
        ::input_talk=root.input_talk;
        // The original module already updates these devices in its task.
        // Reuse them for menus instead of collapsing raw directions into bits.
        // Headerless calibrated mask callers retain their existing adapter.
        class SystemInput {
            device=null;legacy=null;
            constructor(value,fallback){device=value;legacy=fallback;}
            function Current(){return ::NativeInputHost.Active()?device:legacy;}
            function _get(name){return Current()[name];}
            function _set(name,value){Current()[name]=value;}
            function Update(){Current().Update();}
            function Lock(){Current().Lock();}
            function GetLastDevice(){return Current().GetLastDevice();}
            function Clear(){
                if(::NativeInputHost.Active())device.Clear();
                else foreach(name in ["x","y","b0","b1","b2","b3","b4","b5","b10"])legacy[name]=0;
            }
        }
        ::NativeInstallSystemInput <- function(){
            if("Current"in ::input_all)return;
            local legacyFactory=::input.CreateSystemInputDevice,legacyMulti=::manbow.InputMulti;
            class SystemMulti extends SystemInput {
                constructor(){base.constructor(::NativePlayerInputHost.InputMulti(),legacyMulti());}
                function Append(source){device.Append(source.device);legacy.Append(source.legacy);}
                function Release(){device.Release();legacy.Release();}
            }
            // Character-select composes its stage device after this installer.
            // Preserve original held-counter arbitration across menu sources.
            ::manbow.InputMulti=SystemMulti;
            ::input_all=SystemInput(root.input_all,::input_all);
            ::input.CreateSystemInputDevice=function(id){
                local device=::NativePlayerInputHost.Call(root,module.CreateSystemInputDevice,module,[id]);
                return device==null?null:SystemInput(device,legacyFactory(id));
            };
        };
        ::NativeInstallSystemInput();
        foreach(task in tasks)::loop.AddTask({Update=function(){::NativePlayerInputHost.Call(root,task.Update,task,[]);}});
    }
    if(systemOnly)return;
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
