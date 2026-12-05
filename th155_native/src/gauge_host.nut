// Render-slot adapters for gauge_common, gauge_vs and data/script/spell.nut.
local data=dofile("/hud-data.nut"), geometry={}, slots=[];
foreach (i,list in data[0]) {
    local atlas=[2,3,6][i]; geometry[atlas] <- {};
    foreach (row in list) geometry[atlas][row[0]] <- row[1];
}
local names=["marisa","reimu"], cards={};
local textures={};
foreach (row in data[2]) textures[row[0]] <- row.slice(1);
foreach (i,costs in data[1]) {
    cards["data/spell/"+names[i]+".csv"] <- costs;
}
class Matrix {
    sx=1; sy=1; x=0; y=0; xy=0; yx=0;
    function SetIdentity() {sx=sy=1; x=y=xy=yx=0;}
    function Set(m) {sx=m.sx; sy=m.sy; x=m.x; y=m.y;xy=m.xy;yx=m.yx;}
    function Multiply(m) {sx*=m.sx; sy*=m.sy; x=x*m.sx+m.x; y=y*m.sy+m.y;}
    function SetTranslation(dx,dy,z) {SetIdentity(); x=dx; y=dy;}
    function SetScaling(dx,dy,z) {SetIdentity(); sx=dx; sy=dy;}
    function Translate(dx,dy,z) {x+=dx; y+=dy;}
    function Scale(dx,dy,z) {sx*=dx;xy*=dy;yx*=dx;sy*=dy;x*=dx;y*=dy;}
    function Rotate(rx,ry,rz) {
        if(rx!=0 || ry!=0)throw "UI matrix requires a Z rotation";
        local m=NativeFontHost.Rotate2D(sx,xy,yx,sy,x,y,rz);
        sx=m[0];xy=m[1];yx=m[2];sy=m[3];x=m[4];y=m[5];
    }
}
class Texture {
    atlas=0; index=0; width=0; height=0;
    function Load(path) {
        local entry=textures[path];
        atlas=entry[0]; index=entry[1]; width=entry[2]; height=entry[3]; return true;
    }
    function LoadBackground(path,context,callback) {
        Load(path);::NativeUI.load(context,callback);return true;
    }
}
class AnimationSet {
    atlas=0; bank=0;
    function Load(path,palette) {
        local ids={["data/actor/status/gauge.pat"]=2,["data/actor/status/gauge_sp.pat"]=3,
                   ["data/actor/status/combo.pat"]=6};
        atlas=ids[path]; return true;
    }
}
class Part {
    kind=0; atlas=0; bank=0; motion=0; keyTake=0; width=0; length=0; height=0;
    x=0; y=0; red=1.0; green=1.0; blue=1.0; alpha=1.0; visible=true; filter=0; address=0; blend=1; matrix=null; priority=null;
    value=0; digits=0; interval=0; sx=1.0; sy=1.0; ox=0; oy=0; u=0; v=0; pad=false; cached=null;
    lastSX=null; lastSY=null;
    lastX=null; lastY=null; lastOX=null; lastOY=null;
    lastTake=null; lastWidth=null; lastAlpha=null; lastValue=null; lastVisible=null;
    lastRed=null; lastGreen=null; lastBlue=null; lastFilter=null;
    renderSequence=0;renderSlot=0;renderSlotObject=null;
    renderSlotOrder=-1;
    constructor() {matrix=Matrix();}
    function Init(set) {atlas=set.atlas; bank=set.bank;}
    function SetMotion(id,take) {motion=id; SetTake(take); cached=null;}
    function SetTake(take) {
        keyTake=take;
        if(atlas in geometry) width=length=geometry[atlas][motion][take][0];
    }
    function GetFramePointX(i) {return geometry[atlas][motion][keyTake][1][i][0];}
    function GetFramePointY(i) {return geometry[atlas][motion][keyTake][1][i][1];}
    function ConnectRenderSlot(slot,order) {
        if("overlay"in ::graphics.slot && slot==::graphics.slot.overlay)::NativeUI.connect(this,order,0.5,slot);
        else if(slot==::graphics.slot.talk || ("front"in ::graphics.slot && slot==::graphics.slot.front))::NativeUI.connect(this,order,slot==::graphics.slot.talk?0:1,slot);
        else {if(priority==null)slots.append(this);priority=order;}
    }
    function DisconnectRenderSlot() {::NativeUI.disconnect(this);}
    function SetWorldTransform(m) {matrix.Set(m); cached=null;}
    function Update() {}
    function SetValue(n) {value=n;}
    function Initialize(texture,px,py,w,h,count=0,gap=0,zeroPad=false) {
        kind=count ? 1 : 2;
        atlas=texture.atlas; bank=texture.index; u=px; v=py; width=length=w; height=h;
        digits=count; interval=gap; pad=zeroPad;
    }
    function SetUV(px,py,w,h){u=px;v=py;width=length=w;height=h;cached=null;}
    function Change(id) {
        if(cached && lastTake==keyTake && lastWidth==width && lastAlpha==alpha &&
           lastRed==red && lastGreen==green && lastBlue==blue && lastFilter==filter &&
           lastValue==value && lastVisible==visible && lastSX==sx && lastSY==sy &&
           lastX==x && lastY==y && lastOX==ox && lastOY==oy) return "";
        lastX=x; lastY=y; lastOX=ox; lastOY=oy;
        lastSX=sx; lastSY=sy;
        lastRed=red; lastGreen=green; lastBlue=blue; lastFilter=filter;
        lastTake=keyTake; lastWidth=width; lastAlpha=alpha; lastValue=value; lastVisible=visible; cached=true;
        local row=format(";%d,%d,%d,%d,%d,%d,%d,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%d,%d,%d,%d,%d,%d,%d,%d",
            id,priority,kind,atlas,bank,motion,keyTake,length ? width : -1,
            visible ? alpha : 0.0,matrix.x+(x+ox*(1-sx))*matrix.sx,matrix.y+(y+oy*(1-sy))*matrix.sy,matrix.sx*sx,matrix.sy*sy,
            u,v,length,height,value,pad ? digits : -digits,interval,filter);
        if(red!=1.0 || green!=1.0 || blue!=1.0)row+=format(",%.9g,%.9g,%.9g",red,green,blue);
        return row;
    }
}
local shared="NativeUI"in getroottable(),savedTypes={};
if(shared)foreach(name in ["Matrix","Texture","AnimationSet2D","AnimationController2D",
    "AnimationControllerDynamic","Sprite","Number"])savedTypes[name] <- ::manbow[name];
