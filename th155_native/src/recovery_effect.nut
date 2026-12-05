// Retail common effect actors, recovery particles and team-change rings. PAT is independent
// of the asynchronous particle clock; both are preserved by this host.
return function() {
    local effects={},create={},live=[],advancing=false;
    loadfile("/7ca19680.bin").call(effects);
    loadfile("/bdc10be7.bin").call(effects);
    loadfile("/07fcabc4.bin").call(effects);
    loadfile("/c0562d7e.bin").call(create);
    foreach(name in ["EF_CommonInit","EF_SpeedLine","EF_SpellCharge","Round_Call_KO","Round_Call_Win1P","Round_Call_Win2P"])
        ::actor.effect_class[name] <- effects[name];
    ::actor.SetEffect <- create.SetEffect.bindenv(::actor);
    local bank=("effect_mgr" in ::actor)?::actor.effect_mgr:null;
    local patternData=bank?bank.timing:dofile("/effect-timing.nut");
    local timing={};foreach(row in patternData)timing[row[0]]<-row[1];
    local dynamicDefaults={};foreach(row in dofile("/effect-dynamic.nut"))dynamicDefaults[row[0]]<-row[1];
    local advanceActor=function(o) {
        o.active=true;
        if(o.updateFunction)o.updateFunction();
        if(o.released)return;
        o.raw+=100;
        local take=timing[o.motion][o.take],at=take[0]?o.raw%take[2]:o.raw;
        if(!take[0] && at>=take[2]) {
            if(typeof o.keyAction=="function")o.keyAction();
            if(o.rawActor && o.endTake)o.endTake();
            if(!o.released && o.endMotion)o.endMotion();
        } else {
            o.key=0;local end=take[1][0];
            while(o.key+1<take[1].len() && at>=end){++o.key;end+=take[1][o.key];}
        }
        if(o.nativePAT!=null) {
            ::NativeReplayEffects.UpdateCommon(o.nativePAT,o.key);
            ::NativeReplayEffects.CommitCommon(o.nativePAT,o.x,o.y,o.direction,o.isVisible);
        }
    };
    ::actor.effect_mgr <- {timing=patternData,CreateActor2D=function(cls,px,py,dir,init,params) {
        // Other effect bindings are still null in the local match host.
        if(init && params.init==null)return {Release=function(){}};
        local o={x=px,y=py,direction=dir,sx=1.0,sy=1.0,rx=0.0,ry=0.0,rz=0.0,alpha=1.0,red=1.0,green=1.0,blue=1.0,actorType=0,initTable=null,
                 motion=-1,take=0,keyTake=0,key=0,raw=0,stateLabel=null,keyAction=null,
                 endTake=null,endMotion=null,updateFunction=null,released=false,active=advancing,rawActor=init==null,
                 emitters=[],roundPoints=[],ring=null,dashRing=null,stun=null,parent=null,parentX=0.0,parentY=0.0,anime=null,
                 func=null,flag1=0,isVisible=true,priority=200,renderOrder=0,nativePAT=null,effect_class=effects,SetEffect=create.SetEffect,SetEffectDynamic=create.SetEffectDynamic,
                 EF_Team_ChangeB_Front=effects.EF_Team_ChangeB_Front,
                 EF_GuardRing=effects.EF_GuardRing,
                 EF_SpeedLine=effects.EF_SpeedLine,EF_SpeedLine_Bar=effects.EF_SpeedLine_Bar,
                 EF_SpellChargeRing=effects.EF_SpellChargeRing,EF_SpellChargePart=effects.EF_SpellChargePart,
                 rand=::rand,PlaySE=::PlaySE,count=0,infoSlot=false,slotType=0,
                 EF_CommonUpdate=effects.EF_CommonUpdate,KeyActionCheck=::KeyActionCheck,
                 SetMotion=function(m,t){motion=m;take=keyTake=t;key=raw=0;},
                 SetKeyFrame=function(k){key=k;raw=0;for(local i=0;i<k;++i)raw+=timing[motion][take][1][i];},
                 SetUpdateFunction=function(f){updateFunction=f;},
                 SetEndTakeCallbackFunction=function(f){endTake=f;},
                 SetEndMotionCallbackFunction=function(f){endMotion=f;},
                 Update=function(){advanceActor(this);},
                 SetParent=function(p,dx,dy){parent=p;parentX=dx;parentY=dy;},
                 Warp=function(px,py){x=px;y=py;},
                 ConnectRenderSlot=function(slot,order){priority=order;renderOrder=::NewBattleRenderOrder();slotType=slot==::graphics.slot.info?1:slot==::graphics.slot.status?2:0;infoSlot=slotType==1;},
                 ReleaseActor=function(){Release();},Release=function(){released=true;if(nativePAT!=null){::NativeReplayEffects.ReleaseCommon(nativePAT);nativePAT=null;}}};
        if(init)init.call(o,params);
        if(o.motion==39) {
            // This take contains only a PAT6 wallHit root. The shared native
            // worker owns its point/shine/spark/ring clocks and materials.
            o.nativePAT=::NativeReplayEffects.CreateCommon(o.motion,o.take);
            ::NativeReplayEffects.CommitCommon(o.nativePAT,o.x,o.y,o.direction,o.isVisible);
            ::NativeReplayEffects.UpdateCommon(o.nativePAT,o.key);
        }
        else if(o.motion==51)for(local i=0;i<4;++i)o.emitters.append({state=EffectPoint.CreateRecoveryEmitter(i),points=[]});
        else if((o.motion==3 && o.take==1) || (o.motion==4 && o.take==0)) {
            // Both original PAT takes contain the same identity-matrix EFT layer.
            o.roundPoints.append({state=EffectPoint.CreateEmitterFrom("/graze_petal.eft",0,true),points=[]});
        }
        else if(o.motion==301 && o.take==0) {
            for(local i=0;i<3;++i)o.roundPoints.append({state=EffectPoint.CreateEmitterFrom("/kanzen_hyoui.eft",i),points=[]});
            o.roundPoints.append({ring=EffectRing.CreateTeamBreak()});
        }
        else if(o.motion==301 && o.take==1) {
            o.ring=EffectRing.Create();
            foreach(i in [0,1,2,4])o.emitters.append({state=EffectPoint.CreateTeamChangeEmitter(i),points=[]});
        }
        else if(o.motion==52 && o.take==0)o.dashRing=EffectRing.CreateDashFront();
        else if(o.motion==52 && o.take==1)o.emitters.append({state=EffectPoint.CreateDashLineEmitter(0),points=[]});
        else if(o.motion==58)for(local i=0;i<2;++i)o.emitters.append({state=EffectPoint.CreateAuraEmitter(i),points=[]});
        else if(o.motion==20)o.stun=EffectStun.Create();
        else if(o.motion==31 || o.motion==32)::effect.Create(o.motion==31?1001:1002,{x=o.x,y=o.y,z=0.0},null,::graphics.slot.actor,200,4096);
        live.append(o);
        return o;
    }};
    ::actor.effect_mgr.CreateActor2DDynamic <- function(cls,px,py,dir,init,params) {
        local o=CreateActor2D(cls,px,py,dir,init,params);
        local values=dynamicDefaults[o.take];
        o.anime={left=values[0],top=values[1],width=values[2],height=values[3],radius0=values[4],radius1=values[5],
                    vertex_red0=1.0,vertex_green0=1.0,vertex_blue0=1.0,vertex_alpha0=1.0,
                    vertex_red1=1.0,vertex_green1=1.0,vertex_blue1=1.0,vertex_alpha1=1.0};
        return o;
    };
    // actor.nut::SetEffectLight creates a raw effect actor, updates it once
    // immediately, and releases it at the end of its selected take.
    ::actor.SetEffectLight <- function(px,py,motion,take=0) {
        local o=::actor.effect_mgr.CreateActor2D(::actor.effect_class,px,py,1.0,null,null);
        o.SetMotion(motion,take);o.ConnectRenderSlot(::graphics.slot.info,10);
        if(motion==1001 && take==1)for(local i=0;i<6;++i)o.roundPoints.append({state=EffectPoint.CreateRoundKOEmitter(i),points=[]});
        if(motion==1001 && (take==2 || take==3)) {
            local path=take==2?"/round_timeup.eft":"/round_draw.eft";
            for(local i=0;i<2;++i)o.roundPoints.append({state=EffectPoint.CreateEmitterFrom(path,i),points=[]});
            if(take==2)o.roundPoints.append({ring=EffectRing.CreateFrom(path,2)});
        }
        if(motion==1000)for(local i=0;i<14;++i)o.roundPoints.append({state=EffectPoint.CreateEmitterFrom(format("/round_%d_long.eft",take+1),i),points=[]});
        if(motion==1001 && take==0)for(local i=0;i<8;++i) {
            if(i==6)o.roundPoints.append({ring=EffectRing.CreateRoundFight()});
            else o.roundPoints.append({state=EffectPoint.CreateEmitterFrom("/round_fight.eft",i),points=[]});
        }
        o.SetEndTakeCallbackFunction(function(){Release();});o.Update();
    };
    local particleText=function(motion) {
        local text="";
        foreach(o in live)if(o.motion==motion && o.isVisible)foreach(e in o.emitters)foreach(p in e.points) {
            local state=EffectPoint.Snapshot(p);
            if(o.parent && motion!=52){state[3]+=o.x;state[4]+=o.y;}
            text+=";";
            foreach(i,v in state)text+=(i?",":"")+(typeof v=="integer"?format("%d",v):format("%.9g",v));
        }
        return text;
    };
    ::actor.effect_class.EF_Guard <- effects.EF_Guard;
    ::actor.effect_class.EF_Counter <- effects.EF_Counter;
    ::actor.effect_class.EF_StanStar <- effects.EF_StanStar;
    return {
        clear=function(){foreach(o in live)o.Release();live.clear();},
        attach=function(p) {
            p.effect_class <- effects;
            p.SetEffect <- create.SetEffect;
            p.EF_Recover=effects.EF_Recover;
            p.EF_Dash <- effects.EF_Dash;p.EF_DashLine <- effects.EF_DashLine;
            p.EF_Team_ChangeB=effects.EF_Team_ChangeB;
            p.EF_Team_Change <- effects.EF_Team_Change;
            p.Hyoui_Aura=effects.Hyoui_Aura;
            p.EF_HitSmashC <- effects.EF_HitSmashC;
            p.EF_HitSmashB <- effects.EF_HitSmashB;
            p.EF_KO_Flash <- effects.EF_KO_Flash;
            p.EF_StunBreak <- effects.EF_StunBreak;
            p.EF_HitWall <- effects.EF_HitWall;
            p.EF_HitGround <- effects.EF_HitGround;
        },
        advance=function() {
            // New actors are visible at raw=0 immediately, but the current
            // group update visits only the actors present at its entry.
            advancing=true;local end=live.len();
            for(local i=0;i<end;++i) {
                advanceActor(live[i]);
            }
            advancing=false;
            for(local i=live.len()-1;i>=0;--i)if(live[i].released)live.remove(i);
        },
        advanceRoundPoints=function() {
            foreach(o in live)
                foreach(e in o.roundPoints) {
                    if("ring" in e){EffectRing.Advance(e.ring);continue;}
                    local petal=o.motion==3 || o.motion==4;
                    local sx=o.motion==301 || petal?o.direction*o.sx:1.0,sy=o.motion==301 || petal?o.sy:1.0;
                    if(!petal || o.key==0)foreach(p in EffectPoint.Emit(e.state,o.x,o.y,sx,0.0,0.0,sy))e.points.append(p);
                    for(local i=e.points.len()-1;i>=0;--i)if(!EffectPoint.Advance(e.points[i]))e.points.remove(i);
                }
        },
        advancePoints=function() {
            foreach(o in live) {
                if(o.ring)EffectRing.Advance(o.ring);
                if(o.dashRing && !EffectRing.Advance(o.dashRing))o.dashRing=null;
                if(o.parent){
                    local p=o.motion==20?o.parent.team.current:o.parent;
                    // Dash parents retain their last pose transform during hit
                    // stop, including the final frame's body-position correction.
                    if(o.motion!=52 || p.moveThisTick){o.x=p.x+o.parentX;o.y=p.y+o.parentY;}
                }
                if(o.stun)EffectStun.Advance(o.stun,o.x,o.y,o.direction);
                foreach(e in o.emitters) {
                    if(o.motion==52) {
                        // PAT 52/1 places the source 100 units forward. Particles
                        // retain world coordinates after the source moves or exits.
                        if(o.key==0)foreach(p in EffectPoint.Emit(e.state,o.x+100.0*o.direction,o.y,o.direction*o.sx,0.0,0.0,o.sy))e.points.append(p);
                    } else foreach(p in EffectPoint.Emit(e.state,o.parent?0.0:o.x,o.parent?0.0:o.y,o.direction*o.sx,0.0,0.0,o.sy))e.points.append(p);
                    for(local i=e.points.len()-1;i>=0;--i)if(!EffectPoint.Advance(e.points[i]))e.points.remove(i);
                }
            }
        },
        actors=function(appearance=false,rotation=false) {
            local text="";
            foreach(o in live) if(o.active) {
                text+=format(";%d,%d,%d,%d,%.9g,%.9g,%.9g,%.9g,%.9g",
                    o.motion,o.take,o.key,o.raw,o.x,o.y,o.direction,o.sx,o.sy);
                if(appearance)text+=format(",%.9g,%.9g,%.9g,%.9g",o.red,o.green,o.blue,o.alpha);
                if(rotation)text+=format(",%.9g,%.9g,%.9g",o.rx,o.ry,o.rz);
            }
            return text;
        },
        particles=function(){return particleText(51);},
        dashLines=function(){return particleText(52);},
        changeParticles=function(){return particleText(301);},
        auraParticles=function(){return particleText(58);},
        guardSprites=function() {
            // CommonInit connects a parent before its initializer creates the
            // ring. Initialization returns in the opposite order;render-slot
            // connection order,independent of update order,breaks priority ties.
            local text="",draws=[];
            // Guard actors connect their render slot during initialization;
            // their raw=0 pose is drawn before their first group update.
            foreach(o in live)if(!o.released && o.motion==0)draws.append(o);
            draws.sort(function(a,b){return a.priority!=b.priority?a.priority<=>b.priority:a.renderOrder<=>b.renderOrder;});
            foreach(o in draws)
                text+=format(";%.9g,%.9g,%.9g,%d,%d,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g",
                    o.x,o.y,o.direction,o.take,o.key,o.sx,o.sy,o.red,o.green,o.blue,o.alpha,o.ry);
            return text;
        },
        stunBatches=function() {
            local text="[",comma=false;
            foreach(o in live)if(o.stun && o.isVisible) {
                if(comma)text+=",";comma=true;text+=EffectStun.Snapshot(o.stun);
            }
            return text+"]";
        },
        embeddedBatches=function() {
            local text="";
            foreach(o in live)if(o.isVisible) {
                // Keep PAT roots in live creation order,including a wall
                // burst between earlier and later pickup petals.
                if(o.nativePAT!=null) {
                    if(text.len())text+=",";
                    text+=format("[-1,%d,[],1,%d,%d]",o.nativePAT,o.priority,o.renderOrder);
                }
                else if((o.motion==3 && o.take==1) || (o.motion==4 && o.take==0)) {
                    if(text.len())text+=",";
                    text+=format("[6,[%.9g,%.9g,0],[[0,1,[",o.x,o.y);
                    foreach(e in o.roundPoints)foreach(i,p in e.points) {
                        if(i)text+=",";text+="[";
                        foreach(j,v in EffectPoint.Snapshot(p))text+=(j?",":"")+(typeof v=="integer"?format("%d",v):format("%.9g",v));
                        text+="]";
                    }
                    // Actor-owned PAT effects follow common sprites; direct
                    // EFT effects use their separate earlier render phase.
                    text+=format("],0]],1,%d,%d]",o.priority,o.renderOrder);
                }
            }
            return text;
        },
        feedbackSprites=function() {
            local text="";
            foreach(o in live)if((o.active || (o.motion==301 && o.take==0)) && o.isVisible && (o.motion==21 || o.motion==42 || o.motion==73 || (o.motion==301 && o.take==0) || o.motion==1000 || o.motion==1001 || o.motion==1003 || o.motion==1010)) {
                if(o.motion==1010 && o.take==1){text+=";1010";continue;}
                if(o.motion==301 || o.motion==1000 || o.motion==1001) {
                    foreach(e in o.roundPoints) {
                        if("ring" in e) {
                            local state=EffectRing.Snapshot(e.ring);
                            if(state[1]==0 || state[1]==4)continue;
                            state.extend(EffectRing.Matrix(o.x,o.y));text+=format(";%d,%d,%d",o.motion,o.take,o.motion==301?3:6);
                            foreach(v in state)text+=","+(typeof v=="integer"?format("%d",v):format("%.9g",v));
                        } else foreach(p in e.points) {
                            text+=format(";%d,%d",o.motion,o.take);
                            foreach(v in EffectPoint.Snapshot(p))text+=","+(typeof v=="integer"?format("%d",v):format("%.9g",v));
                        }
                    }
                    continue;
                }
                text+=format(";%d,%d,%d,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%d,%d",
                    o.motion,o.take,o.key,o.x,o.y,o.direction,o.sx,o.sy,o.red,o.green,o.blue,o.alpha,o.rz,o.slotType,o.priority);
                if(o.anime) {
                    local a=o.anime;
                    local c0=(a.vertex_red0*255).tointeger() | ((a.vertex_green0*255).tointeger()<<8) | ((a.vertex_blue0*255).tointeger()<<16) | ((a.vertex_alpha0*255).tointeger()<<24);
                    local c1=(a.vertex_red1*255).tointeger() | ((a.vertex_green1*255).tointeger()<<8) | ((a.vertex_blue1*255).tointeger()<<16) | ((a.vertex_alpha1*255).tointeger()<<24);
                    text+=format(",%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%d,%d",a.left,a.top,a.width,a.height,a.radius0,a.radius1,c0,c1);
                }
            }
            return text;
        },
        changeBatches=function() {
            local text="",point=0,ring=0;
            foreach(o in live)if(o.ring) {
                local end=point;
                if(o.isVisible)foreach(e in o.emitters)end+=e.points.len();
                local visibleRing=EffectRing.Snapshot(o.ring)[1]!=4;
                if(end>point || visibleRing)text+=format(";%d,%d,%d",point,end,visibleRing?ring:-1);
                point=end;if(visibleRing)++ring;
            }
            return text;
        },
        rings=function() {
            local text="";
            foreach(o in live)if(o.ring) {
                local state=EffectRing.Snapshot(o.ring);
                if(state[1]==4)continue;
                state.extend(EffectRing.Matrix(o.x,o.y));text+=";";
                foreach(i,v in state)text+=(i?",":"")+(typeof v=="integer"?format("%d",v):format("%.9g",v));
            }
            return text;
        },
        dashRings=function() {
            local text="";
            foreach(o in live)if(o.dashRing && o.isVisible) {
                local state=EffectRing.DashSnapshot(o.dashRing);
                if(state[1]==4)continue;
                state.extend(EffectRing.DashMatrix(o.dashRing,o.x,o.y,o.direction));text+=";";
                foreach(i,v in state)text+=(i?",":"")+(typeof v=="integer"?format("%d",v):format("%.9g",v));
            }
            return text;
        },
        sprites=function() {
            local text="";
            foreach(o in live)if(o.motion==301 && o.take==2)
                text+=format(";%.9g,%.9g,%.9g,%d,%d,%.9g,%.9g,%.9g,%.9g",
                    o.x,o.y,o.direction,o.take,o.key,o.sx,o.sy,o.alpha,o.green);
            return text;
        }
    };
};
