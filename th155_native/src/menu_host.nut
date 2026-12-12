// Original dialog,choice cursor,menu strings and help animations. Global
// cursor petals use the shared native EFT clock and point implementation.
local files=dofile("/menu-files.nut"),compile=::manbow.CompileFile,csv=::manbow.LoadCSV;
::manbow.CompileFile=function(path,env){if(path in files.scripts)loadfile(files.scripts[path]).call(env);else compile(path,env);};
::manbow.LoadCSV=function(path){return path in files.csv?NativeCSV.Load(files.csv[path]):csv(path);};
foreach(path,entry in files.textures)::NativeUI.addTexture(path,entry);
loadfile(files.scripts["data/system/component/cursor.nut"]).call(getroottable());
::menu <- {common={},cursor={},help={},pause={},back={}};
::graphics.slot.overlay <- {};
loadfile(files.scripts["data/system/component/menu_common.nut"]).call(::menu.common);
loadfile(files.scripts["data/system/help/help.nut"]).call(::menu.help);
local effectBase=::effect.Create,live=[],extra="NativeExtraMenuEffects"in getroottable()?::NativeExtraMenuEffects:{};
class CursorEffect extends ::manbow.Sprite {
    kind=4;width=1;height=1;definition=null;emitters=null;emitting=true;emitX=0;emitY=0;
    updateFlags=0;
    constructor(data,pos) {
        base.constructor();definition=data;atlas=data.atlas;emitters=[];
        x=emitX=pos.x;y=emitY=pos.y;
        foreach(row in data.emitters)emitters.append({handle=EffectPoint.PrepareEmitterFrom(data.file,row[0]),index=row[0],bank=row[1],points=[],active=true,started=false});
    }
    // Global effects also target background2d slots after a completed ending.
    // Preserve the original source slot order/projection through NativeUI;
    // the legacy HUD-only base connector has no packet route for these slots.
    function ConnectRenderSlot(slot,order){::NativeUI.connect(this,order,0,slot);}
    function Release(){emitting=false;foreach(e in emitters){e.points.clear();e.active=false;}DisconnectRenderSlot();}
    function Packet() {
        local text="[",comma="";
        foreach(e in emitters)foreach(p in e.points) {
            local row=EffectPoint.Snapshot(p);row[0]=e.bank;
            text+=comma+"[";comma=",";
            foreach(j,value in row)text+=(j?",":"")+(typeof value=="integer"?format("%d",value):format("%.9g",value));
            text+="]";
        }
        return text+"]";
    }
}
local createEffect=function(id,pos,flags) {
    if(flags!=65536)throw "unsupported menu effect request";
    local data;
    if(id in extra)data=extra[id];
    else if(id==0 || id==1){local row=files.effects[id];data={file=row[0],atlas=row[1],emitters=[[0,row[2]]]};}
    else throw "unprepared menu effect ID";
    local o=CursorEffect(data,pos);live.append(o);return o;
};
::manbow.effect <- {CreateActor=createEffect};
::manbow.effect.SetUpdateMask <- ::NativeEffectMaskHost.SetUpdateMask;
dofile("/effect_camera_host.nut");
::effect.MASK_GLOBAL <- 65536;
::effect.mask <- ::effect.MASK_GLOBAL;
::effect.AddUpdateMask <- loadfile("/effect-api-AddUpdateMask.bin");
::effect.Update <- loadfile("/effect-api-Update.bin");
::loop.AddTask(::effect);
::effect.Create=function(id,pos,args,slot,priority,flags) {
    if(id>1 && !(id in extra))return effectBase(id,pos,args,slot,priority,flags);
    local o=createEffect(id,pos,flags);o.ConnectRenderSlot(slot,priority);
};
::NativeMenuEffects <- {
    parallel=true,
    Snapshot=function(){
        local result=[];
        foreach(o in live){
            local row={file=o.definition.file,emitting=o.emitting,connected=o.priority!=null,emitters=[]};
            foreach(e in o.emitters)row.emitters.append({index=e.index,points=e.points.len(),active=e.active,started=e.started});
            result.append(row);
        }
        return result;
    },
    clear=function(){foreach(o in live)o.Release();live.clear();},
    advance=function() {
        // Retail refresh clears root flags,then4c75a0 adds pause bit0 to
        // nonmatching groups. Keep the object and its render state alive.
        foreach(o in live)o.updateFlags=::NativeEffectMaskHost.UpdateFlags(65536,0);
        // Retail 4e5fe0 initializes the group, then dispatches its emission
        // callbacks. 4e61a0 runs particle updates only after that pass ends.
        foreach(o in live)foreach(e in o.emitters)
            if(!(o.updateFlags&1) && !e.started && e.active){EffectPoint.StartEmitter(e.handle);e.started=true;}
        if("NativeCombatEffects"in getroottable())::NativeCombatEffects.prepare();
        ::NativeEmbeddedEffects.Prepare();
        local requests=[],targets=[];
        foreach(o in live)foreach(e in o.emitters) {
            if(!(o.updateFlags&1) && o.emitting && e.active) {
                requests.append([e.handle,o.emitX,o.emitY,1.0,0.0,0.0,1.0,e.points.len()]);targets.append(e.points);
            }
        }
        foreach(i,spawned in EffectPoint.EmitBatch(requests,parallel))foreach(p in spawned)targets[i].append(p);
        if("NativeCombatEffects"in getroottable())::NativeCombatEffects.emit();
        ::NativeEmbeddedEffects.Emit();
        foreach(o in live) {
            if(!(o.updateFlags&1)) {
            local alive=false;
            foreach(e in o.emitters) {
                // The engine queues live particles in emission order.
                EffectPoint.AdvanceBatch(e.points,parallel);
                if(e.active && !EffectPoint.EmitterAlive(e.handle))e.active=false;
                if(e.points.len() || (o.emitting && e.active))alive=true;
            }
            if(!alive)o.emitting=false;
            }
            // Retail emission consumes the root's previously committed world
            // transform. Script x/y writes become the next pass's origin.
            o.emitX=o.x;o.emitY=o.y;
        }
        for(local i=live.len()-1;i>=0;--i)if(!live[i].emitting) {
            live[i].DisconnectRenderSlot();live.remove(i);
        }
        if("NativeCombatEffects"in getroottable())::NativeCombatEffects.updateParticles();
        ::NativeEmbeddedEffects.Update();
    }
};
loadfile(files.scripts["data/system/cursor/cursor.nut"]).call(::menu.cursor);
loadfile(files.scripts["data/system/component/ui_base.nut"]).call(getroottable());
loadfile(files.scripts["data/system/dialog/dialog.nut"]).call(getroottable());
loadfile(files.scripts["data/system/back/back.nut"]).call(::menu.back);
loadfile(files.scripts["data/system/pause/pause.nut"]).call(::menu.pause);
::menu.pause._anime_task <- {};
::menu.pause.BeginAnime <- loadfile("/menu-BeginAnime.bin");
::menu.pause.EndAnime <- loadfile("/menu-EndAnime.bin");
::menu.music_room <- {};
loadfile(files.scripts["data/system/music_room/music_room.nut"]).call(::menu.music_room);
::menu.music_room._anime_task <- {anime=::menu.music_room.anime.weakref(),count=0,Update=loadfile("/menu-anime-task.bin")};
::menu.music_room.BeginAnime <- loadfile("/menu-BeginAnime.bin");
::menu.music_room.EndAnime <- loadfile("/menu-EndAnime.bin");
::menu.replay_select <- {};
loadfile(files.scripts["data/system/replay_select/replay_select.nut"]).call(::menu.replay_select);
// The original help script registers on Set/Reset and removes itself in In/Out.
// Eager registration changes the async task table during boot and the OP.
