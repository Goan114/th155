// Native recorder backing the unchanged replay.nut selection/naming policy.
return function(initialCount,metadata=null) {
    local recordDeviceIds=metadata!=null && "device_id"in metadata?metadata.device_id.slice(0):null;
    class InputRecorder {
        userdata=null;handle=null;devices=null;playing=false;automatic=false;
        constructor(){handle=NativeReplayHost.Create();devices=[];}
        function SetDevice(slot,device){
            if(slot>=devices.len())devices.resize(slot+1);devices[slot]=device;
            local native="NativePlayerInputHost"in getroottable() && NativePlayerInputHost.IsDevice(device);
            // Manual mask adapters own the same slot without a native input callback.
            NativeReplayHost.SetDevice(handle,slot,native?device:null);
            if(native)automatic=true;
        }
        function BeginRecord(slot){NativeReplayHost.Begin(handle,slot);}
        function ResetDevice(slot){NativeReplayHost.ResetDevice(handle,slot);}
        function Update(){
            if(automatic)return; // Native devices consume/record at their actual Update call.
            if(playing){
                local masks=NativeReplayHost.Next(handle);
                // TFRP stores pause at bit14; the session sampler uses bit10.
                foreach(i,bits in masks)masks[i]=(bits&1023)|((bits&16384)?1024:0);
                ::NativeTalkInput(masks[0],masks[1]);
            }
            else foreach(slot,device in devices) {
                local pause="b10"in device && device.b10>0 &&
                    (recordDeviceIds==null || recordDeviceIds[slot]>=-1);
                NativeReplayHost.Append(handle,slot,device.mask|(pause?16384:0));
            }
        }
        function Save(path,version){return NativeReplayHost.Save(handle,path,version,userdata);}
        function Load(path,version){userdata=NativeReplayHost.Load(handle,path,version);return userdata!=null;}
        function BeginPlay(slot){NativeReplayHost.BeginPlay(handle,slot);playing=true;}
        function IsFinished(slot){return NativeReplayHost.IsFinished(handle,slot);}
        static function EnumFile(path,filter,version,result){
            NativeReplayHost.EnumReplayHeaders(path,filter,version,result);
        }
        static function LoadHeader(path,version,...){
            if(vargv.len()>1)throw "wrong number of parameters";
            if(vargv.len()==1 && typeof vargv[0]!="table")return false;
            local header=NativeReplayHost.Header(path,version);
            if(vargv.len()==0)return header;
            if(header==null)return false;
            foreach(key,value in header)vargv[0][key] <- value;
            return true;
        }
        static function LoadHeaderBackground(path,version,context,callback){
            local header=NativeReplayHost.Header(path,version);
            ::NativeUI.load(context,function(){callback.call(this,header);});
        }
    }
    class FileReader {function Open(path){return NativeReplayHost.Readable(path);}}
    ::manbow.InputRecorder <- InputRecorder;::manbow.FileReader <- FileReader;
    ::manbow.CreateDirectory <- NativeReplayHost.CreateDirectory;
    ::manbow.EnumFile <- function(path,filter){
        if(filter!=null)throw "native directory filter is not yet supported";
        return NativeReplayHost.EnumFile(path);
    };
    ::manbow.CreateDirectory("replay");
    ::manbow.CreateDirectory("macro");
    ::GetReplayVersion <- function(){return 1551210;};
    ::GetVersionString <- loadfile("/title-GetVersionString.bin");
    local settings=dofile("/native-session.nut");
    // Configuration belongs to the session; a fresh recorder must retain all
    // user choices,including options not used by the current local match.
    if(!("replay"in ::config))::config.replay <- {save_mode=settings.save_mode};
    ::network.IsActive <- function(){return inst!=null;};
    ::network.IsPlaying <- function(){return inst!=null;};
    ::replay <- {};loadfile("/ce73305a.bin").call(::replay);
    if(!::NativeReplayMode && initialCount!=null) {
        // replay.Save creates nested date folders; the game startup owns the
        // root directory, which this battle-only entry must also provide.
        local userdata=metadata==null?settings.metadata:metadata;
        local gameMode=userdata.game_mode;
        if(typeof userdata=="instance") {
            local fields={};
            foreach(key in userdata.param_list)fields[key] <- userdata[key];
            userdata=fields;
        }
        ::replay.Create(gameMode);::replay.SetUserData(userdata);
        ::replay.Record(::NativeInputDevices,0);
        // The calibrated battle enters at count861; the corresponding real
        // replay prefix is neutral and has already consumed its logic seed.
        NativeReplayHost.Prime(::replay.recorder.handle,initialCount);
    }
};
