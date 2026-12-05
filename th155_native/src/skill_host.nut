// Player-owned skill shots execute the original init/update/impact closures.
function SpawnSkill(request,player,shotSpeed,trailHost,onCreate) {
    local s={x=request[0],y=request[1],direction=request[2],owner=player,team=player.team,
        who=player.who,motion=-1,keyTake=0,take=0,key=0,raw=0,callbackFrame=null,callbackPoints=null,
        initTable=request[4],va=player.Vector3(),vx=0.0,vy=0.0,Vector3=player.Vector3,
        sx=1.0,sy=1.0,red=1.0,green=1.0,blue=1.0,alpha=1.0,rz=0.0,
        count=0,flag1=null,flag2=null,flag3=null,flag4=null,flag5=null,hitOwner=null,
        parent=null,parentX=0.0,parentY=0.0,master=player.master,
        stateLabel=null,keyAction=null,endMotionCallback=null,func=null,subState=null,released=false,grazeCount=0,
        atk_id=0,cancelCount=0,hitCount=0,hitResult=0,hitTarget={},hitInterval=0,
        hitStopTime=0,stop=0,collisionX=1.0,collisionY=1.0,collisionRz=0.0,callbackGroup=2,
        priority=200,DrawActorPriority=function(p){priority=p;},
        SetMotion=function(m,t){motion=m;take=keyTake=t;key=raw=0;},
        SetSpeed_XY=::SetSpeed_XY,SetSpeed_Vec=::SetSpeed_Vec,AddSpeed_XY=::AddSpeed_XY,ConvertTotalSpeed=shotSpeed,
        HitCycleUpdate=::HitCycleUpdate,IsScreen=::IsScreen,Vec_Brake=::Vec_Brake,
        PlaySE=player.PlaySE,SetShot=player.SetShot.bindenv(player),SetFreeObject=player.SetFreeObject.bindenv(player),
        SPShot_D_Trail=player.SPShot_D_Trail,SPShot_D_Fall=player.SPShot_D_Fall,
        Shot_LaserRoot=player.Shot_LaserRoot,Shot_LaserHead=player.Shot_LaserHead,
        Shot_ChargeFire=player.Shot_ChargeFire,Shot_BarrageFire=player.Shot_BarrageFire,
        Shot_ChargeExp=player.who==0?player.Shot_ChargeExp:null,
        Shot_ChargeFullExp=player.who==0?player.Shot_ChargeFullExp:null,
        SetParent=function(p,px,py){parent=p;parentX=px;parentY=py;},
        SetCollisionScaling=function(x,y,z){collisionX=x;collisionY=y;},
        SetCollisionRotation=function(x,y,z){collisionRz=z;},
        HitReset=function(){hitResult=hitInterval=0;hitTarget={};},
        FitBoxfromSprite=function(){collisionRz=rz;UpdateBodyBounds(this);},
        Damage_ConvertOP=function(px,py,radius,mode=0){return false;},
        ReleaseActor=function(){released=true;},EndtoFreeMove=function(){ReleaseActor();}};
    if(request[3]==player.Shot_Front) {
        trailHost.attach(s,player.who);
    }
    s.setdelegate({_get=::PatternActorField});
    onCreate(s);request[3].call(s,request[4]);return s;
}
