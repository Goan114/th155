// Host objects for the original launch callback and normal projectile closures.
class BattleVector3 {
    x=0.0;y=0.0;z=0.0;
    function _typeof(){return ".?AV?$Class@VSqVector3@Manbow@@V?$PoolAllocator@VSqVector3@Manbow@@@Sqrat@@@Sqrat@@";}
    function _add(v){
        if(!(v instanceof ::BattleVector3))throw "expected Vector3";
        local values=::NativeVectorHost.Add(x,y,z,v.x,v.y,v.z),result=::manbow.Vector3();
        result.x=values[0];result.y=values[1];result.z=values[2];return result;
    }
    function _sub(v){
        if(!(v instanceof ::BattleVector3))throw "expected Vector3";
        local values=::NativeVectorHost.Subtract(x,y,z,v.x,v.y,v.z),result=::manbow.Vector3();
        result.x=values[0];result.y=values[1];result.z=values[2];return result;
    }
        function Set(v){x=v.x.tofloat();y=v.y.tofloat();z=v.z.tofloat();}
        function Mul(scale){local v=::NativeVectorHost.Multiply(x,y,z,scale);x=v[0];y=v[1];z=v[2];}
        function GetRadian(){return ::NativeVectorHost.Radian(x,y);}
        function GetDegree(){return ::NativeVectorHost.Degree(x,y);}
        function LengthXY(){return sqrt(x*x+y*y);}
        function Length(){return sqrt(x*x+y*y+z*z);}
        // Registered441e20 rounds the normalization before multiplying length.
        function SetLength(length){Normalize();Mul(length);}
        function RotateByRadian(a){local v=::NativeVectorHost.RotateRadian(x,y,a);x=v[0];y=v[1];}
        function RotateByDegree(a){local v=::NativeVectorHost.RotateDegree(x,y,a);x=v[0];y=v[1];}
        function Normalize(){
            local v=::NativeVectorHost.Normalize(x,y,z);x=v[0];y=v[1];z=v[2];
        }
}
function LaunchNormal(x0,y0,dir,vx0,vy0,initialMP,px,py) {
    local fighter = {
        x=x0, y=y0, direction=dir,
        va={x=vx0, y=vy0}, vf={x=0.0,y=0.0},
        vfBaria={x=0.0,y=0.0}, vx_slow=false, vx=null, vy=null,
        point0_x=null, point0_y=null, shots=[], motion=null, take=null,
        count=null, flag1=null, hitResult=null, keyAction=null, stateLabel=null,
        team={ mp=initialMP, AddMP=function(delta, delay) {mp+=delta;} },
        SetShot=function(x,y,d,action,params) {shots.append([x,y,d,action,params]);},
        PlaySE=function(id){::NativeAudioPlay(id);}, LabelClear=function() {}, HitReset=function() {},
        GetFront=function() {}, SetMotion=function(m,t) {motion=m; take=t;},
        Shot_Normal=::Shot_Normal, Shot_NormalMini=::Shot_NormalMini,
        SetSpeed_XY=::SetSpeed_XY, ConvertTotalSpeed=::ConvertTotalSpeed
    };
    ::Shot_Normal_Init.call(fighter, null);
    if (fighter.motion != 2000 || fighter.take != 0 || fighter.vx != 0 || fighter.vy != 0)
        throw "unexpected stationary launch action";
    fighter.point0_x = fighter.x + fighter.direction * px;
    fighter.point0_y = fighter.y + py;
    fighter.keyAction[0].call(fighter);
    if (fighter.shots.len()!=5 || fighter.shots[2][3]!=::Shot_Normal)
        throw "unexpected projectile spawn sequence";
    foreach (i, item in fighter.shots)
        if (i!=2 && item[3]!=::Shot_NormalMini) throw "unexpected flanking shot";
    return fighter;
}

function SpawnNormal(request,shotSpeed,defender,player=null,trailHost=null,onCreate=null) {
    local shot = {
        x = request[0], y = request[1], direction = request[2], count = 0,who=player?player.who:1,
        motion = null, take = null, keyTake = null, key = 0, raw = 0, released = false,
        rotationStep=0.0,
        flag1 = null, flag2 = false, flag3 = null, flag5 = null, func = null,
        subState = null, stateLabel = null, sx = 1.0, sy = 1.0, rz = 0.0,
        red = 1.0, blue = 1.0, green = 1.0, alpha = 1.0, callbackGroup = null,
        atk_id = null, cancelCount = null, grazeCount = 0, hitCount = 0,
        hitResult = 0, hitInterval = 0, hitTarget = {},hitStopTime=0, va = {x=0.0, y=0.0},
        vx = null, vy = null, owner = player?player:{ target=defender, shot_normal = ::shot_normal, shot_normal_v=::shot_normal_v, Shot_NormalMini_Trail=::Shot_NormalMini_Trail, Shot_Normal_Trail=::Shot_Normal_Trail },
        stop=0, target=defender, TargetHoming_Vec=::TargetHoming_Vec,
        SetFreeObject=function(x,y,d,func,args){}, PlaySE=function(id){::NativeAudioPlay(id);},
        Vector3 = ::BattleVector3,
        IsScreen = function(margin) {
            return x < -margin || x > 1280+margin || y < -margin || y > 720+margin;
        },
        Damage_ConvertOP = function(x, y, radius) { return false; },
        SetMotion = function(m, t) { motion = m; take = keyTake = t; raw = key = 0; },
        collisionX=1.0, collisionY=1.0,
        SetCollisionScaling = function(x, y, z) {collisionX=x; collisionY=y;},
        ReleaseActor = function() { released = true; },
        SetSpeed_XY = ::SetSpeed_XY, SetSpeed_Vec = ::SetSpeed_Vec,
        ConvertTotalSpeed = shotSpeed, HitCycleUpdate = ::HitCycleUpdate
    };
    if(player) {
        shot.initTable <- request[4];
        shot.va=shot.Vector3();
        shot.SetShot <- player.SetShot.bindenv(player);
        shot.SetFreeObject=player.SetFreeObject.bindenv(player);
        shot.AddSpeed_XY <- ::AddSpeed_XY;
        shot.SetTaskAddRotation <- function(x,y,z){rotationStep=z;};
        if(player.who==0)trailHost.attach(shot);
    }
    // Native creation registers the actor before its init closure spawns children.
    if(onCreate) onCreate(shot);
    request[3].call(shot, request[4]);
    return shot;
}
