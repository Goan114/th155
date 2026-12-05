// Player-owned grab anchors and PAT-only throw sprites. Their original init
// and update closures run here; common resource pickups keep their own host.
return function(shotSpeed) {
    local live=[],frameEnd=0,host=null;
    host={
        clear=function(){foreach(o in live)o.released=true;live.clear();frameEnd=0;},
        spawn=function(px,py,dir,action,params,pare=null) {
            params.pare <- pare;
            local player=("owner" in this)?owner:this;
            local o={x=px,y=py,direction=dir,who=who,side=1-player.master,
                owner=player,team=team,initTable=params,motion=-1,keyTake=0,key=0,raw=0,order=::NewBattleObjectOrder(),
                vx=0.0,vy=0.0,vx_slow=false,va=::BattleVector3(),moveThisTick=false,sx=1.0,sy=1.0,red=1.0,green=1.0,blue=1.0,alpha=1.0,rz=0.0,
                vf=::BattleVector3(),vfBaria=::BattleVector3(),
                stateLabel=null,keyAction=null,endMotionCallback=null,func=null,target=null,callbackFrame=null,
                parent=null,parentX=0.0,parentY=0.0,linkObject=null,released=false,count=0,priority=190,screen=false,
                flag1=null,flag2=null,flag3=null,flag4=null,flag5=null,
                rand=::rand,PlaySE=player.PlaySE,SetFreeObject=host.spawn,
                DrawActorPriority=function(order){priority=order;},
                DrawScreenActorPriority=function(order){priority=order;screen=true;},
                SetSpeed_XY=::SetSpeed_XY,AddSpeed_XY=::AddSpeed_XY,ConvertTotalSpeed=shotSpeed,
                SetMotion=function(m,t){motion=m;keyTake=t;key=raw=0;},
                SetKeyFrame=function(k){key=k;raw=k?LocalPattern(this)[1][k-1][0]:0;},
                SetParent=function(p,dx,dy){parent=p;parentX=dx;parentY=dy;},
                Warp=function(px,py){x=px;y=py;},
                Release=function(){released=true;},ReleaseActor=player.ReleaseActor,EndtoFreeMove=function(){ReleaseActor();}};
            live.append(o);action.call(o,params);return o;
        },
        actors=function(){return live;},
        beginFrame=function(){frameEnd=live.len();},
        syncParents=function(){foreach(o in live)if(o.parent){o.x=o.parent.x+o.parentX;o.y=o.parent.y+o.parentY;}},
        advance=function() {
            for(local i=0;i<frameEnd;++i) {
                local o=live[i];if(o.released)continue;
                if(o.parent){o.x=o.parent.x+o.parentX;o.y=o.parent.y+o.parentY;}
                o.moveThisTick=true;
                if(o.stateLabel)o.stateLabel();
                if(!o.released && o.motion>=0)AdvancePose(o);
            }
            for(local i=live.len()-1;i>=0;--i)if(live[i].released)live.remove(i);
        },
        move=function(){foreach(o in live)if(!o.parent && o.moveThisTick){o.x+=o.vx;o.y+=o.vy;}},
        sprites=function() {
            local text="";
            foreach(o in live)if(!o.released && o.motion>=0){text+=format(";%d,%d,%d,%d,%d,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g",
                o.who,o.side,o.motion,o.keyTake,o.key,o.x,o.y,o.direction,o.sx,o.sy,o.red,o.green,o.blue,o.alpha,o.rz);
                if(o.screen)text+=",1";
            }
            return text;
        }
    };
    return host;
};
