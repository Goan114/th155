// Character-select native adapters. The original action and animation scripts
// retain their control flow. The optional calibrated-entry session retains
// this menu across match termination and creates its next native world.
return function() {
    local data=dofile("/select-data.nut"),story=dofile("/story-select-data.nut"),compile=::manbow.CompileFile,nativePatterns=dofile("/native-ui-patterns.nut");
    foreach(path,script in story.scripts)data.scripts[path] <- script;
    foreach(path,texture in story.textures)data.textures[path] <- texture;
    foreach(path,table in story.csv)data.csv[path] <- table;
    foreach(path,pattern in dofile("/select-localized.nut"))data.patterns[path] <- pattern;
    ::manbow.CompileFile=function(path,env) {
        if(path in data.scripts)loadfile(data.scripts[path]).call(env);
        else compile(path,env);
    };
    local loadJSON=::manbow.LoadJSONtoTable;
    ::manbow.LoadJSONtoTable=function(path,destination) {
        if(path==story.portraits) {
            foreach(key,value in dofile("/story-pictures.nut"))destination[key] <- value;
            return true;
        }
        if(path!=data.portraits)return loadJSON(path,destination);
        foreach(key,value in dofile("/select-portraits.nut"))destination[key] <- value;
        return true;
    };
    foreach(path,entry in data.textures)::NativeUI.addTexture(path,entry);
    ::graphics.slot.ui <- {};
    ::graphics.slot.background2d_0 <- {};
    local matrixBase=::manbow.Matrix;
    class SelectMatrix extends matrixBase {
        raw=null;
        constructor(){SetIdentity();}
        function Sync(){sx=raw[0];xy=raw[1];yx=raw[4];sy=raw[5];x=raw[12];y=raw[13];}
        function SetIdentity(){raw=[1.0,0,0,0,0,1.0,0,0,0,0,1.0,0,0,0,0,1.0];Sync();}
        function Set(m) {
            raw="raw"in m?clone m.raw:[m.sx,m.xy,0,0,m.yx,m.sy,0,0,0,0,1.0,0,m.x,m.y,0,1.0];Sync();
        }
        function SetTranslation(dx,dy,dz){SetIdentity();Translate(dx,dy,dz);}
        // Original4422c0 copies the three translation words into its output.
        function GetTranslation(v){v.x=raw[12];v.y=raw[13];v.z=raw[14];}
        function SetScaling(dx,dy,dz){SetIdentity();Scale(dx,dy,dz);}
        function SetRotation(rx,ry,rz){raw=NativeFontHost.Rotation3D(rx,ry,rz);Sync();}
        function Translate(dx,dy,dz){raw[12]+=dx;raw[13]+=dy;raw[14]+=dz;Sync();}
        function Scale(dx,dy,dz){for(local row=0;row<4;++row){raw[4*row]*=dx;raw[4*row+1]*=dy;raw[4*row+2]*=dz;}Sync();}
        function Rotate(rx,ry,rz){raw=NativeFontHost.MatrixMultiply(raw,NativeFontHost.Rotation3D(rx,ry,rz));Sync();}
        function Multiply(m){
            local right=SelectMatrix();right.Set(m);raw=NativeFontHost.MatrixMultiply(raw,right.raw);Sync();
        }
    }
    ::manbow.Matrix=SelectMatrix;

    local basePart=::manbow.AnimationController2D,objects=[];
    class AnimationProperty {
        id=0;index=0;texture_name="";width=0;height=0;offset_x=0;offset_y=0;
        frame=1;filter=0;is_loop=false;left=0;top=0;
    }
    class AnimationSet {
        motions=null;nativeSet=null;
        constructor(){motions={};}
        function Load(path,palette) {
            if(path in nativePatterns){if(nativeSet==null)nativeSet=::NativeAnimationSetHost.AnimationSet2D();return nativeSet.Load(nativePatterns[path],palette);}
            nativeSet=null;
            if(data.absent_patterns.find(path)!=null)return false;
            local pattern=data.patterns[path];
            foreach(id,takes in pattern.motions) {
                local values=[];
                foreach(take in takes) {
                    local entry=clone take;entry.atlas <- pattern.atlas;entry.dynamic <- null;
                    values.append(entry);
                }
                motions[id] <- values;
            }
            return true;
        }
        function Create(property) {
            local texture=::manbow.Texture();texture.Load(property.texture_name);
            local frame={atlas=texture.atlas,bank=texture.index,
                x=-property.offset_x,y=-property.offset_y,width=property.width,height=property.height,
                filter=property.filter,u=property.left,v=property.top};
            // Runtime portraits create one take with one long-lived key.
            motions[property.id] <- [{atlas=frame.atlas,dynamic=frame,
                durations=[property.frame],points=[[]],loop=property.is_loop}];
            return true;
        }
    }
    class Controller extends basePart {
        set=null;takeData=null;target=null;key=0;elapsed=0;ended=false;shader=0;nativeController=null;nativeControllerId=0;nativeBoundsGeneration=-1;nativeDynamic=false;nativeActive=false;
        constructor(){base.constructor();matrix=SelectMatrix();kind=5;objects.append(this.weakref());}
        function SyncNative() {
            local s=::NativeAnimationControllerHost.Snapshot(nativeController);
            motion=s.motion;keyTake=s.take;key=s.key;nativeActive=s.active;
            if(!nativeDynamic)width=s.active?1:0;
            else if(nativeBoundsGeneration!=s.rectangle_generation){left=s.left;top=s.top;width=s.width;height=s.height;nativeBoundsGeneration=s.rectangle_generation;}
        }
        function MakeNative(){return ::NativeAnimationControllerHost.Controller();}
        function Init(value){
            if(value!=null && "nativeSet"in value && value.nativeSet!=null)value=value.nativeSet;
            if(::NativeAnimationSetHost.IsSet(value) || (nativeController!=null && value==null)) {
                if(nativeController==null)nativeController=MakeNative();
                nativeController.Init(value);set=takeData=null;SyncNative();
                nativeControllerId=::NativeAnimationControllerHost.Snapshot(nativeController).id;
            }else{nativeController=null;nativeControllerId=0;set=value;}
        }
        function SetMotion(id,take) {
            if(nativeController!=null){local result=nativeController.SetMotion(id,take);SyncNative();return result;}
            if(!(id in set.motions))return false;
            motion=id;return SetTake(take);
        }
        function SetTake(take) {
            if(nativeController!=null){local result=nativeController.SetTake(take);SyncNative();return result;}
            local values=set.motions[motion];
            if(take<0 || take>=values.len())return false;
            keyTake=take;takeData=values[take];atlas=takeData.atlas;key=elapsed=0;ended=false;
            width=1;return true;
        }
        function SetTarget(value){target=value.weakref();}
        function ConnectRenderSlot(slot,order){::NativeUI.connect(this,order,slot==::graphics.slot.background2d_0?-2:slot==::graphics.slot.status?-1.5:-1,slot);}
        function Update() {
            if(nativeController!=null){nativeController.Update();SyncNative();return;}
            if(takeData==null || ended)return;
            ++elapsed;
            if(elapsed<takeData.durations[key])return;
            if(key+1<takeData.durations.len()){++key;elapsed=0;}
            else if(takeData.loop){key=elapsed=0;}
            else ended=true;
        }
        function SetKeyFrame(index){
            if(nativeController!=null){local result=nativeController.SetKeyFrame(index);SyncNative();return result;}
            throw "predecoded controller SetKeyFrame is not implemented";
        }
        function GetFramePointX(index){if(nativeController!=null)return nativeController.GetFramePointX(index);return base.GetFramePointX(index);}
        function GetFramePointY(index){if(nativeController!=null)return nativeController.GetFramePointY(index);return base.GetFramePointY(index);}
        function _get(name){if(nativeController!=null && (name=="speed" || name=="frame"))return nativeController[name];throw null;}
        function _set(name,value){
            if(nativeController!=null && (name=="speed" || name=="frame")){nativeController[name]=value;SyncNative();return;}
            throw null;
        }
        function SyncTarget() {
            if(target==null)return;
            foreach(name in ["x","y","sx","sy","ox","oy","red","green","blue","alpha","visible"])
                if(name in target)this[name]=target[name];
            if("matrix"in target)matrix.Set(target.matrix);
        }
    }
    ::manbow.Animation2DProperty <- AnimationProperty;
    ::manbow.AnimationSet2D = AnimationSet;
    ::manbow.AnimationController2D = Controller;
    class DynamicController extends Controller {
        nativeDynamic=true;left=0.0;top=0.0;center_x=0.0;center_y=0.0;radius0=0.0;radius1=0.0;
        function MakeNative(){return ::NativeAnimationControllerHost.DynamicController();}
        function SetTake(take){
            local result=base.SetTake(take);
            if(result && nativeController==null && takeData.dynamic!=null){
                local d=takeData.dynamic;left=d.u;top=d.v;width=d.width;height=d.height;
            }
            return result;
        }
        function Init(value){
            if(nativeController!=null){nativeController.left=left;nativeController.top=top;nativeController.width=width;nativeController.height=height;}
            base.Init(value);
        }
    }
    ::manbow.AnimationControllerDynamic = DynamicController;
    ::manbow.AnimationControllerTrim <- DynamicController;
    class StencilController extends Controller {is_write=false;is_equal=false;stencil=null;}
    ::manbow.AnimationControllerStencil <- StencilController;
    local baseSprite=::manbow.Sprite;
    class SelectSprite extends baseSprite {
        shader=0;
        constructor(){base.constructor();matrix=SelectMatrix();}
        function ConnectRenderSlot(slot,order) {
            if(slot==::graphics.slot.ui)::NativeUI.connect(this,order,-1,slot);
            else if(slot==::graphics.slot.status)::NativeUI.connect(this,order,-1.5,slot);
            else base.ConnectRenderSlot(slot,order);
        }
    }
    ::manbow.Sprite=SelectSprite;
    class SelectNumber extends SelectSprite {
        constructor(){base.constructor();kind=1;filter=0;}
    }
    ::manbow.Number=SelectNumber;
    class ObjectRenderer extends SelectSprite {
        function Set(source) {
            foreach(name in ["kind","atlas","bank","u","v","width","height","filter"])
                this[name]=source[name];
            // A copied static animation keeps ObjectRenderer's filter path.
            if(kind==0 || kind==2)kind=9;
        }
        function ConnectRenderSlot(slot,order) {
            if(slot==::graphics.slot.info || slot==::graphics.slot.info_back || slot==::graphics.slot.actor)::NativeUI.connect(this,order,0,slot);
            else base.ConnectRenderSlot(slot,order);
        }
    }
    ::manbow.ObjectRenderer <- ObjectRenderer;
    class Rectangle extends basePart {
        right=0.0;bottom=0.0;
        constructor(){base.constructor();kind=6;}
        function SetPosition(left,top,r,b){u=left.tofloat();v=top.tofloat();right=r.tofloat();bottom=b.tofloat();width=right-u;height=bottom-v;}
        function _get(name){
            if(name=="x0")return u;if(name=="y0")return v;
            if(name=="x1")return right;if(name=="y1")return bottom;
            throw null;
        }
        function _set(name,value){
            if(name=="x0")u=value.tofloat();else if(name=="y0")v=value.tofloat();
            else if(name=="x1")right=value.tofloat();else if(name=="y1")bottom=value.tofloat();else throw null;
            width=right-u;height=bottom-v;
        }
        function SetColor(a,r,g,b){alpha=a;red=r;green=g;blue=b;}
        function ConnectRenderSlot(slot,order){::NativeUI.connect(this,order,-1,slot);}
    }
    ::manbow.Rectangle <- Rectangle;

    // Raw masks are supplied by the native session. Keyboard identity is -1,
    // which the original action script transfers between its two team slots.
    local masks=[0,0],frame=0,lockMasks=[0,0,0],systemMasks=[];
    local buttonMasks=[16,32,64,128,256,512,0,0,0,0,1024,0];
    // InputSingle568960 sets two axis bits and twelve independent button
    // bits. Its5685a0 update releases each lock when that input is neutral.
    // Menu and combat mappings share these keyboard leaves.
    ::NativeLockInput <- function(){foreach(i,value in lockMasks)lockMasks[i]=0x3fff;};
    local filterInput=function(bits,side) {
        local locked=lockMasks[side];
        if(!locked)return bits;
        foreach(i,axis in [3,12])if(locked&(1<<i)) {
            if(!(bits&axis))locked=locked&~(1<<i);
            bits=bits&~axis;
        }
        foreach(i,button in buttonMasks)if(locked&(4<<i)) {
            if(!(bits&button))locked=locked&~(4<<i);
            bits=bits&~button;
        }
        lockMasks[side]=locked;return bits;
    };
    class InputDevice {
        id=-1;seen=-1;x=0;y=0;b0=0;b1=0;b2=0;b3=0;b4=0;b5=0;b10=0;
        function Bits(){return ::NativeInputHost.Active()?(id+1<systemMasks.len()?systemMasks[id+1]:0):masks[0]|masks[1];}
        function Lock(){::NativeLockInput();}
        function GetLastDevice(){return id;}
        function Update() {
            if(seen==frame)return;seen=frame;
            local bits=Bits();
            local dx=((bits&2)?1:0)-((bits&1)?1:0);
            local dy=((bits&8)?1:0)-((bits&4)?1:0);
            x=dx==0?0:x*dx>0?x+dx:dx;y=dy==0?0:y*dy>0?y+dy:dy;
            foreach(i,name in ["b0","b1","b2","b3","b4","b5"])
                this[name]=(bits&(16<<i))?this[name]+1:0;
            b10=(bits&1024)?b10+1:0;
        }
    }
    class InputMulti extends InputDevice {
        devices=null;
        constructor(){devices=[];}
        function Append(device){devices.append(device);}
        function Release(){devices.clear();}
        function Bits(){local bits=0;foreach(device in devices)bits=bits|device.Bits();return bits;}
    }
    ::manbow.InputMulti <- InputMulti;
    ::input <- {CreateSystemInputDevice=function(id){
        if(id< -1)return null;
        local device=InputDevice();device.id=id;return device;
    }};
    class InputAll extends InputDevice {
        function Bits(){if(!::NativeInputHost.Active())return base.Bits();local bits=0;foreach(value in systemMasks)bits=bits|value;return bits;}
        function GetLastDevice(){for(local i=systemMasks.len()-1;i>=0;--i)if(systemMasks[i])return i-1;return -1;}
    }
    ::input_all=InputAll();
    ::GetVersion <- loadfile("/select-version.bin");
    ::manbow.LoadTableEx <- NativeTableHost.Load;
    ::manbow.SaveTable <- NativeTableHost.Save;
    ::savedata <- {};loadfile(data.scripts["data/script/savedata.nut"]).call(::savedata);
    loadfile(data.scripts["data/script/name.nut"]).call(getroottable());
    local csvEntry=function(rows,i) {
        local entry={};
        for(local column=1;column<rows[0].len();++column) {
            local type=rows[1][column],cell=rows[i][column];
            local value=cell;
            // Retail54a9b0 dispatches on the first type byte. Boolean cells
            // are true only when their first byte is lowercase 't';even the
            // stock STORY value "TRUE" is therefore false.
            if(type.len())switch(type[0]) {
                case 105:value=cell.len()?cell.tointeger():0;break;
                case 102:value=cell.len()?cell.tofloat():0.0;break;
                case 98:value=cell.len()>0 && cell[0]==116;break;
            }
            entry[rows[0][column]] <- value;
        }
        return entry;
    };
    local loadCSV=::manbow.LoadCSVtoArray,loadCSVTable=::manbow.LoadCSVtoTable;
    ::manbow.LoadCSVtoArray=function(path,destination) {
        if(!(path in data.csv))return loadCSV(path,destination);
        local rows=NativeCSV.Load(data.csv[path]);
        for(local i=2;i<rows.len();++i) {
            if(rows[i][0].len())destination.append(csvEntry(rows,i));
        }
        return true;
    };
    ::manbow.LoadCSVtoTable=function(path,destination) {
        if(!(path in data.csv))return loadCSVTable(path,destination);
        local rows=NativeCSV.Load(data.csv[path]);
        for(local i=2;i<rows.len();++i)if(rows[i][0].len())destination[rows[i][0]] <- csvEntry(rows,i);
        return true;
    };
    ::spell={};loadfile("/4d7c7fa9.bin").call(::spell);
    local music=NativeCSV.Load(data.csv["data/bgm/bgm.csv"]),musicData={};
    for(local i=2;i<music.len();++i) {
        if(music[i][0].len()==0)continue;
        musicData[music[i][0].tointeger()] <- csvEntry(music,i);
    }
    if(!("NativeMusicInitialized"in getroottable())) {
    ::sound.bgm <- {data=musicData};
    ::NativeAudioStartRequest <- null;
    ::sound.current_bgm_index <- 0;
    ::sound.PreLoadBGM <- function(id){::NativeAudioPreloadRequest <- id;current_bgm_index=id;};
    ::sound.PlayBGM <- function(id,preview=false){
        if(id!=null)current_bgm_index=id;
        ::NativeAudioStartRequest={id=current_bgm_index,preview=preview};
    };
    ::sound.GetCurrentBGMData <- function(){return current_bgm_index in bgm.data?bgm.data[current_bgm_index]:null;};
    }
    // Only the menu-global effect collection is owned by this installer.
    // Active battle-world effects need the separate session teardown.
    ::effect.Clear <- ::NativeMenuEffects.clear;
    ::menu.character_select <- {};
    loadfile(data.scripts["data/system/select/script/character_select_action.nut"]).call(::menu.character_select);
    ::menu.story_select <- {};
    ::stage <- {};loadfile("/story-stage-api.bin").call(::stage);
    loadfile(data.scripts["data/system/select/script/story_select_action.nut"]).call(::menu.story_select);
    if(NativeReplayHost.Readable("story_scene_host.nut"))dofile("/story_scene_host.nut");
    local selection=::menu.character_select;
    local methodName=function(value) {
        foreach(name in ["SelectMaster","SelectColorMaster","SelectSpell","SelectSlave","SelectColorSlave","SelectEnd",
                         "UpdateCharacterSelect","UpdateStageSelect","UpdateBgmSelect"])
            if(selection[name]==value)return name;
        return "unknown";
    };
    // Cold title setup precedes actor initialization; install the original
    // input module now so menu input does not depend on having fought once.
    if(!("NativeInstallSystemInput"in getroottable()))dofile("/player_input_host.nut")({},true);
    ::NativeInstallSystemInput();
    return {
        registerPatterns=function(patterns){foreach(path,pattern in patterns)data.patterns[path] <- pattern;},
        registerCSV=function(tables){foreach(path,file in tables)data.csv[path] <- file;},
        packet=function(){return "MENU|"+::FontRenderPacket();},
        advanceInputs=function(left,right){
            masks[0]=filterInput(left,0);masks[1]=filterInput(right,1);
            systemMasks.clear();
            if(::NativeInputHost.Active())for(local id=-1;id<::NativeInputHost.PadCount();++id) {
                while(lockMasks.len()<=id+3)lockMasks.append(0);
                systemMasks.append(filterInput(::NativeInputHost.SystemMask(id),id+3));
            }
            ++frame;
        },
        inputs=function(){return masks;},
        // Retail script tasks own controller Update calls. Render connection
        // only follows targets; it must not advance every registered PAT again.
        advanceObjects=function(){for(local i=objects.len()-1;i>=0;--i){local object=objects[i];if(object==null)objects.remove(i);else object.SyncTarget();}},
        snapshot=function() {
            local result={teams=[]};
            foreach(name in ["game_mode","count","end_wait","device_id","prev_stage","bgm_page","bgm_wait","bgm_prev","stage","stage_index","hide_character"])
                result[name] <- selection[name];
            result.Update <- methodName(selection.Update);result.anime_alive <- selection.anime!=null;
            foreach(team in selection.t) {
                local state={device_id=team.device_id,state=methodName(team.state)};
                foreach(name in ["cursor_master","cursor_slave","cursor_spell","cursor_color_master","cursor_color_slave","cursor_center","cursor_center_slave"]) {
                    local cursor={};
                    foreach(field in ["val","item_num","x","y","active","ok","cancel","diff","diff_x","diff_y"])
                        if(field in team[name])cursor[field] <- team[name][field];
                    state[name] <- cursor;
                }
                result.teams.append(state);
            }
            foreach(name in ["cursor_stage","cursor_bgm"]) {
                local cursor={};foreach(field in ["val","item_num","active","ok","cancel"])cursor[field] <- selection[name][field];
                result[name] <- cursor;
            }
            return result;
        },
        objects=objects,
        scope="Original character-select script adapters;render/menu background,device timing,audio and restart remain unaccepted."
    };
};