::manbow.Matrix <- Matrix;
::manbow.Texture <- Texture;
::manbow.AnimationSet2D <- AnimationSet;
::manbow.AnimationController2D <- Part;
::manbow.AnimationControllerDynamic <- Part;
// Retail Sprite constructor461f9b sets filter1 (unlike the animation adapter).
class Sprite extends Part {filter=1;}
::manbow.Sprite <- Sprite;
// Retail4a5c30/4a5da0:weak current-actor source andperiodic scale phase.
// Native renderer submits concentric PAT copies with independent tint.
class Aura extends Sprite {
    kind=8;width=1;height=1;source=null;extent=0;spacing=1;speed=0;phase=0;scale=1.0;
    function Init(actor,count,interval,velocity){source=actor.weakref();extent=count;spacing=interval<1?1:interval;speed=velocity;}
    function Update(){phase-=speed;if(phase<0)phase=spacing+phase;else if(phase>=spacing)phase-=spacing;}
    function ConnectRenderSlot(slot,order){::NativeUI.connect(this,order,1,slot);}
    function Packet(){return source==null?"[]":format("[%d,%d,%d,%d,%.9g]",source.id,extent,spacing,phase,scale);}
}
::manbow.Aura <- Aura;
::manbow.Number <- Part;
if(!shared && "NativeFontHost" in getroottable()) {
    ::NativeUI <- dofile("/ui_render.nut")();
    ::NativeUITexture <- function(path,entry){textures[path] <- entry;};
    foreach(path,entry in dofile("/talk-textures.nut"))textures[path] <- entry;
    dofile("/font_host.nut")(Part);
}
local measuredFPS=60;
::GetFPS <- function() {return measuredFPS;};
if(!shared) {
    ::manbow.LoadCSVtoArray <- function(path,rows) {
        if(!(path in cards))return false;
        foreach (cost in cards[path])rows.append({sp=cost});
        return true;
    };
    ::config <- {lang=1,graphics={fps=true}};
    ::graphics <- {width=1280,height=720,slot={status={Show=function(visible){}},talk={},front={}}};
    ::network <- {inst=null};
    ::character_name <- names;
    ::spell <- {};
    loadfile("/4d7c7fa9.bin").call(::spell);
}
local env={};
loadfile("/31896cb2.bin").call(env);
loadfile("/7f3791a8.bin").call(env);
::battle.gauge <- env;
::battle.time_unit <- 90;
::battle.match_num <- 2;
::battle.time <- 8500;
::battle.team <- [];
if(shared){::actor.actor_list={};::actor.effect_class={EF_SpellCharge=null};}
else ::actor <- {actor_list={},effect_class={EF_SpellCharge=null}};
local comboEnv={};
loadfile("/4398f3a3.bin").call(comboEnv);
return function(actors,initialCount) {
    foreach (side,p in actors) {
        local master=1-side, slave=side, team=p.team;
        foreach (role,who in {master=master,slave=slave}) {
            local set={atlas=who,bank=side};
            ::actor.actor_list[role+side] <- {mgr={GetAnimationSet2D=function(){return set;}}};
        }
        local max=data[1][master][0];
        team.sp <- 0; team.sp_max <- max; team.sp_max2 <- max+data[1][slave][0];
        team.sp_rate <- 1.0; team.sp2_enable <- true; team.spell_active <- false;
        team.index <- side; team.PlaySE <- p.PlaySE; team.AddSP=::PlayerTeamData.AddSP_Base;
        team.damage_life=team.life; p.SetEffect <- function(x,y,d,kind,params){return {Release=function(){}};};
        // Retail gauge closures read the same team objects as battle logic.
        // A copied HUD table delays resource changes by an extra frame.
        ::battle.team.append(team);
    }
    env.Initialize();
    // The offline match enters at an existing battle count. The retail HUD
    // has already advanced its pulse and animated gauges once per count.
    for(local i=0; i<initialCount; ++i) env.Update();
    foreach(side,p in actors) {
        p.team.combo=comboEnv.Combo();
        p.team.combo.Initialize(side);
        p.team.combo.team=p.team;
    }
    // Include Combo.Initialize in the HUD construction before restoring the
    // retained selection menu's controller/texture classes.
    foreach(name,value in savedTypes)::manbow[name]=value;
    return {updateTeams=function(){foreach(p in actors)p.team.combo.Update();},update=function(tick,fps) {
        measuredFPS=fps;
        env.Update();
    },packet=function() {
        // UpdateMain runs HUD animation tasks after gauge.Update, before draw.
        local changes="";
        foreach (id,part in slots) changes+=part.Change(id);
        return changes;
    }};
};
