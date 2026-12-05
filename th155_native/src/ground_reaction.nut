// Grounded, nonlethal reactions used by the verified local battle scenarios.
function GroundReaction(x0, y0, life, regain, motions) {
    local team = {
        life=life, life_max=9999, regain_life=regain,
        damage_life=0, combo_count=0, combo_damage=0, damage_scale=1.0,
        counter_scale=1.0, base_scale=1.0, kaiki_scale=1.0, shield_life=0, slave_ban=false,
        GetGutsRate=::PlayerTeamData.GetGutsRate, SetDamage=::PlayerTeamData.SetDamageBase,
        SetComboDamage=::PlayerTeamData.SetComboDamage, SetDamageScale=::PlayerTeamData.SetDamageScale,
        combo={Activate=function(){}, Deactivate=function(){}}, current=null, master=null,
        AddSP=function(value){}, combo_stun=0, combo_reset_count=0, combo_change=0,
        combo_break=false, combo_wall=0, combo_ground=0, combo_hit_id=0,
        target={team={sp_rate=1.0,master={hit_id=0},slave={hit_id=0}}}
    };
    local p = {
        x=x0, y=y0, direction=-1.0,
        centerY=y0, centerStop=1, team=team, hitBackFlag=0,
        damageTarget=null, minRate=1.0, forceKnock=0, dashCount=0, slideCount=0, airSlide=false,
        SetRecoverFrame=::SetRecoverFrame, GetDamageReset=function(){},
        PlayerhitAction_Normal=function(t) {
            if(!(t.atkType==1 || t.atkType==2 || t.atkType==17) ||
               !(t.atkRank==0 || t.atkRank==1)) throw "unexpected damage family";
            ::KnockBackSetValue.call(this,t);
            local init=t.atkType==17 ? ::DamageHeadShort_Init :
                t.atkType==1 ? ::DamageHead_Init : ::DamageBody_Init;
            init.call(this,t);
        },
        motion=0, keyTake=0, raw=0, key=0, defRate=1.0, pEvent_getDamage=null,
        vx=0.0, vy=0.0, va={x=0.0,y=0.0}, vf={x=0.0,y=0.0}, vfBaria={x=0.0,y=0.0},
        vx_slow=false, damageStopTime=0, recover=0, func=null, stateLabel=null, keyAction=null,
        LabelClear=function(){func=null; stateLabel=null; keyAction=null;},
        SetMotion=function(m,t){motion=m; keyTake=t; raw=0; key=0;},
        EndtoFreeMove=function(){SetMotion(0,0); stateLabel=null; hitBackFlag=0.0; ::PlayerTeamData.ResetCombo.call(team);},
        SetSpeed_XY=::SetSpeed_XY, ConvertTotalSpeed=::ConvertTotalSpeed,
        Damage=::Damage, VX_Brake=::VX_Brake,
        CenterUpdate=function(acc,limit){if(y!=centerY || vy!=0) throw "noncentral reaction";}
    };
    team.current = team.master = p;
    local attacker={
        owner={atkRate=1.0}, atkRate_Pat=1.0, target=p, atkOwner=null, HitState=::HitState,
        team={AddSP=function(value){}}, actorType=0, flagAttack=0, frame=null, GetKeyFrameData=function(){return frame;}
    };
    return {
        player=p,
        advance=function() {
            if (p.damageStopTime>0) --p.damageStopTime;
            if (p.stateLabel) p.stateLabel();
            p.x+=p.vx; p.y+=p.vy;
            if (p.motion in motions) {
                p.raw+=100;
                local clip=motions[p.motion][p.keyTake], total=0;
                local phase=clip.loop ? p.raw%clip.length : p.raw;
                foreach (j,duration in clip.spans) {
                    total+=duration*100;
                    if(phase<total) {p.key=j; break;}
                }
                if(!clip.loop && phase>=clip.length) p.keyAction();
            }
        },
        contact=function(actorType,values,incoming=-1.0,sourceTeam=null) {
            if(sourceTeam) attacker.team=sourceTeam;
            attacker.actorType=actorType;
            local names=["damagePoint","hitStopE","hitStopP","guardStopE","guardStopP","firstRate",
                "comboRate","addKnock","addStan","bariaBreak","guardDamage","guardLost","addSP","recover",
                "minRate","stopVecX","stopVecY","hitSE","hitVecX","hitVecY","grazeKnock","atkType",
                "atkRank","hitEffect","flagAttack"];
            attacker.frame={};
            foreach (i,name in names) attacker.frame[name] <- values[i];
            attacker.flagAttack=attacker.frame.flagAttack;
            ::KnockBackTarget.call(attacker,incoming);
        }
    };
}
