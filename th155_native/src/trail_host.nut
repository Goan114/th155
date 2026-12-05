// Host bindings for the retail SetTrail and FreeObjectCommonInit closures.
return function(patterns) {
    local create={}, effect={}, update={}, live=[],serial=0;
    local effectMatrix=dofile("/effect-layer.nut");
    loadfile("/c0562d7e.bin").call(create);
    loadfile("/80b73cf8.bin").call(effect);
    loadfile("/b798bd3f.bin").call(update);
    local makeObject=function(px,py,dir,init,params,vector,who) {
        local o={x=px,y=py,direction=dir,owner=params.owner,parent=null,
            team=params.owner.team,actorType=0,initTable=null,va=null,vf=null,linkObject=null,
            who=who,sx=1.0,sy=1.0,rz=0.0,red=1.0,green=1.0,blue=1.0,alpha=1.0,motion=-1,keyTake=0,key=0,raw=0,
            vx=0.0,vy=0.0,count=0,order=::NewBattleObjectOrder(),parentX=0.0,parentY=0.0,
            anime={length=12,radius0=75.0},points=[],released=false,stateLabel=null,keyAction=null,
            drawPriority=200,updateFunction=null,endTake=null,endMotion=null,
            nativePoints=null,nativeEmitters=null,serial=++serial,
            Vector3=vector,KeyActionCheck=::KeyActionCheck,
            FreeObject_Update=update.FreeObject_Update,
            SetMotion=function(m,t){
                if(!((who==0 && m==2009 && (t==4 || t==6)) || (who==1 && m==2019 && t==3))) throw "unsupported free-object take";
                motion=m;keyTake=t;raw=0;
            },
            DrawActorPriority=function(p){drawPriority=p;},
            SetEndTakeCallbackFunction=function(f){endTake=f;},
            SetEndMotionCallbackFunction=function(f){endMotion=f;},
            SetUpdateFunction=function(f){updateFunction=f;},
            SetTeamFreeObject=function(){team=owner.team;},
            ReleaseActor=function(){released=true;}};
        live.append(o);
        init.call(o,params);
        return o;
    };
    return {
        clear=function(){foreach(o in live)o.released=true;live.clear();},
        live=live,
        attach=function(shot,who=0) {
            shot.player_effect_class <- effect;
            shot.linkObject <- null;
            shot.drawPriority <- 200;
            shot.DrawActorPriority <- function(priority){drawPriority=priority;};
            shot.SetParent <- function(parent,px,py){
                this.parent=parent;
                parentX=px;parentY=py;x=parent?parent.x+px*parent.direction:px;y=parent?parent.y+py:py;
            };
            shot.CreateActor2DDynamic <- function(cls,px,py,dir,init,params) {
                return makeObject(px,py,dir,init,params,shot.Vector3,who);
            };
            shot.SetFreeObject=function(px,py,dir,action,args) {
                local params={owner=owner.weakref(),init=function(t){action.call(this,args);}};
                return makeObject(px,py,dir,effect.FreeObjectCommonInit,params,Vector3,who);
            };
            shot.SetTrail <- create.SetTrail;
            shot.ReleaseActor=function(){
                released=true;
                if(linkObject) foreach(o in linkObject) if(o) o.ReleaseActor();
            };
        },
        advance=function() {
            foreach(o in live) if(!o.released) {
                if(o.parent && o.parent.released) o.ReleaseActor();
                else {
                    if(o.updateFunction) o.updateFunction();
                    o.raw+=100;
                    local take=patterns[o.who][o.motion][o.keyTake];
                    if(!take[0] && o.raw>=take[2]) {
                        if(take[1].len()!=1) throw "unsupported multi-key free-object callback";
                        if(typeof o.keyAction=="function") o.keyAction.call(o);
                        else if(o.keyAction) o.keyAction[0].call(o);
                        else if(o.endMotion) o.endMotion();
                    }
                }
            }
            for(local i=live.len()-1;i>=0;--i) if(live[i].released) live.remove(i);
        },
        syncParents=function(){foreach(o in live)if(o.parent){o.x=o.parent.x+o.parentX*o.parent.direction;o.y=o.parent.y+o.parentY;}},
        advancePoints=function() {
            // The retail EFT world includes roots created by this actor update.
            // Keep the independently verified free-object PAT clock unchanged.
            foreach(o in live) if(!o.released && o.keyTake==4) {
                if(o.nativePoints==null) {
                    o.nativePoints=[];
                    o.nativeEmitters=[];
                    foreach(index in [0,1,2,3])o.nativeEmitters.append(EffectPoint.CreateEmitter(index));
                }
                foreach(emitter in o.nativeEmitters) {
                    local added=EffectPoint.Emit(emitter,o.x,o.y,
                        effectMatrix[0]*o.direction*o.sx,effectMatrix[1]*o.sy,
                        effectMatrix[4]*o.direction*o.sx,effectMatrix[5]*o.sy);
                    foreach(p in added)o.nativePoints.append(p);
                }
                local expired=[];
                foreach(i,p in o.nativePoints)if(!EffectPoint.Advance(p))expired.append(i);
                for(local i=expired.len()-1;i>=0;--i)o.nativePoints.remove(expired[i]);
            }
        },
        snapshots=function() {
            local text="";
            foreach(o in live) if(!o.released && o.keyTake==6) {
                local px=o.x,py=o.y;
                if(!o.points.len() || o.points[0][0]!=px || o.points[0][1]!=py) {
                    o.points.insert(0,[px,py]);
                    if(o.points.len()>o.anime.length.tointeger()) o.points.pop();
                }
                // The native layer truncates radius0 before converting to half-width.
                text+=format(";%.9g,%.9g,%d,%.9g,%.9g,%.9g",px,py,o.raw,
                    o.anime.radius0,o.anime.length,o.anime.radius0.tointeger()*0.5);
                foreach(p in o.points) text+=format(",%.9g,%.9g",p[0],p[1]);
            }
            return text;
        },
        shotTrails=function() {
            local text="";
            foreach(o in live) if(!o.released && o.who==1 && o.motion==2019) {
                local px=o.x,py=o.y;
                if(!o.points.len() || o.points[0][0]!=px || o.points[0][1]!=py) {
                    o.points.insert(0,[px,py]);
                    if(o.points.len()>o.anime.length.tointeger())o.points.pop();
                }
                text+=format(";%d,%d,%d,%d,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%d,%.9g,%.9g,%.9g",
                    o.who,1-o.owner.master,o.motion,o.keyTake,o.red,o.green,o.blue,o.alpha,px,py,o.raw,
                    o.anime.radius0,o.anime.length,o.anime.radius0.tointeger()*0.5);
                foreach(p in o.points)text+=format(",%.9g,%.9g",p[0],p[1]);
            }
            return text;
        },
        effects=function() {
            local text="";
            foreach(o in live) if(!o.released && o.keyTake==4)
                text+=format(";%d,%.9g,%.9g,%.9g,%.9g,%.9g,%d,%.9g",
                    o.keyTake,o.x,o.y,o.sx,o.sy,o.rz,o.raw,o.direction);
            return text;
        },
        particles=function() {
            local text="";
            foreach(o in live) if(!o.released && o.nativePoints) foreach(p in o.nativePoints) {
                local state=EffectPoint.Snapshot(p);
                text+=";";
                foreach(i,value in state) {
                    if(i) text+=",";
                    text+=typeof value=="integer" ? format("%d",value) : format("%.9g",value);
                }
                text+=format(",%d",o.serial);
            }
            return text;
        }
    };
};
