// Host free objects for the stock creation, scatter, homing and pickup closures.
return function(objects, shotSpeed) {
    local bank=("actor" in getroottable() && "common_mgr" in ::actor)?::actor.common_mgr:null;
    local timing=bank?bank.timing:dofile("/power-timing.nut");
    local chargeTiming=bank?bank.charge:dofile("/charge-timing.nut"),live=[],frameCount=0,cursor=0;
    function vector() {
        return {x=0.0,y=0.0,Length=function(){return sqrt(x*x+y*y);},
                LengthXY=function(){return Length();},Normalize=function(){
                    local n=Length();
                    if(n>0.0){local reciprocal=1.0/n; x*=reciprocal; y*=reciprocal;}
                    return n;
                }};
    }
    local host={};
    function spawnActor(owner,px,py,dir,action,params,pare,dynamic) {
        params.pare <- pare;
        local o={x=px,y=py,direction=dir,owner=owner,team=owner.team,initTable=params,order=::NewBattleObjectOrder(),
            va=vector(),vx=0.0,vy=0.0,sx=1.0,sy=1.0,rz=0.0,red=1.0,green=1.0,blue=1.0,alpha=1.0,
            flag1=null,flag2=null,flag3=null,flag4=null,count=0,
            motion=-1,take=0,keyTake=0,key=0,elapsed=0,raw=0,released=false,func=null,keyAction=null,stateLabel=null,subState=null,
            parent=null,parentX=0.0,parentY=0.0,priority=200,renderOrder=::NewBattleRenderOrder(),dynamic=dynamic,
            anime=dynamic?{left=0.0,top=0.0,width=0.0,height=0.0,radius0=0.0,radius1=0.0,
                vertex_red0=1.0,vertex_green0=1.0,vertex_blue0=1.0,vertex_alpha0=1.0,
                vertex_red1=1.0,vertex_green1=1.0,vertex_blue1=1.0,vertex_alpha1=1.0}:null,
            Vector3=vector,SetMotion=function(m,t){motion=m;take=keyTake=t;key=elapsed=raw=0;},
            SetParent=function(p,dx,dy){parent=p;parentX=dx;parentY=dy;},
            DrawActorPriority=function(p){priority=p;renderOrder=::NewBattleRenderOrder();},rand=::rand,
            SetSpeed_XY=::SetSpeed_XY,AddSpeed_XY=::AddSpeed_XY,SetSpeed_Vec=::SetSpeed_Vec,ConvertTotalSpeed=shotSpeed,
            C_SetSpeed_XY=::C_SetSpeed_XY,C_Vec_BrakeLimited=::C_Vec_BrakeLimited,
            SetCommonFreeObject=host.spawn,SetCommonFreeObjectDynamic=host.spawnDynamic,
            ChargeShot_ChargeStart=objects.ChargeShot_ChargeStart,ChargeShot_FullSpark=objects.ChargeShot_FullSpark,
            ChargeShot_Spark=objects.ChargeShot_Spark,ChargeShot_Particle=objects.ChargeShot_Particle,
            ReleaseActor=function(){released=true;},PlaySE=owner.PlaySE,SetEffect=owner.SetEffect,effect_class=owner.effect_class,
            EF_Blossum=owner.effect_class.EF_Blossum,Occult_Power=objects.Occult_Power};
        live.append(o);action.call(o,params);return o;
    }
    host={
        clear=function(){foreach(o in live)o.released=true;live.clear();frameCount=cursor=0;},
        actors=function(){return live;},
        beginFrame=function(){frameCount=live.len();cursor=0;},
        spawn=function(px,py,dir,action,params,pare=null){return spawnActor(this,px,py,dir,action,params,pare,false);},
        spawnDynamic=function(px,py,dir,action,params,pare=null){return spawnActor(this,px,py,dir,action,params,pare,true);},
        advanceBefore=function(order){
            while(cursor<frameCount && live[cursor].order<order){
                local o=live[cursor++];
                if(o.released)continue;
                if(o.parent){o.x=o.parent.x+o.parentX;o.y=o.parent.y+o.parentY;}
                if(o.stateLabel) o.stateLabel();
                if(o.released) continue;
                if(o.motion<0) continue;
                o.raw+=100;
                local takes=o.motion==1010?chargeTiming:timing;
                local take=takes[o.take];
                if(++o.elapsed>=take[1][o.key]){
                    o.elapsed=0;
                    if(++o.key>=take[1].len()){
                        o.key=0;
                        if(!take[0]){
                            local next=o.take+1, cb=o.keyAction;
                            if(next<takes.len()) o.SetMotion(o.motion,next);
                            if(cb) cb.call(o);
                        }
                    }
                }
            }
        },
        move=function(){
            foreach(o in live)if(!o.released && o.parent){o.parentX+=o.vx;o.parentY+=o.vy;o.x=o.parent.x+o.parentX;o.y=o.parent.y+o.parentY;}
            for(local i=0;i<frameCount;++i)if(!live[i].released && !live[i].parent){live[i].x+=live[i].vx;live[i].y+=live[i].vy;}
            for(local j=live.len()-1;j>=0;--j)if(live[j].released)live.remove(j);
        },
        sprites=function(){
            local sprites="";
            foreach(o in live) if(!o.released && o.motion>=0) {
                sprites+=format(";%.9g,%.9g,%.9g,%d,%d,%.9g",o.x,o.y,o.direction,o.take,o.key,o.sx)+format(",%d,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g",o.motion,o.sy,o.rz,o.red,o.green,o.blue,o.alpha);
                if(o.dynamic){
                    local a=o.anime;
                    // Native anime setters 48af50 truncate RGBA components to bytes.
                    local color0=(a.vertex_red0*255).tointeger() | ((a.vertex_green0*255).tointeger()<<8) |
                                 ((a.vertex_blue0*255).tointeger()<<16) | ((a.vertex_alpha0*255).tointeger()<<24);
                    local color1=(a.vertex_red1*255).tointeger() | ((a.vertex_green1*255).tointeger()<<8) |
                                 ((a.vertex_blue1*255).tointeger()<<16) | ((a.vertex_alpha1*255).tointeger()<<24);
                    sprites+=format(",%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%d,%d",a.left,a.top,a.width,a.height,a.radius0,a.radius1,color0,color1);
                }
                sprites+=format(",%d,%d",o.renderOrder,o.priority);
            }
            return sprites;
        }
    };
    return host;
};
