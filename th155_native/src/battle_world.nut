// One owned battle world. Shared menu/input objects live in the session.
return function(entry=null) {
if(!("NativeAudioPlay"in getroottable()))::NativeAudioPlay <- function(id){};
dofile("/3d3cbe56.bin");
dofile("/d4647d08.bin");
dofile("/67343ec3.bin");
dofile("/9411b2ca.bin");
local shotSpeed=::ConvertTotalSpeed;
dofile("/6f86aabe.bin");
dofile("/8debd698.bin");
dofile("/1f25f22e.bin");
dofile("/de387d83.bin");
dofile("/361a6a26.bin");
dofile("/77689bc4.bin");
dofile("/5c3ef194.bin");
dofile("/fbf40c97.bin");
dofile("/a93a67bd.bin");
dofile("/6c21aae0.bin");
dofile("/57951563.bin");
local objects={};
loadfile("/9365be9c.bin").call(objects);
local marisaShots={};
loadfile("/9b2f308b.bin").call(marisaShots);
dofile("/reimu_volley.nut");
dofile("/skill_host.nut");
dofile("/ground_reaction.nut");
// Bounds follow battle_param.nut PC47..83; final start coordinates PC93..125.
::battle <- {state=8,slow_count=0,time_stop_count=0,enableTimeUp=true,
             start_x=[512.0,768.0],start_y=[360.0,360.0],start_direction=[1.0,-1.0],
             scroll_left=0,scroll_right=1280,scroll_top=0,scroll_bottom=720,corner_top=0,
             corner_left=40,corner_right=1240,corner_bottom=670.0,
             corner_left_actor=-1,corner_right_actor=-1};
local battleScene=::battle;
loadfile("/468d3037.bin").call(::battle);
local kits=[], commonStand=::Stand;
local createInputCommand=dofile("/input_command.nut");
local originalClasses={},playerFunctions={};
loadfile("/3b445b07.bin").call(originalClasses);
loadfile("/a5123f8c.bin").call(playerFunctions);
local actorCreation={};loadfile("/c0562d7e.bin").call(actorCreation);
foreach (file in ["/f02f03d2.bin","/fd6227a9.bin"]) {
    ::Stand=commonStand;
    dofile(file);
    local kit={standUpdate=::Stand,stand=::Stand_Init,front=::MoveFront_Init,back=::MoveBack_Init,
                 win=::Func_Win,WinA=::WinA,WinB=::WinB,timeDemo=::Func_Lose,lose=::Lose,
                 up=::SlideUp_Init,down=::SlideFall_Init,close=::Atk_Low_Init,far=::Atk_Mid_Init,shot=::Shot_Normal_Init,grab=::Atk_Grab_Hit,grabActor=::Grab_Actor,
                 throwAction=(file=="/fd6227a9.bin")?::Atk_Throw:null,combo={}};
    kit.begin <- {};
    foreach(name in ["Func_BeginBattle","BeginBattleA","BeginBattleB","BeginBattle","BeginBattle_Slave",
        "BeginBattle_SlaveYukari","BeginBattle_Koishi","BeginBattle_Kasen","BeginBattle_Yukari"])
        if(name in getroottable())kit.begin[name] <- getroottable()[name];
    loadfile(file=="/fd6227a9.bin"?"/ce63a6e2.bin":"/131908b5.bin").call(kit.combo);
    foreach(name in ["Atk_RushA_Init","Atk_RushB_Init","Atk_RushC_Front_Init","Atk_RushC_Upper_Init","Atk_RushC_Under_Init","Atk_HighUnder_Init","Atk_RushA_Far_Init","Atk_HighFront_Init","Atk_HighFront","Atk_Mid_Air_Init","Atk_RushA_Air_Init","Atk_HighFront_Air_Init","Atk_HighUnder_Air_Init","Atk_HighUpper_Air_Init","Shot_Normal_Init","Shot_Normal_Air_Init","Shot_Normal_Upper_Init","Shot_Normal_Under_Init","Shot_Normal_Upper_Air_Init","Shot_Normal_Under_Air_Init","Shot_Front_Init","Shot_Front_Air_Init","Shot_Charge_Init","Shot_Charge_Air_Init","Shot_Charge_Fire","Shot_Burrage_Init","DashFront_Init","DashBack_Init","Atk_HighDash_Init","Atk_LowDash_Init","SP_A_Init","SP_A_Bloom","SP_B_Init","SP_C_Init","SP_D_Init"])
        kit.combo[name] <- getroottable()[name];
    if(file=="/f02f03d2.bin") {
        kit.combo.SP_D_Air_Init <- ::SP_D_Air_Init;
        kit.combo.SP_A_Air_Init <- ::SP_A_Air_Init;
    }
    kits.append(kit);
}
local config=dofile("/stage.nut");
if(entry!=null){config[0]=entry.count;config[2]=entry.seed;}
local actors=[], projectiles=[], nextId=1, tick=config[0],renderSequence=0;
local patFighters=[];
::NativeReplayEffects.Reset();
local objectOrder=0;
::NewBattleObjectOrder <- function(){return ++objectOrder;};
::NewBattleRenderOrder <- function(){return ++renderSequence;};
local power=dofile("/occult_power.nut")(objects,shotSpeed);
local playerFree=dofile("/player_free.nut")(shotSpeed);
srand(config[2]);
// At this replay's entry count 861, the retail stream has consumed one draw.
// The first ten scatter angle/speed pairs identify the same stream position.
if(config[0]!=0)rand();
local patterns=[{},{}]; // Marisa, Reimu
foreach (who,list in config[1]) foreach (row in list) patterns[who][row[0]] <- row[1];
local trailHost=dofile("/trail_host.nut")(patterns);
function Pose(p) {return patterns[p.who][p.motion][p.keyTake][1][p.key];}
function LocalPattern(p){return patterns[p.who][p.motion][p.keyTake];}
function PatternActorField(name) {
        if(name=="cancelLV")return patterns[who][motion][keyTake][3];
        if(name=="point0_x" || name=="point0_y" || name=="point1_x" || name=="point1_y") {
            local points=callbackPoints==null?Pose(this)[5]:callbackPoints,index=name[5]-48;
            // Empty PAT point lists use the actor origin (native grab clash).
            if(index>=points.len())return name[7]==120?x:y;
            local point=points[index];
            return name[7]==120?x+direction*point[0]:y+point[1];
        }
        throw null;
}
function ResumeMovement() {
    team.ResetCombo();
    hitBackFlag=0.0;
    GetFront();
    if(centerStop*centerStop<=1) {
        Stand=kits[who].standUpdate;
        kits[who].stand.call(this,null);
    } else {
        local falling=y>centerY ? va.y>6.0 : va.y>=-6.0;
        local init=falling ? ::Fall_Init : ::Up_Init;
        init.call(this,null);
    }
    // InputMove permits ordinary held movement again near the center line.
    if(centerStop*centerStop<=1) {
        if(input.y<=-3) kits[who].up.call(this,null);
        else if(input.y>=3) kits[who].down.call(this,null);
        else if(input.x!=0) {
            local init=input.x*direction>0 ? kits[who].front : kits[who].back;
            init.call(this,null);
        }
    }
}
local combatFields=["damagePoint","hitStopE","hitStopP","guardStopE","guardStopP","firstRate",
    "comboRate","addKnock","addStan","bariaBreak","guardDamage","guardLost","addSP","recover",
    "minRate","stopVecX","stopVecY","hitSE","hitVecX","hitVecY","grazeKnock","atkType","atkRank",
    "hitEffect","flagAttack"];
function CreateSide(index,character=null) {
    local initialActive=character==null;
    if(character==null)character=1-index;
    local r=GroundReaction(index==0?512.0:768.0,360.0,9999,9999,{});
    local p=r.player;
    foreach(cls in [originalClasses.ActorBase,originalClasses.ActorCommon])
        foreach(name,value in cls)if(!p.rawin(name))p[name] <- value;
    local members={};loadfile("/c2ae906a.bin").call(members);
    foreach(name,value in members)if(!p.rawin(name))p[name] <- value;
    p.isActive <- true; p.type <- 1-character; p.who <- character; p.master <- 1-index; p.contact <- r.contact;
    p.patVisualId <- index*2+(initialActive?0:1);
    local setMotion=p.SetMotion;
    p.SetMotion=function(m,t){setMotion.call(this,m,t);::NativeReplayEffects.Select(patVisualId,who,m,t);};
    patFighters.append(p);
    p.autoCamera <- true;p.cameraPos <- {x=p.x,y=p.y};
    p.opponent <- null; p.direction=index==0?1.0:-1.0;
    p.team.ResetCombo <- ::PlayerTeamData.ResetCombo;
    p.team.time_stop_count <- 0;
    p.team.mp <- 1000; p.team.mp_stop <- 0;
    p.team.AddMP <- ::PlayerTeamData.AddMP; p.team.AddOP <- ::PlayerTeamData.AddOP;
    foreach (field in ["op","op_leak","op_stop","op_stop_max","enable_regain","sp_stop"])
        p.team[field] <- ::PlayerTeamData[field];
    p.team.op=1000; p.team.slave_ban=0; p.team.slave <- {hit_id=0,type=1-index};
    p.hit_id <- 0; p.hitCount <- 0; p.team.SetDamage_FullRegain <- ::PlayerTeamData.SetDamage_FullRegain_Base;
    p.IsAttack <- ::IsAttack; p.IsDamage <- ::IsDamage;
    p.armor <- 0; p.endure <- 0; p.endureCount <- 0; p.endureMax <- 200;
    p.armorEvent <- null;
    p.force_counter <- false; p.layerSwitch <- true; p.catch_state <- 0; p.graze_state <- 0;
    p.hit_state <- 0; p.hitTarget <- {}; p.baria <- false; p.atkRate <- 1.0;
    p.bariaBackFlag <- 0; p.rx <- 0.0; p.ry <- 0.0; p.rz <- 0.0; p.sx <- 1.0; p.sy <- 1.0;
    p.masterAlpha <- 1.0; p.change_reserve <- false; p.hyouiAura <- null;
    p.alpha <- 1.0;p.red <- 1.0;p.green <- 1.0;p.blue <- 1.0;
    p.team_update <- ::Team_Update_Master;
    p.priority <- 190; p.DrawActorPriority <- function(order){priority=order;};
    p.renderSequence <- ++renderSequence;
    p.ConnectRenderSlot <- function(slot,order){priority=order;this.renderSequence=++renderSequence;};
    p.FitBoxfromSprite <- function(){UpdateBodyBounds(this);};
    // Both reference characters' change_reset closures contain only RETURN.
    p.change_reset <- function(){};
    p.EF_Team_ChangeB <- null; p.Hyoui_Aura <- null;
    p.invin <- 0; p.invinObject <- 0;
    p.guardAction <- ::Guard_Init; p.guardEffect <- null;
    p.PlayerhitAction_Normal=::PlayerhitAction_Normal;
    p.hitAction <- ::PlayerhitAction_Normal;
    p.event_defeat <- null;p.koExp <- false;p.isVisible <- true;
    p.EndSpellCard <- function(){};
    p.Reset_PlayerCommon <- playerFunctions.Reset_PlayerCommon;
    p.option <- [];
    p.Debuff <- originalClasses.Debuff;
    p.SetParent <- function(parent,dx,dy){this.parent <- parent;this.parentX <- dx;this.parentY <- dy;};
    p.SetUpdateFunction <- function(action){this.updateFunction <- action;};
    p.Update_Normal <- function(){UpdateFighter(this,0);};
    p.Stand_Init <- kits[character].stand;
    p.TeamReset_Change_Master <- ::TeamReset_Change_Master;p.Team_Bench_In <- ::Team_Bench_In;
    p.spellcard <- {id=0,active=false,Deactivate=function(){active=false;}};
    p.lastword <- {active=false,Deactivate=function(){active=false;}};
    p.func_winDemo <- kits[character].win;p.Func_Win <- kits[character].win;
    p.func_timeDemo <- kits[character].timeDemo;p.Lose <- kits[character].lose;p.CommonLose <- ::CommonLose;
    p.WinA <- kits[character].WinA;p.WinB <- kits[character].WinB;
    p.demoObject <- [];
    p.func_beginDemo <- kits[character].begin.Func_BeginBattle;
    p.func_beginDemoSkip <- ::CommonBeginBattleSkip;
    p.CommonBegin <- ::CommonBegin;
    p.ReleaseActor <- actorCreation.ReleaseActor;
    p.ReleaseTargetActor <- actorCreation.ReleaseTargetActor;
    foreach(name,value in kits[character].begin)p[name] <- value;
    foreach(name in ["BuffReset","DebuffEnd_Hate","DebuffEnd_Hyper","DebuffEnd_Fear","DebuffEnd_Animal","DebuffEnd_Poison","DamageFinish","DamageKO_Init","IsFree"])
        p[name] <- getroottable()[name];
    foreach(name in ["KnockBackSetValue","DamageHead_Init","DamageBody_Init","DamageBullet_Init","DamageHeadShort_Init",
                     "DamageUpperLight_Init","DamageUpper_Loop","DamageUnderLight_Init","DamageDown_Init",
                     "StandUp_Init","AddSpeed_XY","Recover_Init","Team_FreeChangeAction","DamageWall_Init","DamageWall",
                     "DamageGrab_Common","Atk_Grab_Hit_Update","Grab_Blocked","Grab_Block","ResetSpeed","IsGuard","AjustCenterStop","SetSpeed_Vec","VY_Brake","EndtoFallLoop","EndtoUpLoop","FreeReset","Fall_Init",
                     "Team_Update_Master","Team_Update_Slave","Team_Change_SlaveB","Team_Change_MasterB","Team_Change_Common","Team_Win","Team_Lose"])
        p[name] <- getroottable()[name];
    p.EF_Recover <- null; p.event_getDamage <- null; p.enableKO <- true; p.enableStandUp <- true;
    p.debuff_animal <- {time=0}; p.invinBoss <- 0; p.stanBossCount <- 0; p.stanCount <- 0;
    p.flagState <- 0; p.freeMap <- false; p.collisionFree <- false; p.IsWall <- ::IsWall;p.wall <- 0;
    p.IsGround <- ::IsGround;p.ground <- 0;
    p.Occult_PowerCreatePoint <- objects.Occult_PowerCreatePoint;
    p.Atk_Grab_Hit <- kits[p.who].grab;p.Grab_Actor <- kits[p.who].grabActor;
    p.Atk_Throw <- kits[p.who].throwAction;
    p.Grab_Spark <- ::Grab_Spark;p.Grab_Ofuda <- ::Grab_Ofuda;p.Grab_Smash <- marisaShots.Grab_Smash;
    p.SetCommonFreeObject <- power.spawn;
    p.SetCommonFreeObjectDynamic <- power.spawnDynamic;
    p.ChargeShot_Aura <- objects.ChargeShot_Aura;
    p.WinPlayerName_L <- objects.WinPlayerName_L;p.WinPlayerName_R <- objects.WinPlayerName_R;
    if(character==0)p.BattleWinObject_A <- marisaShots.BattleWinObject_A;
    p.Shot_Charge_Common <- ::Shot_Charge_Common;
    p.Shot_Burrage_Common <- ::Shot_Burrage_Common;
    p.DashFront_Common <- ::DashFront_Common;
    p.VX_Brake <- ::VX_Brake;
    p.SetFreeObject <- function(px,py,dir,action,params,pare=null) {
        // Common pickup/charge closures use the common animation bank even
        // when created through a player's SetFreeObject entry point.
        if(action==objects.Occult_PowerCreatePoint || action==objects.ChargeShot_Aura)
            return power.spawn.call(this,px,py,dir,action,params,pare);
        return playerFree.spawn.call(this,px,py,dir,action,params,pare);
    };
    p.target <- {x=p.x,isActive=true}; p.aimTarget <- p.target;
    p.SlideUp_Common <- ::SlideUp_Common; p.SlideUp <- ::SlideUp;
    p.SlideFall_Common <- ::SlideFall_Common; p.SlideFall <- ::SlideFall;
    p.Vec_Brake <- ::Vec_Brake; p.IsCenter <- ::IsCenter; p.CenterUpdate=::CenterUpdate;
    p.va.LengthXY <- function() {return sqrt(x*x+y*y);};
    p.va.SetLength <- function(length) {
        local current=LengthXY();
        if(current>0.0){local scale=length/current;x*=scale;y*=scale;}
    };
    p.Warp <- function(px,py){x=px; y=py;};
    p.baseGravity <- p.who==1?0.7:0.85; p.baseSlideSpeed <- p.who==1?17.0:19.5; p.flag4 <- null; p.flag5 <- null; p.centerStopCheck <- 0;
    p.disableDash <- 0; p.graze <- 0; p.moveThisTick <- true;
    p.input <- {x=0,y=0,b0=0,b1=0,b2=0,b3=0,b4=0,b5=0,b3r=0}; p.oldMask <- 0; p.queue <- [0,0]; p.shots <- [];
    p.hitStopTime <- 0; p.guardStop <- false; p.hitResult <- 0;p.hitInterval <- 0;
    p.count <- initialActive?config[0]:0; p.flag1 <- null; p.flag2 <- null; p.flag3 <- null;
    p.atk_id <- 0; p.combo_func <- null; p.Rush_AA <- null; p.Rush_Far <- null;
    foreach(name,action in kits[p.who].combo)p[name] <- action;
    // player_check.nut retains hit-confirm and PAT cancel rules unchanged.
    p.Cancel_Check <- ::Cancel_Check;
    p.command <- createInputCommand(p);
    p.cpuState <- null;p.event_motionEnd <- null;
    p.Update_Input <- function(){DispatchFighterInput(this,0);};
    p.invinGrab <- 0; p.shotGuardCount <- 0; p.autoGuardCount <- 0;
    p.Guard <- ::Guard; p.Stand <- kits[p.who].standUpdate; p.MoveFront <- ::MoveFront; p.MoveBack <- ::MoveBack;
    p.GetFront <- ::GetFront; p.EndtoFreeMove=ResumeMovement; p.EndtoStand <- ResumeMovement;
    p.endMotionCallback <- null;
    p.SetEndMotionCallbackFunction <- function(action){endMotionCallback=action;};
    p.subState <- null; p.debuff_hate <- {time=0,object=null}; p.debuff_fear <- {time=0,object=null};
    p.debuff_hyper <- {time=0,object=null}; p.debuff_poison <- {time=0}; p.autoBaria <- 0;
    p.PlaySE <- function(id){::NativeAudioPlay(id);};p.HitReset <- ::HitReset;p.HitTargetReset <- ::HitTargetReset;
    p.lavelClearEvent <- null;
    p.LabelClear=::LabelClear;
    p.Shot_Normal <- ::Shot_Normal; p.Shot_NormalMini <- ::Shot_NormalMini;
    p.Shot_ChargeFire <- null;p.Shot_BarrageFire <- null;p.Shot_Barrage_Fire <- null;
    p.Shot_Barrage <- p.who==1?::Shot_Barrage:marisaShots.Shot_Barrage;
    if(p.who==1)p.Shot_Barrage_Fire=::Shot_Barrage_Fire;
    else p.Shot_BarrageFire=marisaShots.Shot_BarrageFire;
    p.Shot_Front <- ::Shot_Front;p.Shot_NormalV <- ::Shot_NormalV;p.Shot_NormalMiniB <- ::Shot_NormalMiniB;
    foreach(name in ["Shot_Charge","Shot_ChargeSub","Shot_ChargeTrail","Shot_ChargeCore"])
        if(p.who==1)p[name] <- getroottable()[name];
    if(p.who==0)foreach(name in ["Shot_Charge","Shot_ChargeFull","Shot_ChargeFull_Star","Shot_ChargeFire","Shot_ChargeTrail","Shot_ChargeExp","Shot_ChargeFullExp"])
        p[name] <- marisaShots[name];
    p.shot_normal <- ::shot_normal;p.shot_normal_v <- ::shot_normal_v;
    p.Shot_Normal_Trail <- ::Shot_Normal_Trail;p.Shot_NormalMini_Trail <- ::Shot_NormalMini_Trail;
    p.SPShot_B_Blade <- marisaShots.SPShot_B_Blade;p.Vec_Rotate <- ::Vec_Rotate;
    p.SPShot_A <- ::SPShot_A;p.SPShot_A_Exp <- ::SPShot_A_Exp;
    foreach(name in ["NormalShot","NormalShotMini","NormalShotFire","NormalShot_Exp","Shot_Laser","Shot_LaserRoot","Shot_LaserHead","Shot_Bottle","Shot_BottlePart","Shot_Bottle_Star","SPShot_D","SPShot_D_Flash","SPShot_D_Trail","SPShot_D_Fall"])
        p[name] <- marisaShots[name];
    p.Vector3 <- ::BattleVector3;p.vec <- p.Vector3();
    p.GetPoint <- function(i,v){
        local point=(callbackPoints==null?Pose(this)[5]:callbackPoints)[i];
        v.x=x+direction*point[0]; v.y=y+point[1];
    };
    p.setdelegate({_get=::PatternActorField});
    p.callbackFrame <- null;p.callbackPoints <- null;
    p.owner <- p;p.atkOwner <- null;p.actorType <- 1;p.atkRate_Pat <- 1.0;p.flagAttack <- 0;
    p.GetKeyFrameData <- function() {
        local f={},frame=callbackFrame==null?Pose(this)[4]:callbackFrame;
        foreach(i,name in combatFields)f[name] <- frame[i];
        flagAttack=f.flagAttack;return f;
    };
    p.HitState <- ::HitState;p.KnockBackTarget <- ::KnockBackTarget;
    p.SetShot <- function(px,py,dir,action,params,pare=null){
        local player=this;
        if(action==SPShot_A || action==SPShot_D || action==SPShot_D_Flash || action==SPShot_D_Trail || action==SPShot_D_Fall ||
           action==Shot_Laser || action==Shot_LaserRoot || action==Shot_LaserHead || action==Shot_Front || action==Shot_Bottle || action==Shot_Bottle_Star || action==Shot_Charge || action==Shot_Barrage ||
           (who==1 && action==Shot_ChargeSub) || (who==0 && (action==Shot_ChargeFull || action==Shot_ChargeFull_Star || action==Shot_ChargeExp || action==Shot_ChargeFullExp))) {
            params.pare <- pare;
            return SpawnSkill([px,py,dir,action,params],player,shotSpeed,trailHost,
                function(s){projectiles.append({s=s,owner=player,who=player.who,born=tick,id=nextId++,order=::NewBattleObjectOrder(),skill=true});});
        }
        return SpawnNormal([px,py,dir,action,params],shotSpeed,target,player,trailHost,
            function(s){projectiles.append({s=s,owner=player,who=player.who,born=tick,id=nextId++,order=::NewBattleObjectOrder(),skill=false});});
    };
    kits[p.who].stand.call(p,null);
    p.raw=config[0]==0?0:index==0?60000:63900;
    p.key=config[0]==0?0:index==0?8:7;
    return p;
}
actors.append(CreateSide(0)); actors.append(CreateSide(1));
actors[0].opponent=actors[1]; actors[1].opponent=actors[0];
foreach(side,p in actors) {
    local bench=CreateSide(side,1-p.who);
    bench.team=p.team; bench.input=p.input; bench.queue=p.queue;
    bench.command=p.command;
    bench.isActive=false; bench.opponent=p.opponent;
    bench.Team_Bench_In();
    p.team.slave=bench;
    p.team.master_name <- ::character_name[p.type];
    p.team.slave_name <- ::character_name[bench.type];
    p.team.Change <- ::PlayerTeamData.Change;
    p.team.change_count <- 0;
    p.team.index <- side;p.team.start_x <- p.x;p.team.start_y <- p.y;p.team.slave_sub <- null;
    p.team.life_limit <- 0;p.team.spell_active <- false;p.team.spell_time <- 0;p.team.spell_use_count <- 0;
    p.team.clearBackGroundCount <- 0;p.team.ResetRound <- ::PlayerTeamData.ResetRound;
}
local bodyMotion={team=[actors[0].team,actors[1].team],slow_count=0,time_stop_count=0,
                 corner_left=40,corner_right=1240,corner_bottom=670.0,
                 corner_left_actor=-1,corner_right_actor=-1};
foreach(p in actors) {
    p.target.team <- p.opponent.team; p.team.target <- p.target;
    p.team.slave.target.team <- p.opponent.team;
}

// Load the stage's original camera closures into their own script environment.
local camera=dofile("/camera_host.nut")();
local view=camera.camera2d,view3d=camera.camera3d;
foreach (p in actors) {
    p.autoCamera <- true;
    camera.AddTarget(p);
}
camera.UpdateTarget();
view.x=camera.target_x;
view.y=camera.target_y;
camera.UpdateBattleCamera.call(view,camera);
local updateGauge=dofile("/gauge_host.nut")(actors,tick);
local recoveryEffects=dofile("/recovery_effect.nut")();
foreach(p in actors) {recoveryEffects.attach(p); recoveryEffects.attach(p.team.slave);}
::RecoveryActorSnapshot <- recoveryEffects.actors;
::FighterLayerSnapshot <- function(){return format("%d,%d",actors[0].layerSwitch?1:0,actors[1].layerSwitch?1:0);};
foreach(name in ["EF_HitSmashA","EF_HitSmashB","EF_HitSmashC","EF_HitSmashUpper",
                 "EF_HitSmashFront","EF_HitSmashUnder"])
    ::actor.effect_class[name] <- null;
local screenFade=entry!=null && "fade"in entry?entry.fade:dofile("/screen_fade.nut")();
::graphics.ShowActor(true);
// This calibrated VS adapter emits its own committed camera bounds. A new
// world replaces the previous native scene's camera bindings and constants.
if("NativeEffectCamera"in getroottable())::NativeEffectCamera.Reset();
::manbow.Actor2DProcGroup <- function(){return [];};
::PlaySE <- actors[0].PlaySE;
local hitEffects=[],hitCreated=0,hitUnsupported=0;
::NativeBattleEffectCreate <- function(id,pos,args,slot,order,flags) {
    if(id>=1000 && id<=1005) {
        if(args!=null || order!=200 || flags!=4096)throw "unsupported direct hit parameters";
        hitEffects.append(EffectHit.Create(id,pos.x,pos.y,pos.z));++hitCreated;
    } else ++hitUnsupported;
};
if(!("NativeMenuEffects"in getroottable())) {
    ::effect <- {Create=function(id,pos,args,slot,order,flags) {
        return ::NativeBattleEffectCreate(id,pos,args,slot,order,flags);
    }};
}
::DirectHitStats <- function(){return format("%d,%d",hitCreated,hitUnsupported);};
::DirectHitSnapshot <- function() {
    local text="[";
    foreach(i,o in hitEffects){if(i)text+=",";text+=EffectHit.Snapshot(o);}
    local embedded=recoveryEffects.embeddedBatches();
    if(embedded.len())text+=(hitEffects.len()?",":"")+embedded;
    return text+"]";
};
loadfile("/d51de161.bin").call(::battle);
::battle.GuardCrash_Check=::battle.GuardCrash_Check_VS;
::battle.PlaySE <- ::PlaySE;
local roundHost=dofile("/round_host.nut")(actors,tick),lastSprites="";
if("NativeAudioHost"in getroottable() && NativeReplayHost.Readable("audio-files.nut")) {
    if(!("NativeAudioInitialized"in getroottable()))dofile("/audio_host.nut");
    ::sound.LoadSE("data/se/reimu.csv");::sound.LoadSE("data/se/marisa.csv");
    ::PlaySE=actors[0].PlaySE;::battle.PlaySE=::PlaySE;::sound.PlaySE=::PlaySE;
}
::battle.group_player <- {Clear=function(mask){
    if(mask!=~15)throw "unimplemented player group clear mask";
    projectiles.clear();lastSprites="";playerFree.clear();power.clear();trailHost.clear();
}};
::battle.group_effect <- {Clear=function(mask){
    if(mask!=-1)throw "unimplemented effect group clear mask";
    recoveryEffects.clear();
}};
::NativeClearBattleWorld <- function() {
    projectiles.clear();lastSprites="";playerFree.clear();power.clear();trailHost.clear();
    recoveryEffects.clear();hitEffects.clear();battleScene.task.clear();
    ::NativeReplayEffects.Reset();
    foreach(p in actors){p.isActive=false;p.team.master.isActive=false;p.team.slave.isActive=false;}
    if("NativeAudioInitialized"in getroottable()){::sound.CacheSE(true);::sound.ResetSE();}
};

function AdvancePose(p) {
    local motion=patterns[p.who][p.motion], take=motion[p.keyTake];
    p.raw+=100;
    local phase=p.raw;
    if(take[0]) phase%=take[2];
    if(!take[0] && phase>=take[2]) {
        local old=p.keyTake, action=p.keyAction;
        if(typeof action=="function") {
            local before=p.motion,raw=p.raw;
            action.call(p);
            if(p.motion!=before || p.keyTake!=old || p.raw!=raw)return;
        }
        if(old+1<motion.len()) {
            // GetKeyFrameData remains bound to the leaving key while its
            // transition callback executes, although SetMotion exposes the next take.
            local oldPose=Pose(p);p.callbackFrame=oldPose[4];p.callbackPoints <- oldPose[5];
            p.SetMotion(p.motion,old+1);
            if(typeof action=="array" && old<action.len() && action[old]) action[old].call(p);
            p.callbackFrame=null;p.callbackPoints=null;
        }
        else {
            if(typeof action=="array" && old<action.len() && action[old]) {
                local before=p.motion,raw=p.raw;
                action[old].call(p);
                if(p.motion!=before || p.keyTake!=old || p.raw!=raw)return;
            }
            if(p.endMotionCallback) {
                local finish=p.endMotionCallback;p.endMotionCallback=null;finish.call(p);
            } else p.EndtoFreeMove();
        }
        return;
    }
    foreach(i,k in take[1]) if(phase<k[0]) {p.key=i; break;}
}
local buttonFields=["b0","b1","b2","b3","b4","b5"];
function SampleFighterInput(p,mask) {
    local horizontal=((mask&2)?1:0)-((mask&1)?1:0);
    p.input.x=horizontal==0?0:((p.input.x*horizontal>0)?p.input.x+horizontal:horizontal);
    local vertical=(mask&4)?-1:((mask&8)?1:0);
    p.input.y=vertical==0?0:((p.input.y*vertical>0)?p.input.y+vertical:vertical);
    p.input.b3r=(mask&128)?0:p.input.b3;
    foreach(i,name in buttonFields) p.input[name]=(mask&(16<<i))?p.input[name]+1:0;
    p.command.edges=mask & ~p.oldMask & 0x3f0;
    local action=p.queue.remove(0);
    p.queue.append(mask & ~p.oldMask & 0xbc); p.oldMask=mask;
    return action;
}
// Native474570 walks the last15 samples oldest first for N6N6/N4N4. A
// mismatching button edge resets the direction sequence; neutral gaps do not.
function MatchDirectionalDash(c,direction) {
    local part=0;
    for(local i=0;i<15;++i) {
        local word=c.directionHistory[(c.directionCursor+i)%15];
        if((word&15)==((part&1)?direction:0)) {if(++part==4)return true;}
        else if(word&0x3f0)part=0;
    }
    return false;
}
function UpdateCommandHistory(c,device,direction) {
    c.directionHistory[c.directionCursor]=c.edges | (device.x<0?1:device.x>0?2:0) | (device.y<0?4:device.y>0?8:0);
    c.directionCursor=(c.directionCursor+1)%15;
    c.dashFront=MatchDirectionalDash(c,direction>0?2:1);
    c.dashBack=MatchDirectionalDash(c,direction>0?1:2);
    c.bbbCount-=c.bbbHistory[c.bbbCursor];
    local edge=c.edges==32?1:0;
    c.bbbHistory[c.bbbCursor]=edge;c.bbbCount+=edge;c.bbbCursor=(c.bbbCursor+1)%20;
}
function DispatchFighterInput(p,action) {
    if(::battle.state!=8)return;
    if(p.command.rsv_k1>0 && p.centerStop*p.centerStop<=1 && p.motion==40 &&
       p.command.rsv_y==0 && p.command.rsv_x*p.direction>0 && p.Cancel_Check(30) && p.keyTake>=2) {
        p.Atk_HighDash_Init(null);p.command.ResetReserve();return;
    }
    if(p.team.mp>=200 && p.input.b1>=12 && p.input.b1<=20 &&
       (p.Cancel_Check(40,200,0,true) || (p.motion>=2000 && p.motion<=2019))) {
        local init=p.centerStop*p.centerStop<=1?p.Shot_Charge_Init:p.Shot_Charge_Air_Init;
        init.call(p,{kx=p.input.x,ky=p.input.y});p.command.ResetReserve();return;
    }
    // Input_CommonAttack PC87..302: ordinary B reserve precedes A combos.
    if(p.command.rsv_k1 && p.team.mp>0 && ((p.flagState&1024) || p.Cancel_Check(45,200,0,false))) {
        local air=p.centerStop*p.centerStop>1,init=null;
        if(p.cancelLV<=45 && p.command.rsv_y==0 && p.command.rsv_x*p.direction>0)
            init=air?p.Shot_Front_Air_Init:p.Shot_Front_Init;
        else if(p.cancelLV<=40) {
            if(p.command.rsv_y>0)init=air?p.Shot_Normal_Under_Air_Init:p.Shot_Normal_Under_Init;
            else if(p.command.rsv_y<0)init=air?p.Shot_Normal_Upper_Air_Init:p.Shot_Normal_Upper_Init;
            else init=air?p.Shot_Normal_Air_Init:p.Shot_Normal_Init;
        }
        if(init){init.call(p,null);p.command.ResetReserve();return;}
    }
    if(p.command.rsv_k1>0 && p.command.bbbCount>=3 && p.Cancel_Check(50,200,0,true) && p.motion>=2000 && p.motion<=2019) {
        p.Shot_Burrage_Init({kx=p.input.x,ky=p.input.y});p.command.ResetReserve();return;
    }
    local attack=p.command.rsv_k0>0;
    if(attack && p.centerStop*p.centerStop<=1 && p.motion==40 && p.Cancel_Check(30) &&
       p.keyTake>=2 && p.command.rsv_x*p.direction>0) {
        p.Atk_LowDash_Init(null);p.command.ResetReserve();return;
    }
    if(attack && p.combo_func && (p.flagState&512)) {
        if(p.combo_func()) {p.command.ResetReserve();attack=false;}
    }
    if(attack && p.centerStop*p.centerStop>=4) {
        local init=null;
        if(p.Cancel_Check(30)) {
            if(p.command.rsv_y>0)init=p.Atk_HighUnder_Air_Init;
            else if(p.command.rsv_y<0)init=p.Atk_HighUpper_Air_Init;
            else if(p.command.rsv_x*p.direction>0)init=p.Atk_HighFront_Air_Init;
        }
        if(init==null && p.Cancel_Check(20))init=p.Atk_Mid_Air_Init;
        if(init){init.call(p,null);p.command.ResetReserve();attack=false;}
    }
    if(p.motion==0 || p.motion==1 || p.motion==2) {
        if(action&4) kits[p.who].up.call(p,null);
        else if(action&8) kits[p.who].down.call(p,null);
        else if(action&0x80) {
            if(p.team.op_stop<=0 && p.team.slave_ban==0) {
                local init=p==p.team.master ? ::Team_Change_Slave : ::Team_Change_Master;
                init.call(p,null);
            }
        } else if(attack) {
            p.command.ResetReserve();
            if(p.input.x*p.direction>0 && p.input.y==0 && p.centerStop*p.centerStop<=1 &&
               p.opponent.centerStop*p.opponent.centerStop<=1 && abs(p.opponent.x-p.x)<=90 &&
               p.opponent.invinGrab==0 && !(p.opponent.flagState&8192) && !p.opponent.IsDamage()) {
                p.target=p.opponent;::Atk_Grab_Init.call(p,null);
            } else {
                local range=p.who==1 ? 70 : 100;
                local close=p.input.x*p.direction<0 || abs(p.target.x-p.x)<range;
                if(close && p.va.x*p.direction<=0) p.SetSpeed_XY(0.0,p.va.y);
                local init=close ? kits[p.who].close : kits[p.who].far;
                init.call(p,null);
            }
        }
    }
    // InputMove PC41..106: the native command result is sampled after the
    // previous update, so its direction sequence dispatches on this tick.
    if(p.disableDash==0 && p.cancelLV<=1 && p.centerStop*p.centerStop<=1 && p.command.dashFront && p.motion!=40) {
        p.DashFront_Init(null);return;
    }
    // InputMove PC138..194 dispatches N4N4 after the forward-dash branch.
    if(p.disableDash==0 && p.cancelLV<=1 && p.centerStop*p.centerStop<=1 && p.command.dashBack && p.motion!=41) {
        p.DashBack_Init(null);return;
    }
    // InputMove's ordinary movement gate (PC 462..582) also applies to free
    // falling/rising poses near the center line, before their animation ends.
    if(patterns[p.who][p.motion][p.keyTake][3]<=0 && p.centerStop*p.centerStop<=1) {
        if(p.input.y<=-3) kits[p.who].up.call(p,null);
        else if(p.input.y>=3) kits[p.who].down.call(p,null);
        else if(p.input.x!=0) {
            local forward=p.input.x*p.direction>0;
            local label=forward ? p.MoveFront : p.MoveBack;
            if(p.stateLabel!=label) {
                local init=forward ? kits[p.who].front : kits[p.who].back;
                init.call(p,null);
            }
        }
    }
}
function UpdateFighter(p,action,sampleInput=true) {
    p.alpha=p.masterAlpha;
    if(sampleInput) {
        if(p.disableDash>0) --p.disableDash;
        if(p.autoGuardCount>0)--p.autoGuardCount;
        local teamUpdate=p.who==p.master ? ::Team_Update_Master : ::Team_Update_Slave;
        teamUpdate.call(p.team);
    }
    p.moveThisTick=true;
    // The script tick stays frozen on the last stop frame, but OnMove must
    // observe the decremented timer and restore its public velocity then.
    if(p.hitStopTime>0) {--p.hitStopTime;p.moveThisTick=false;return;}
    if(p.damageStopTime>0 && (p.guardStop || !p.IsDamage())) {--p.damageStopTime;p.moveThisTick=false;return;}
    local countEnabled=p.damageStopTime<=0;
    if(p.damageStopTime>0) --p.damageStopTime;
    else {
        if(p.recover>0) --p.recover;
        if(p.graze>0) --p.graze;
    }
    p.centerStopCheck=p.y<=>p.centerY;
    p.wall=p.IsWall(0);
    p.ground=p.IsGround(p.vy);
    // MainLoop PC79..133 transfers a fractional knockback to the melee
    // attacker when its victim reaches a wall, before the victim brakes.
    // MainLoopFirst still skips this pass on the last damage-stop update.
    // Clearing the flag before its animation callback loses wall recoil.
    if(countEnabled && !p.freeMap && p.wall && p.hitStopTime<=0 && p.damageStopTime<=0 &&
       p.hitBackFlag>0.0 && p.hitBackFlag<1.0) {
        local source=p.damageTarget;
        if(source && source.owner && source.owner.actorType==1 &&
           abs(source.owner.vf.x)<abs(p.va.x*p.hitBackFlag))
            source.owner.vf.x=-p.va.x*p.hitBackFlag;
        p.hitBackFlag=0;
    }
    p.ConvertTotalSpeed();
    if(p==p.team.current)DispatchFighterInput(p,action);
    if(countEnabled) {
        ++p.count;
        if(p==p.team.current && p.team.combo_reset_count>0 && actors[0].team.time_stop_count==0 && actors[1].team.time_stop_count==0) {
            if(--p.team.combo_reset_count==0 && !p.IsDamage())p.team.ResetCombo();
        }
    }
    // MainLoopCount skips automatic centering only for PAT flag 0x01000000.
    if(!(Pose(p)[6]&0x01000000)) p.CenterUpdate(p.IsDamage() || p.IsGuard()?0.5:p.baseGravity,p.baseSlideSpeed);
    if(p.stateLabel) p.stateLabel();
    AdvancePose(p);
    ::NativeReplayEffects.Update(p.patVisualId,p.key);
}
function Overlaps(a,x,y,dir,b,bx,by,bdir,sx=1.0,sy=1.0,rz=0.0) {
    if(rz!=0.0)return ::CollisionContactRotated(a,x,y,dir,b,bx,by,bdir,sx,sy,rz);
    return ::CollisionContact(a,x,y,dir,b,bx,by,bdir,sx,sy);
}

function Impact(p,target,frame,type,dir,source,point) {
    local f={};
    foreach(i,k in combatFields) f[k] <- frame[i];
    local hitOwner=source.rawin("hitOwner") && source.hitOwner ? source.hitOwner : source;
    local attack={owner=p,team=p.team,atkOwner=p,hitOwner=hitOwner,actorType=type,atkRate_Pat=1.0,
        x=source.x,y=source.y,direction=dir,attack_state=(f.flagAttack&16)?4:type,temp_frame_data=f,
        temp_atk_data={direction=dir,atk_id=source.atk_id},hitStopTime=0,SetEffect=p.SetEffect,effect_class=p.effect_class};
    attack.setdelegate(f);
    target.guard_state <- target.input.x*dir>0 && (target.motion<=2 || target.motion==9 ||
        target.motion==120 || target.motion==121) ? 1 : 0;
    target.temp_frame_data <- {flagState=target.flagState};
    target.temp_atk_data <- {direction=target.direction};
    target.guardStop=target.guard_state!=0;
    ::battle.HitPlayer(attack,target,point);
    return source.hitStopTime;
}
function UpdateBodyBounds(p) {
    local bodies=Pose(p)[1];
    p.left <- p.x; p.right <- p.x; p.top <- p.y; p.bottom <- p.y;
    foreach(i,r in bodies) {
        local x=p.x+p.direction*r[2], y=p.y+r[3];
        if(i==0) {p.left=x-r[0]; p.right=x+r[0]; p.top=y-r[1]; p.bottom=y+r[1];}
        else {
            p.left=min(p.left,x-r[0]); p.right=max(p.right,x+r[0]);
            p.top=min(p.top,y-r[1]); p.bottom=max(p.bottom,y+r[1]);
        }
    }
}
function AdvanceBattleWorld(left,right,fps) {
    ++tick;
    local stopped=roundHost.beginFrame(tick),sprites=lastSprites;
    camera.UpdateTarget();
    camera.UpdateBattleCamera.call(view,camera);
    camera.UpdateCamera3D.call(view3d,camera);
    if(!stopped) {
    playerFree.beginFrame();
    power.beginFrame();
    trailHost.advance();
    foreach(p in actors) {
        // Team_Change_Common can replace target with an actual fighter. Keep
        // the pre-update aiming snapshot separate from that native reference.
        p.target=(p.motion>=1800 && p.motion<=1802) || p.motion==300 || p.motion==301 || p.motion==312?p.opponent:p.aimTarget;
        p.aimTarget.isActive=p.opponent.isActive;
        p.aimTarget.x=p.opponent.x;
        p.aimTarget.y <- p.opponent.y;
        p.aimTarget.centerStop <- p.opponent.centerStop;
    }
    // Input is sampled for both teams before either player's update. Grab
    // break checks must see the opponent's current b0 edge, not last tick's.
    local actions=[SampleFighterInput(actors[0],left),SampleFighterInput(actors[1],right)];
    // Retail PlayerTeamData.Update runs input/Combo.Update before fighters.
    // A combo reset during this actor pass must affect the gauge next tick.
    updateGauge.updateTeams();
    for(local i=0;i<2;++i) {
        local old=actors[i];
        // Persistent masters retain their group update while the slave fights.
        // Their counters and stop timers must survive a forced return intact.
        if(old==old.team.slave) {
            local bench=old.team.master;bench.flagState=Pose(bench)[6];
            UpdateFighter(bench,0,false);
        }
        UpdateFighter(old,actions[i]);
        if(old.team.current!=old) {
            local active=old.team.current;
            old.isActive=false; active.isActive=true;
            active.oldMask=old.oldMask;
            actors[i]=active;
            actors[0].opponent=actors[1]; actors[1].opponent=actors[0];
            // The persistent master precedes the slave in the update pass.
            // A newly selected slave still has its turn; returning to the
            // master preserves the pose set by the change initializer this tick.
            active.moveThisTick=true;
            if(active==active.team.slave)UpdateFighter(active,0,false);
        } else if(old==old.team.master) {
            local bench=old.team.slave;bench.flagState=Pose(bench)[6];
            UpdateFighter(bench,0,false);
        }
    }
    playerFree.advance();
    foreach(item in projectiles) {
        power.advanceBefore(item.order);
        local s=item.s;item.moveThisTick <- false;
        if(item.born==tick)continue;
        if(s.stop){--s.stop;s.hitStopTime=s.stop;continue;}
        item.moveThisTick=true;
        if(s.stateLabel)s.stateLabel();
        if(item.skill && !s.released){AdvancePose(s);s.take=s.keyTake;}
        else if(!s.released) {
            s.rz+=s.rotationStep;s.raw+=100;
            local take=patterns[item.who][s.motion][s.take];
            local phase=take[0]?s.raw%take[2]:s.raw;
            foreach(i,key in take[1])if(phase<key[0]){s.key=i;break;}
        }
    }
    power.advanceBefore(0x7fffffff);
    recoveryEffects.advance();
    foreach(p in actors) UpdateBodyBounds(p);
    ::battle.OnMove.call(bodyMotion);
    foreach(p in actors) {
        if(p.moveThisTick) {p.x+=p.vx; p.y+=p.vy;}
        p.flagState=Pose(p)[6];
        if(::battle.enable_contact_test)::CalcContactTestHit.call(p);
    }
    playerFree.syncParents();
    // Collision uses the hurt poses after this update's animation advance,
    // before any hit reaction replaces a target's public motion/take.
    local contactPoses=[];
    foreach(p in actors)contactPoses.append([p.direction,Pose(p)[2]]);
    foreach(i,p in actors) {
        local key=Pose(p), t=p.opponent, point=null, targetKey=1<<t.team.index;
        // A forced slave return keeps this attack's hit on the same team.
        if(::battle.enable_contact_test && !p.hitTarget.rawin(targetKey) && (key[4][24]&16) && (t.hit_state&4) && key[3].len() &&
           (point=Overlaps(key[3],p.x,p.y,p.direction,Pose(t)[2],t.x,t.y,t.direction))) {
            p.hitTarget[targetKey] <- 0;p.target=t;
            p.hitStopTime=Impact(p,t,key[4],1,p.direction,p,point);
        }
        else if(::battle.enable_contact_test && !p.hitTarget.rawin(targetKey) && !(key[4][24]&16) && (t.hit_state&1)==1 && key[3].len() && (point=Overlaps(key[3],p.x,p.y,p.direction,Pose(t)[2],t.x,t.y,t.direction))) {
            p.hitTarget[targetKey] <- 0;
            p.hitStopTime=Impact(p,t,key[4],1,p.direction,p,point);
        }
    }
    local live=[];sprites="";
    foreach(item in projectiles) {
        local s=item.s, owner=item.owner, t=owner.opponent;
        local hurt=contactPoses[owner==actors[0]?1:0];
        if(item.skill && s.parent){s.x=s.parent.x+s.parentX;s.y=s.parent.y+s.parentY;}
        else if(item.moveThisTick){s.x+=s.vx;s.y+=s.vy;}
        if(s.released) continue;
        local key=Pose(s),point=null;
        local hitOwner=item.skill && s.hitOwner?s.hitOwner:s;
        if(::battle.enable_contact_test && s.callbackGroup!=0 && !hitOwner.hitTarget.len() && (t.hit_state&2)==2 &&
           (point=Overlaps(key[3],s.x,s.y,s.direction,hurt[1],t.x,t.y,hurt[0],s.collisionX,s.collisionY,item.skill?s.collisionRz:0.0))) {
            hitOwner.hitTarget[1] <- true;
            s.hitStopTime <- 0;
            s.stop=Impact(owner,t,key[4],2,s.direction,s,point);
        }
        live.append(item);
        sprites+=format(";%.9g,%.9g,%d,%.9g,%.9g,%.9g,%d,%.9g,%.9g,%d,%d,%d,%d",
            s.x,s.y,s.take,s.direction,s.sx,s.rz,item.id,s.vx,s.vy,s.hitCount,s.hitResult,s.stop,owner==actors[0]?0:1);
        sprites+=format(",%d,%d,%d,%d,%.9g,%.9g,%.9g,%.9g,%.9g",item.who,s.motion,s.key,s.raw,s.sy,s.red,s.green,s.blue,s.alpha);
    }
    trailHost.syncParents();
    playerFree.move();
    power.move();
    projectiles=live;
    trailHost.advancePoints();
    recoveryEffects.advancePoints();
    foreach(p in patFighters)::NativeReplayEffects.Commit(p.patVisualId,p.x,p.y,p.direction,p.isActive);
    // The session's NativeMenuEffects owns the shared PAT6 worker pass.
    foreach(o in hitEffects)EffectHit.Emit(o);
    for(local i=0;i<hitEffects.len();) {if(EffectHit.UpdateParticles(hitEffects[i]))++i;else hitEffects.remove(i);}
        lastSprites=sprites;
    } else {
        // UpdateMain masks group_player, but group_effect still has its own
        // update pass during global time stop (retail PC150..153).
        recoveryEffects.advance();
        updateGauge.updateTeams();
    }
    roundHost.afterCollision(tick);
    recoveryEffects.advanceRoundPoints();
    updateGauge.update(tick,fps);
    roundHost.endFrame();
}
function BattleRenderPacket() {
    local gauge=updateGauge.packet();
    local fontChannel="";
    if("FontRenderPacket" in getroottable()) {
        local text=::FontRenderPacket();if(text!="[]")fontChannel="|"+text;
    }
    local result=format("%d,%.9g,%.9g,%.9g,%.9g,%.9g",tick,view.left,view.top,camera.zoom,camera.target_x,camera.target_y);
    result+=format(",%.9g,%.9g,%.9g,%.9g",view3d.eye_x,view3d.eye_y,view3d.eye_z,view3d.fov);
    result+=format(",%.9g,%.9g",view.right,view.bottom);
    result+=format(",%.9g,%.9g",view.offset_x,view.offset_y);
    foreach(p in actors) result+=format(";%.9g,%.9g,%.9g,%.9g,%.9g,%d,%d,%d,%d,%d,%d,%d,%d,%d",
        p.x,p.y,p.vx,p.vy,p.direction,p.who,p.motion,p.keyTake,p.key,p.raw,p.team.life,p.team.mp,
        p.hitStopTime,p.damageStopTime);
    local first=actors[0].priority<actors[1].priority || (actors[0].priority==actors[1].priority && actors[0].renderSequence<actors[1].renderSequence);
    return result+lastSprites+"|"+gauge+"|"+power.sprites()+"|"+trailHost.snapshots()+"|"+trailHost.effects()+"|"+trailHost.particles()+"|"+recoveryEffects.particles()+"|"+recoveryEffects.rings()+"|"+recoveryEffects.sprites()+"|"+recoveryEffects.changeParticles()+"|"+recoveryEffects.auraParticles()+"|"+recoveryEffects.changeBatches()+"|"+recoveryEffects.guardSprites()+"|"+(first?"1,2":"2,1")+"|"+DirectHitSnapshot()+"|"+recoveryEffects.feedbackSprites()+"|"+recoveryEffects.stunBatches()+"|"+playerFree.sprites()+"|"+format("%.9g,%.9g",actors[0].alpha,actors[1].alpha)+"|"+trailHost.shotTrails()+"|"+recoveryEffects.dashRings()+"|"+recoveryEffects.dashLines()+"|"+screenFade.packet()+fontChannel;
}
// Read-only view for the native C++ state boundary. References are consumed
// synchronously and copied into the caller's typed snapshot before the next tick.
function ReadBattleState() {
    local live=[];
    foreach(item in projectiles)live.append([item.order,item.s]);
    foreach(o in playerFree.actors())if(!o.released)live.append([o.order,o]);
    foreach(o in power.actors())if(!o.released)live.append([o.order,o]);
    foreach(o in trailHost.live)if(!o.released)live.append([o.order,o]);
    live.sort(function(a,b){return a[0]<=>b[0];});
    local objects=[];
    foreach(item in live) {
        local o=item[1];
        objects.append({order=item[0],state=o,hit=[
            ("hitCount" in o)?o.hitCount:null,
            ("hitResult" in o)?o.hitResult:null,
            ("hitStopTime" in o)?o.hitStopTime:null]});
    }
    return {tick=tick,round=battleScene,fighters=actors,objects=objects};
}

if(config[0]==0)roundHost.begin();
return {scene=::battle,step=AdvanceBattleWorld,packet=BattleRenderPacket,read=ReadBattleState,
        clear=NativeClearBattleWorld,fade=screenFade,count=tick};
};
