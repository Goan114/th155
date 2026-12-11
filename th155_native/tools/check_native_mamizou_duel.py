"""Cold VS PLAYER: actual keyboard + pad inputs; observers only copy primitive state."""
import argparse,atexit,json,re,shutil,struct,subprocess,threading,time
from pathlib import Path
from check_native_story_flow import ROOT,sha,write
from native_practice_support import make_inputs,JSON_SERIALIZER
from native_replay_workspace import Lease
from native_ui_replay_fixture import fresh_output

OBSERVER=r'''
::DuelProbe <- {frame=0,last="",chosen=null,watched=[],seen={},portraits=0,kasen_object=null,nitori_object=null};
local resourceFile=dofile;
::dofile=function(path,environment=null){local value=environment==null?resourceFile.call(this,path):resourceFile.call(this,path,environment);
 if(path.find("/result-portrait-")==0){++DuelProbe.portraits;print("DUEL_PORTRAIT "+json({frame=DuelProbe.frame,path=path})+"\n");}
 return value;};
local advance=AdvanceLocalBattle,serialize=FontRenderPacket;
::FontRenderPacket=function(){return GPU_MODE && DuelProbe.frame%120==0?serialize():"[]";};
::AdvanceLocalBattle=function(l,r,f){Now+=16;++DuelProbe.frame;local packet=advance(l,r,f),top=loop.GetCurrentScene();
 local scene=top==vs?"battle":"other";
 foreach(name,tag in {title="title",character_select="select",pause="pause"})if(name in menu && top==menu[name])scene=tag;
 local row=null,event={frame=DuelProbe.frame,scene=scene},feedback=null;
 if(scene=="battle" && "team"in battle && battle.team.len()==2){local a=battle.team[0].master,targets=[];
  if("alien"in a)foreach(object in a.alien)if(object){local id=NativeActorHost.Snapshot(object).id;
   if(!(id in DuelProbe.seen)){DuelProbe.seen[id] <- true;
    DuelProbe.watched.append({id=id,kind=object.motion==2505?"A":object.motion==2506?"B":"C",object=object.weakref()});}}
  foreach(entry in DuelProbe.watched){local object=entry.object;
   if(object){local native=NativeActorHost.Snapshot(object);
    targets.append({id=entry.id,kind=entry.kind,motion=object.motion,life=object.life,x=object.x,y=object.y,
      take=object.keyTake,hurt=native.hurt_shapes,registered=native.registered_shapes,flags=native.flags,group=native.group});}}
  local children=[],kasenShots=[];foreach(v in NativeActorHost.LiveActors()){
   if(v.motion==5996)children.append(v.serial);
   if(v.motion==2509)kasenShots.append({serial=v.serial,take=v.take});}
  event.stock <- "raccoon"in a?a.raccoon:null;event.revive <- "revive"in a?a.revive:null;event.motion <- a.motion;
  event.handler <- "DamageLostRaccoon"in a && a.event_getAttack==a.DamageLostRaccoon;
  event.free <- a.IsFree();event.damage <- a.IsDamage();event.take <- a.keyTake;event.hurt <- NativeActorHost.Snapshot(a).hurt_shapes;event.flagState <- a.flagState;
  event.invinGrab <- a.invinGrab;event.centerStop <- a.centerStop;
  event.children <- children;event.targets <- [];
  event.kasen_shots <- kasenShots;
  local q=battle.team[1].master;
  if(battle.team[1].master_name=="miko")event.miko <- {style=q.style,time=q.styleTime,auras=q.styleAura.len(),choice=(q.motion==2501 || q.motion==2502)?q.flag3:-1,hand=(q.motion==2501 || q.motion==2502)?q.flag5:0};
  if(battle.team[1].master_name=="kasen" && (q.motion==2500 || q.motion==2501) && q.flag1)DuelProbe.kasen_object=q.flag1.weakref();
  local object=DuelProbe.kasen_object;
  event.kasen_object <- object?{motion=object.motion,take=object.keyTake,hitResult=object.hitResult,cancelCount=object.cancelCount,life=object.life,count=object.count,captured=object.flag3!=null}:null;
  if(battle.team[1].master_name=="kasen")event.kasen_owner <- {motion=q.motion,damage=q.IsDamage(),life=q.team.life};
  if(battle.team[1].master_name=="nitori"){
   if(q.motion==4010 && q.flag5)DuelProbe.nitori_object=q.flag5.weakref();
   local object=DuelProbe.nitori_object;
   event.nitori <- {motion=q.motion,spell=q.spellcard.id,life=q.team.life,sp=q.team.sp,
    object=object?{motion=object.motion,take=object.keyTake,count=object.count,hitResult=object.hitResult,
     cancel=object.cancelCount,target_mamizou=object.target==a,holds= a.damageTarget==object}:null};
  }
  if(battle.team[1].master_name=="futo"){local plates=[];foreach(d in q.dish)if(d){local n=NativeActorHost.Snapshot(d);plates.append({id=n.id,motion=d.motion,take=d.keyTake});}
   local shots=[];foreach(v in NativeActorHost.LiveActors())if(v.motion==2508 || v.motion==2509)shots.append({id=v.serial,motion=v.motion,take=v.take});
   event.futo <- {broken=q.brokenDish,level=q.dishLevel,plates=plates,shots=shots,invin=q.invin,invinObject=q.invinObject,mp=q.team.mp,op_stop=q.team.op_stop};}
  if(battle.team[1].master_name=="udonge"){local objects=[];
   foreach(name in ["kune","box"]){local object=q[name];if(object)objects.append({kind=name,motion=object.motion,take=object.keyTake,x=object.x,y=object.y});}
   event.udonge <- {san=q.san,mode=q.san_mode,op=q.team.op,objects=objects};}
  if(battle.team[1].master_name=="sinmyoumaru"){local hammer=q.motion==4900?q.flag2:null;
   event.sinmyoumaru <- {motion=q.motion,take=q.keyTake,target_motion=a.motion,target_free=a.IsFree(),
    hammer=hammer?{x=hammer.x,y=hammer.y,take=hammer.keyTake,hit=hammer.hitResult,latched=hammer.flag2}:null};}
  if(battle.team[1].master_name=="doremy"){local stock=[],items=[],holes=[],shots=[];
   foreach(object in q.mukon_stock)if(object){local n=NativeActorHost.Snapshot(object);stock.append({id=n.id,motion=object.motion,take=object.keyTake});}
   feedback=NativeActorProcGroupHost.Members(q.mukon);
   foreach(v in feedback)items.append({id=v.id,motion=v.motion,take=v.take,group_attached=v.group_attached});
   foreach(object in q.back_hole)if(object){local n=NativeActorHost.Snapshot(object);holes.append({id=n.id,motion=object.motion,take=object.keyTake,scale=object.flag1,rotation=object.flag5.shotRotSpeed,stopped=object.flag5.damage,age=object.count,timer=object.flag3,angle=object.flag5.shotRot});}
   foreach(v in NativeActorHost.LiveActors())if(v.motion==2509 && v.take==4 && v.group_attached)shots.append({id=v.serial,key=v.key});
   event.doremy <- {charge=q.mukon_charge,stock=stock,items=items,se=q.mukon_se,holes=holes,shots=shots,owner={life=q.team.life,motion=q.motion,damage=q.IsDamage()}};}
  if(battle.team[1].master_name=="kokoro")event.kokoro <- {emotion=q.emotion,changing=q.emotionChange,charge=q.spellA_Charge};
  if(battle.team[1].master_name=="jyoon"){local child=q.shion;
   event.jyoon <- {active=q.shion_act,banned=q.shion_ban,owner_motion=q.motion,owner_life=q.team.life,owner_damage=q.IsDamage(),child=child?{motion=child.motion,take=child.keyTake,key=child.keyFrame,x=child.x,y=child.y,life=child.life,count=child.count}:null};}
  if(battle.team[1].master_name=="koishi"){local present=[];foreach(v in q.autoAttack)present.append(v!=null);
   event.koishi <- {count=clone q.autoCount,pre=clone q.preAutoCount,kind=clone q.attackType,level=clone q.autoCancelLevel,times=clone q.autoAttackTimes,present=present,cancel_40=q.Cancel_Check(40),motion=q.motion,life=q.team.life,damage=q.IsDamage()};}
  foreach(v in targets)event.targets.append({id=v.id,kind=v.kind,motion=v.motion,life=v.life});
  if(DuelProbe.frame%6==0){row={frame=DuelProbe.frame,scene=scene,state=battle.state,count=battle.count,
   round=battle.round,win=clone battle.win,stock=event.stock,revive=event.revive,handler=event.handler,targets=targets,teams=[]};
   row.kasen_object <- event.kasen_object;
   if("nitori"in event)row.nitori <- event.nitori;
   if("futo"in event)row.futo <- event.futo;
   if("udonge"in event)row.udonge <- event.udonge;
   if("sinmyoumaru"in event)row.sinmyoumaru <- event.sinmyoumaru;
   if("doremy"in event)row.doremy <- event.doremy;
   if("kokoro"in event)row.kokoro <- event.kokoro;
   if("miko"in event)row.miko <- event.miko;
   if("jyoon"in event)row.jyoon <- event.jyoon;
   if("koishi"in event)row.koishi <- event.koishi;
   foreach(t in battle.team){local p=t.current;row.teams.append({master=t.master_name,slave=t.slave_name,
    role=p==t.master?"master":"slave",life=t.life,regain_life=t.regain_life,enable_regain=t.enable_regain,mp=t.mp,sp=t.sp,sp_max=t.sp_max,sp_max2=t.sp_max2,op=t.op,op_stop=t.op_stop,spell_use_count=t.spell_use_count,spell_active=t.spell_active,
    device=t.input.GetLastDevice(),x=p.x,y=p.y,direction=p.direction,motion=p.motion,free=p.IsFree(),damage=p.IsDamage(),
    input={x=t.input.x,y=t.input.y,b0=t.input.b0,b1=t.input.b1,b2=t.input.b2,b3=t.input.b3}});
    if("chant"in p)row.teams.top().chant <- p.chant;
    if("chant"in t.master){row.teams.top().master_chant <- t.master.chant;row.teams.top().master_sub_chant <- t.master.sub_chant;}}
  }
 }
 else if(DuelProbe.frame%6==0){row={frame=DuelProbe.frame,scene=scene,pause=loop.pause_count};
  if(scene=="pause"){row.cursor <- menu.pause.cursor_item.val;row.items <- menu.pause.item;row.state <- menu.pause.state;}
  if(scene=="select"){local s=menu.character_select;row.selection <- [];row.selection_device_ids <- clone s.device_id;
   row.character_names <- character_name;row.character_map <- s.character_map_current;
   foreach(t in s.t){local method="other";foreach(n in ["SelectMaster","SelectColorMaster","SelectSpell","SelectSlave","SelectColorSlave","SelectEnd"])
     if(t.state==s[n])method=n;
    row.selection.append({method=method,master=t.cursor_master.val,x=t.cursor_center.x,y=t.cursor_center.y});}
  }
 }
 if(scene=="title")event.live_count <- NativeActorHost.LiveActors().len();
 event.frame=0;local signature=json(event);event.frame=DuelProbe.frame;
 if(signature!=DuelProbe.last){DuelProbe.last=signature;print("DUEL_EVENT "+json(event)+"\n");}
 if(row!=null){row.portraits <- DuelProbe.portraits;print("DUEL_STATE "+json(row)+"\n");}
 // Position telemetry guides live physical input only. Acceptance compares the
 // canonical state/event stream, also available in the unchanged GPU driver.
 if(row!=null && feedback!=null)row.doremy_positions <- feedback;
 return GPU_MODE?packet:format("DUEL_STEP %d %s",DuelProbe.frame,json(row));
};
'''


def pad(mask,mapping):
    axes=[0]*8;buttons=bytearray(32);indices=[0,1,2,0,1,2,3,4,5,3,4,5,7,6,7,6]
    for bit,name in [(1,'left'),(2,'right'),(4,'up'),(8,'down'),(16,'b0'),(32,'b1'),(64,'b2'),(128,'b3'),(256,'b4')]:
        if not mask&bit:continue
        code=mapping[name.encode()]
        if 0<=code<32:buttons[code]=1
        elif 768<=code<800:buttons[code-768]=1
        elif 512<=code<528:
            n=code-512;axes[indices[n]]=1000 if n<3 or 6<=n<9 or n in[13,14]else-1000
        else:raise ValueError('Unbound pad action '+name)
    return struct.pack('<8i',*axes)+buttons


class Policy:
    def __init__(self,opening,case,combat_frames,required,spell_attack):
        self.opening=opening;self.case=case;self.combat_frames=combat_frames;self.start=None
        self.returning=False;self.done=False;self.killed=set();self.previous=None;self.last_pulse=-999
        self.until=0;self.keys=0;self.phase='start';self.cast=False
        self.required=required;self.a_target=None;self.a_start=None
        self.success_at=None
        self.spell_align=None;self.spell_charge=None;self.spell_started=False;self.spell_released=False
        self.spell_attack='occult'if case=='kasen-spellA'else spell_attack;self.spell_bound=False;self.kasen_until=0
        self.grab_stop=None
        self.control_grab_seen=False
        self.control_grab_life=None
        self.result_wait=False
        self.low_life_seen=False;self.health_recovered=False
        self.last_scene=None
        self.slave_page=False;self.slave_moved=False
        self.futo_targets=[0,5,9,10];self.futo_index=0;self.futo_cast_seen=False
        self.doremy_casts=[]
        self.doremy_fire_seen=False;self.doremy_hurt_at=None
        self.emotion_targets=[2,0,1];self.emotion_index=0;self.emotion_seen=None
        self.jyoon_stage_at=None;self.jyoon_child_before=None;self.jyoon_damage_seen=False
        self.koishi_armed_at=None
        self.miko_targets=sorted(map(int,required))if case in['miko-mantle','miko-spell']and required<={'0','1','2'}else[1,2];self.miko_index=0;self.miko_seen=False;self.miko_seen_at=None;self.miko_cast_at=None

    def decide(self,row):
        if row is None:return None
        frame=row['frame'];scene=row['scene']
        self.last_scene=scene
        self.slave_page=scene=='select'and row['selection'][0]['method']=='SelectSlave'
        if frame<=self.opening:return 0,0
        if self.case=='kasen-spellA'and scene=='battle'and row['state']==32 and max(row['win'])>=2:self.result_wait=True
        if self.result_wait:
            if scene in['select','title']:self.returning=True
            else:return (16 if row['portraits']and frame%24<12 else 0),0
        if self.start is None and scene=='battle'and row['state']==8:self.start=frame
        if self.start is not None and frame-self.start>=self.combat_frames:self.returning=True
        if self.returning:
            if scene=='title':self.done=True;return 0,0
            if scene=='select':return 32,0
            if scene=='battle':return 512,0
            if scene=='pause':
                target=row['items'].index('ret_title')
                return (16 if row['cursor']==target else 8 if row['cursor']<target else 4),0
            return 16,0
        if scene=='select':return ((16,16)if frame%24<12 else(0,0))if self.case in['kasen-owner-hit','doremy-owner-hit','jyoon-occult','jyoon-timeout','jyoon-owner-hit','jyoon-air-swap','koishi-auto','koishi-reinput','koishi-skill-hit','koishi-skill-auto','koishi-skill-manual']else(16,16)
        if scene!='battle' or row['state']!=8:return 0,0
        expected='marisa'if self.case in['kasen-owner-hit','doremy-owner-hit','jyoon-occult','jyoon-timeout','jyoon-owner-hit','jyoon-air-swap','koishi-auto','koishi-reinput','koishi-skill-hit','koishi-skill-auto','koishi-skill-manual']else'mamizou'
        if row['teams'][0]['master']!=expected:raise ValueError('Physical selection did not choose '+expected)
        p,q=row['teams'];pkeys=pads=0
        if self.case in ['miko-mantle','miko-spell']:
            if q['master']!='miko':raise ValueError('Physical selection did not choose Miko')
            m=row['miko']
            if self.miko_index>=len(self.miko_targets):
                if self.success_at is None:self.success_at=frame
                if frame-self.success_at>=180:self.returning=True
                return 0,0
            target=self.miko_targets[self.miko_index]
            if m['style']==target and not self.miko_seen:self.miko_seen=True;self.miko_seen_at=frame;self.phase='observe'
            if self.case=='miko-spell'and self.miko_seen:
                if q['motion']in[4030,4031]:
                    if q['motion']!=(4031 if target else 4030):raise ValueError('Miko cast chose an unexpected mantle variant')
                    if self.miko_cast_at is None:self.miko_cast_at=frame
                if self.miko_cast_at is not None:
                    self.phase='post-cast'
                    if q['free']and frame-self.miko_cast_at>=180:self.returning=True
                    return 0,0
                if m['style']!=target:raise ValueError('Miko mantle changed before selected spell cast')
                if frame-self.miko_seen_at<30:return 0,0
                if q['sp']<q['sp_max']and not q['spell_active']:
                    self.phase='charge-spell';dx=p['x']+p['direction']*85-q['x']
                    return (16 if abs(dx)<100 and frame%24<12 else 0),(2 if dx>18 else 1 if dx< -18 else 0)
                if q['free']and frame-self.last_pulse>120:
                    self.last_pulse=frame;self.until=frame+12;self.phase='cast'if q['spell_active']else'declare'
                return 0,96 if frame<self.until else 0
            if self.miko_seen:
                if frame-self.miko_seen_at>=180 and q['free']:
                    self.miko_index+=1;self.miko_seen=False;self.phase='start'
                return 0,0
            if q['motion']in [2501,2502]:
                sign=m['hand']*(-1 if target==1 else 1)
                return (2 if sign>0 else 1 if sign<0 else 0),0
            dx=p['x']-q['x']
            if abs(dx)>65 and q['free']:return 0,2 if dx>0 else 1
            if q['free']and frame-self.last_pulse>120:self.until=frame+6;self.last_pulse=frame
            return 0,48 if frame<self.until else 0
        if self.case=='nitori-capture':
            if q['master']!='nitori':raise ValueError('Physical selection did not choose Nitori')
            obj=row.get('nitori',{}).get('object')
            if q['motion']==4010:self.phase='observe'
            if self.phase=='observe':
                if obj and obj['take']==4 and p['motion']in [201,301]and self.success_at is None:self.success_at=frame
                if self.success_at is not None and frame-self.success_at>=360:self.returning=True
                return 0,0
            if q['sp']<q['sp_max']and not q['spell_active']and q['motion']!=4010:
                dx=p['x']+p['direction']*85-q['x']
                return (16 if abs(dx)<100 and frame%24<12 else 0),(2 if dx>18 else 1 if dx< -18 else 0)
            if not q['spell_active']and q['motion']!=4010 and q['free']and frame-self.last_pulse>120:
                self.last_pulse=frame;self.until=frame+12;self.phase='declare'
            elif q['spell_active']and q['motion']!=4010 and q['free']and frame-self.last_pulse>120:
                self.last_pulse=frame;self.until=frame+12;self.phase='cast'
            return 0,96 if frame<self.until else 0
        if self.case=='koishi-skill-manual':
            if q['master']!='koishi':raise ValueError('Physical selection did not choose Koishi')
            k=row['koishi']
            if self.phase=='start'and q['free']and q['mp']>=200:
                self.phase='skill';self.until=frame+6;return 0,72
            if self.phase=='skill':
                if k['present'][2]and k['kind'][2]==150:
                    self.phase='wait_bloom';self.koishi_armed_at=frame
                return 0,72 if frame<self.until else 0
            if self.phase=='wait_bloom':
                if q['free']and frame-self.koishi_armed_at>=60:
                    self.phase='bloom';self.until=frame+6;return 0,72
                return 0,0
            if self.phase=='bloom':
                if q['motion']==3051:self.cast=True
                if self.cast and not k['present'][2]and q['free']:
                    if self.success_at is None:self.success_at=frame
                    if frame-self.success_at>=180:self.returning=True
                return 0,72 if frame<self.until else 0
            return 0,0
        if self.case=='koishi-skill-auto':
            if q['master']!='koishi':raise ValueError('Physical selection did not choose Koishi')
            k=row['koishi']
            if self.phase=='start'and q['free']and q['mp']>=200:
                self.phase='skill';self.until=frame+6;return 0,72
            if self.phase=='skill':
                if k['present'][2]and k['kind'][2]==150:self.phase='auto'
                return 0,72 if frame<self.until else 0
            if self.phase=='auto':
                if q['motion']==3052:self.cast=True
                if self.cast and not k['present'][2]and q['free']:
                    if self.success_at is None:self.success_at=frame
                    if frame-self.success_at>=180:self.returning=True
                return 0,0
            return 0,0
        if self.case=='koishi-skill-hit':
            if q['master']!='koishi':raise ValueError('Physical selection did not choose Koishi')
            k=row['koishi'];forward=2 if q['direction']>0 else 1
            if self.phase=='start'and q['free']:
                self.phase='front';self.until=frame+6;return 0,forward|16
            if self.phase=='front':
                if k['present'][0]and k['kind'][0]==6 and q['free']:
                    self.phase='skill';self.until=frame+6;return 0,72
                return 0,forward|16 if frame<self.until else 0
            if self.phase=='skill':
                if k['present'][2]and k['kind'][2]==150:self.phase='hurt'
                return 0,72 if frame<self.until else 0
            if self.phase=='hurt':
                if q['life']<9999:
                    if not k['present'][2]and k['kind'][2]==0 and q['free']:
                        if self.success_at is None:self.success_at=frame
                        if frame-self.success_at>=180:self.returning=True
                    return 0,0
                if frame-self.last_pulse>=72:self.last_pulse=frame;self.until=frame+6
                return 32 if frame<self.until else 0,0
            return 0,0
        if self.case=='koishi-reinput':
            if q['master']!='koishi':raise ValueError('Physical selection did not choose Koishi')
            k=row['koishi'];forward=2 if q['direction']>0 else 1
            if self.phase in ['start','rearm_start']:
                if q['free']:
                    self.phase='first_armed'if self.phase=='start'else'second_armed';self.until=frame+6
                    return 0,forward|16
                return 0,0
            if self.phase in ['first_armed','second_armed']:
                if k['present'][0]and k['kind'][0]==6:self.phase='same_wait'if self.phase=='first_armed'else'different_wait'
                return 0,forward|16 if frame<self.until else 0
            if self.phase in ['same_wait','different_wait']:
                if q['free']and frame>=self.until:
                    mask=forward|16 if self.phase=='same_wait'else 8|16
                    self.phase='cancelled'if self.phase=='same_wait'else'replaced';self.until=frame+6
                    return 0,mask
                return 0,0
            if self.phase=='cancelled':
                if not k['present'][0]and k['kind'][0]==0:self.phase='rearm_start'
                return 0,forward|16 if frame<self.until else 0
            if self.phase=='replaced':
                if k['present'][0]and k['kind'][0]==2 and self.success_at is None:self.success_at=frame
                if self.success_at is not None and frame-self.success_at>=180 and q['free']:self.returning=True
                return 0,24 if frame<self.until else 0
            return 0,0
        if self.case=='koishi-auto':
            if q['master']!='koishi':raise ValueError('Physical selection did not choose Koishi')
            k=row['koishi'];forward=2 if q['direction']>0 else 1
            if self.phase in ['start','second']:
                if q['free']:
                    self.phase='initial'if self.phase=='start'else'initial2';self.until=frame+6
                    self.control_grab_life=k['times'][0]
                    return 0,forward|16
                return 0,0
            if self.phase in ['initial','initial2']:
                if k['present'][0]and k['kind'][0]==6:
                    self.phase='trigger'if self.phase=='initial'else'expire';return 0,0
                if 1200<=q['motion']<=1299 and k['cancel_40']and frame>=self.until:
                    self.phase='arm'if self.phase=='initial'else'arm2';self.until=frame+6;self.control_grab_life=k['times'][0]
                    return 0,forward|16
                return 0,forward|16 if frame<self.until else 0
            if self.phase in ['arm','arm2']:
                if k['present'][0]and k['kind'][0]==6:self.phase='trigger'if self.phase=='arm'else'expire'
                return 0,forward|16 if frame<self.until else 0
            if self.phase=='trigger':
                if k['times'][0]>self.control_grab_life and not k['present'][0]:self.phase='separate'
                return (2 if p['x']<q['x']else 1)if k['pre'][0]==0 and abs(p['x']-q['x'])>220 and k['present'][0]else 0,0
            if self.phase=='separate':
                if p['x']<=180 and q['x']>=1000 and q['free']:self.phase='second';return 0,0
                return 1 if p['x']>180 else 0,2 if q['x']<1000 else 0
            if self.phase=='expire':
                if k['times'][0]>self.control_grab_life and not k['present'][0]and q['free']:
                    if self.success_at is None:self.success_at=frame
                    if frame-self.success_at>=180:self.returning=True
                return 0,0
            return 0,0
        if self.case=='jyoon-air-swap':
            if q['master']!='jyoon':raise ValueError('Physical selection did not choose Jyoon')
            j=row['jyoon'];child=j['child'];ready=q['free']and q['mp']>=200 and q['op']>=1000 and q['op_stop']==0
            if self.phase=='start':
                if q['y']>280:return 1,4
                if ready:self.phase='cast';self.until=frame+6;return 1,48
                return 1,0
            if self.phase=='cast':
                if child and child['motion']==5300:self.phase='fire';self.jyoon_stage_at=frame
                return 1,48 if frame<self.until else 0
            if self.phase=='fire':
                if q['free']and child and child['motion']==5300:
                    self.phase='air_swap_rise';return 1,4
                return 1,0
            if self.phase=='air_swap_rise':
                if q['y']<=280 and q['free']and child and child['motion']==5300:
                    self.phase='swap';self.until=frame+6;return 1,48
                return 1,4
            if self.phase=='swap':
                if not j['active']and child and child['motion']==5000 and q['free']:
                    if self.success_at is None:self.success_at=frame
                    if frame-self.success_at>=180:self.returning=True
                return 1,48 if frame<self.until else 0
            return 1,0
        if self.case in ['jyoon-timeout','jyoon-owner-hit']:
            if q['master']!='jyoon':raise ValueError('Physical selection did not choose Jyoon')
            j=row['jyoon'];child=j['child'];ready=q['free']and q['mp']>=200 and q['op']>=1000 and q['op_stop']==0
            if self.phase=='start':
                if self.case=='jyoon-owner-hit'and abs(p['x']-q['x'])>80:return 2 if p['x']<q['x']else 1,0
                if ready:self.phase='cast';self.until=frame+6;return 0,48
                return 0,0
            if self.phase=='cast':
                if child and child['motion']==5300:self.phase='observe';self.jyoon_stage_at=frame
                return 0,48 if frame<self.until else 0
            if self.phase=='observe':
                if q['damage']:self.jyoon_damage_seen=True
                if self.case=='jyoon-owner-hit'and not self.jyoon_damage_seen:
                    if child and child['motion']==5300 and child['x']<p['x']-100 and frame-self.jyoon_stage_at>=45 and frame-self.last_pulse>=36:
                        self.last_pulse=frame;self.until=frame+6
                    return 16 if frame<self.until else 0,0
                if not j['active']and child and child['motion']==5000 and q['free']:
                    if self.success_at is None:self.success_at=frame
                    if frame-self.success_at>=180:self.returning=True
                return 0,0
            return 0,0
        if self.case=='jyoon-occult':
            if q['master']!='jyoon':raise ValueError('Physical selection did not choose Jyoon')
            j=row['jyoon'];child=j['child'];ready=q['free']and q['mp']>=200 and q['op']>=1000 and q['op_stop']==0
            if self.phase=='start'and ready:self.phase='cast';self.until=frame+6;return 1,48
            if self.phase in['cast','recast']:
                if child and child['motion']==5300:
                    self.phase='fire'if self.phase=='cast'else'hurt';self.jyoon_stage_at=frame
                    self.jyoon_child_before=child['life']
                return 1,48 if frame<self.until else 0
            if self.phase=='fire':
                if frame-self.jyoon_stage_at>=40 and child and child['motion']==5300:
                    self.phase='swap';self.until=frame+6;return 1,48
                return 1,0
            if self.phase=='swap':
                if not j['active']and child and child['motion']==5000 and q['free']:self.phase='recast_wait'
                return 1,48 if frame<self.until else 0
            if self.phase=='recast_wait':
                if ready:self.phase='recast';self.until=frame+6;return 1,48
                return 1,0
            if self.phase=='hurt':
                if q['damage']or(child and child['life']<self.jyoon_child_before):self.jyoon_damage_seen=True
                if self.jyoon_damage_seen:
                    if not j['active']and child and child['motion']==5000 and q['free']:
                        if self.success_at is None:self.success_at=frame
                        if frame-self.success_at>=180:self.returning=True
                    return 1,0
                if child and child['take']>=1 and frame-self.last_pulse>=72:self.last_pulse=frame;self.until=frame+6
                return ((2 if p['direction']>0 else 1)|32)if frame<self.until else 1,0
            return 1,0
        if self.case=='kokoro-emotion':
            if q['master']!='kokoro':raise ValueError('Physical selection did not choose Kokoro')
            target=self.emotion_targets[self.emotion_index]
            if row['kokoro']['emotion']==target:
                if self.emotion_seen is None:self.emotion_seen=frame
                if q['free']and frame-self.emotion_seen>=180:
                    if self.emotion_index==2:self.returning=True
                    else:self.emotion_index+=1;self.emotion_seen=None
                return 1,0
            if q['free']and q['mp']>=200 and frame-self.last_pulse>=120:
                self.last_pulse=frame;self.until=frame+6
            direction=(2 if q['direction']>0 else 1)if target==2 else 4 if target==1 else 0
            return 1,(64|direction)if frame<self.until else 0
        if self.case.startswith('doremy-'):
            if q['master']!='doremy':raise ValueError('Physical selection did not choose Doremy')
            d=row['doremy']
            if self.phase=='spent':
                if self.case=='doremy-owner-hit':
                    if q['damage']and self.doremy_hurt_at is None:self.doremy_hurt_at=frame
                    if self.doremy_hurt_at is not None:
                        if frame-self.doremy_hurt_at>=360:self.returning=True
                        return 1,0
                    if d['shots']and any(h['age']>=35 for h in d['holes']):self.doremy_fire_seen=True
                    if not self.doremy_fire_seen:return 1,0
                    if frame-self.last_pulse>72:self.last_pulse=frame;self.until=frame+6
                    return ((2 if p['direction']>0 else 1)|32)if frame<self.until else 1,0
                if self.case=='doremy-levels'and self.doremy_casts[-1]!=0:
                    if q['free']and q['op']>=1000 and q['op_stop']==0 and q['mp']>=200:
                        self.phase='spend';self.until=frame+6;return 1,48
                    return 1,0
                if q['free']:
                    if self.success_at is None:self.success_at=frame
                    if frame-self.success_at>=180:self.returning=True
                return 1,0
            if d['charge']>=100 and len(d['stock'])==4:
                if self.a_start is None:self.a_start=frame
                if frame-self.a_start>=720 and q['free']:
                    self.phase='spend';self.until=frame+6
            if self.phase=='spend':
                if q['motion']==2500:self.phase='spent';self.doremy_casts.append(d['charge'])
                return 1,48 if frame<self.until else 0
            items=[i for i in row['doremy_positions']if i['group_attached']and i['take']in[1,4]and i['y']>=0]
            if items:
                target=min(items,key=lambda i:(i['x']-q['x'])**2+(i['y']+50-q['y'])**2)
                dx,dy=target['x']-q['x'],target['y']+50-q['y']
                return 1,(2 if dx>12 else 1 if dx<-12 else 0)|(8 if dy>12 else 4 if dy<-12 else 0)
            dx,dy=p['x']+40-q['x'],360-q['y']
            if(abs(dx)>24 or abs(dy)>12)and q['free']:
                return 1,(2 if dx>24 else 1 if dx<-24 else 0)|(8 if dy>12 else 4 if dy<-12 else 0)
            if q['free']and frame-self.last_pulse>120:self.last_pulse=frame;self.until=frame+6
            return 1,((1 if q['direction']<0 else 2)|32)if frame<self.until else 0
        if self.case=='sinmyoumaru-climax':
            if q['master']!='sinmyoumaru':raise ValueError('Physical selection did not choose Sinmyoumaru')
            if 4900<=q['motion']<5000:
                self.cast=True;self.phase='observe';return 0,0
            if self.cast:
                if q['free']:
                    if self.success_at is None:self.success_at=frame
                    if frame-self.success_at>=180:self.returning=True
                return 0,0
            if q['role']=='master'and q['sp']>=q['sp_max2']and q['op']==2000 and q['op_stop']==0:
                if q['x']<850:return 0,2
                if q['x']>950:return 0,1
                target=q['x']+q['direction']*200;dx=target-p['x']
                if abs(dx)>10:return 2 if dx>0 else 1,0
                if q['free']and frame-self.last_pulse>120:self.last_pulse=frame;self.until=frame+6
                return 0,192 if frame<self.until else 0
            if q['sp']>=1500:
                dx=p['x']-q['x']
                if abs(dx)>75:return 0,2 if dx>0 else 1
                return 0,16 if frame%30<12 else 0
            dx=q['x']+q['direction']*75-p['x']
            if abs(dx)>12:return 2 if dx>0 else 1,0
            return 16 if frame%30<12 else 0,0
        if self.case=='udonge-san':
            if q['master']!='udonge':raise ValueError('Physical selection did not choose Udonge')
            u=row['udonge']
            if u['mode']:
                self.cast=True;self.phase='drain'
            if self.phase=='drain':
                if not u['mode']and u['san']==0:
                    if self.success_at is None:self.success_at=frame
                    if frame-self.success_at>=180:self.returning=True
                return 1,0
            if u['objects']:
                target=u['objects'][0];dx=target['x']-p['x'];dy=target['y']-p['y']
                return (2 if dx>24 else 1 if dx<-24 else 0)|(8 if dy>40 else 4 if dy<-40 else 0),0
            if q['free']and frame-self.last_pulse>180:
                self.last_pulse=frame;self.until=frame+6
            return 0,48 if frame<self.until else 0
        if self.case=='futo-occult':
            if q['master']!='futo':raise ValueError('Physical selection did not choose Futo')
            f=row['futo']
            if self.phase=='start':self.phase='prepare'
            if self.phase=='prepare':
                target=self.futo_targets[self.futo_index]
                if f['broken']==target and q['free']:
                    self.phase='cast';self.until=frame+6;self.futo_cast_seen=False;return 1,48
                desired=min(5,target-f['broken'])
                if len(f['plates'])==desired and q['free']:
                    self.phase='charge';self.until=frame+72;self.control_grab_life=f['broken'];return 1,32
                if q['free']and frame-self.last_pulse>120:self.last_pulse=frame;self.until=frame+6
                return 1,32 if frame<self.until else 0
            if self.phase=='charge':
                if frame<self.until:return 1,32
                self.phase='break'
            if self.phase=='break':
                if not f['plates']and f['broken']>self.control_grab_life and q['free']:self.phase='prepare'
                return 1,0
            if self.phase=='cast':
                if q['motion']in [2501,2502]:self.futo_cast_seen=True
                if frame>=self.until+30 and self.futo_cast_seen and q['free']and not f['shots']:
                    self.futo_index+=1
                    if self.futo_index==len(self.futo_targets):self.phase='finished';self.success_at=frame
                    else:self.phase='prepare'
                return 1,48 if frame<self.until else 0
            if frame-self.success_at>=180:self.returning=True
            return 1,0
        if self.case=='futo-dish':
            if q['master']!='futo':raise ValueError('Physical selection did not choose Futo')
            f=row['futo'];self.killed.update(v['id']for v in f['plates'])
            if self.phase=='wait'and self.control_grab_life==10 and f['broken']==10 and not f['plates']and q['free']:
                if self.success_at is None:self.success_at=frame
            if self.success_at is not None:
                if frame-self.success_at>=180:self.returning=True
                return 1,0
            if self.phase=='start':self.phase='plates'
            if self.phase=='plates':
                if len(f['plates'])==5 and len(self.killed)>=6 and q['free']:
                    self.phase='charge';self.until=frame+72;self.control_grab_life=f['broken'];return 1,32
                if q['free']and frame-self.last_pulse>120:self.last_pulse=frame;self.until=frame+6
                return 1,32 if frame<self.until else 0
            if self.phase=='charge':
                if frame<self.until:return 1,32
                self.phase='wait'
            if self.phase=='wait'and f['broken']>self.control_grab_life and q['free']:self.phase='plates'
            return 1,0
        if self.case=='kasen-owner-hit':
            if q['master']!='kasen':raise ValueError('Physical selection did not choose Kasen')
            if self.phase=='start':
                if abs(p['x']-q['x'])<600:return 1,0
                self.phase='settle';self.until=frame+30
            if self.phase=='settle':
                if frame<self.until:return 0,0
                self.phase='fire';self.until=frame+6;return 0,48
            if self.phase=='fire':
                if frame<self.until:return 0,48
                self.phase='wait';self.until=frame+6
            if self.phase=='wait':
                if row['kasen_object']is not None:self.control_grab_seen=True
                if q['damage']:
                    self.phase='finished';self.success_at=frame;return 0,0
                return 34 if frame<self.until else 0,48
            if frame-self.success_at>=180:self.returning=True
            return 0,0
        if self.case=='hijiri-interrupt':
            if q['master']!='hijiri':raise ValueError('Physical selection did not choose Hijiri')
            if self.phase=='start':
                if abs(p['x']-q['x'])>100:return 2,0
                self.phase='chant';self.until=0
            if self.phase=='chant':
                if q['damage']:
                    self.phase='recover';self.until=frame+90;return 0,0
                if q.get('chant',0)>=1 and q['motion']==3009 and p['free']and frame-self.last_pulse>120:
                    self.last_pulse=frame;self.until=frame+12
                return 16 if frame<self.until else 0,64
            if self.phase=='recover':
                if frame<self.until or not q['free']:return 0,0
                self.phase='swap';self.low_life_seen=q['master_chant'];self.until=frame+12
            if self.phase=='swap':
                if q['role']=='slave':self.phase='passive';return 0,0
                return 0,128 if frame<self.until else 0
            if self.phase=='passive':
                if q['master_chant']<=self.low_life_seen:return 0,0
                self.phase='return';self.until=frame+12
            if self.phase=='return':
                if q['role']=='master':self.phase='finished';self.success_at=frame;return 0,0
                return 0,128 if frame<self.until else 0
            if frame-self.success_at>=180:self.returning=True
            return 0,0
        if self.case=='hijiri-chant':
            if q['master']!='hijiri':raise ValueError('Physical selection did not choose Hijiri')
            if self.phase=='start':
                if q['chant']<5:return 1,64
                self.phase='consume';self.until=frame+30;return 1,0
            if self.phase=='consume':
                if q['chant']==0:self.phase='exhausted';self.until=frame+30;return 1,0
                if frame<self.until:return 1,self.keys
                if q['free']and frame-self.last_pulse>120:
                    self.keys=64;self.until=frame+12;self.last_pulse=frame
                    return 1,64
                self.keys=0;return 1,0
            if self.phase=='exhausted':
                if frame<self.until:return 1,0
                if q['free']:self.phase='refill'
                else:return 1,0
            if self.phase=='refill':
                if q['chant']<5:return 1,64
                self.phase='finished';self.success_at=frame
            if frame-self.success_at>=180:self.returning=True
            return 1,0
        if self.case=='mokou-health':
            if q['master']!='mokou':raise ValueError('Physical selection did not choose Mokou')
            if q['life']==1:self.low_life_seen=True
            if self.low_life_seen and q['life']>1:
                self.health_recovered=True
                if self.success_at is None:self.success_at=frame
                if frame-self.success_at>=180:self.returning=True
                return 1,0
            if q['free']and frame-self.last_pulse>120:
                self.last_pulse=frame;self.until=frame+12;self.keys=64 if self.low_life_seen else 72
            return 1,self.keys if frame<self.until else 0
        if self.case=='kasen-occult':
            if q['master']!='kasen':raise ValueError('Physical selection did not choose Kasen')
            if q['motion']==2501 and p['motion']==301 and not self.control_grab_seen:
                self.control_grab_seen=True;self.control_grab_life=p['life']
            if self.control_grab_seen:
                if p['life']<self.control_grab_life:
                    if self.success_at is None:self.success_at=frame
                    if frame-self.success_at>=180:self.returning=True
                return 0,0
            dx=p['x']+250-q['x']
            if abs(dx)>22:return 0,2 if dx>0 else 1
            return 0,48 if q['free']and frame%180<12 else 0
        if self.case=='grab-control':
            if q['motion']==1802 and p['motion']==301 and not self.control_grab_seen:
                self.control_grab_seen=True;self.control_grab_life=p['life']
            if self.control_grab_seen and p['life']<self.control_grab_life:
                if self.success_at is None:self.success_at=frame
                if frame-self.success_at>=180:self.returning=True
                return 0,0
            toward=2 if p['x']>q['x']else 1
            if self.control_grab_seen:return 0,0
            if abs(p['x']-q['x'])>45:return 0,toward
            return 0,toward|(16 if frame%36<12 else 0)
        if self.previous is not None and row['stock']<self.previous['stock']:
            removed={v['id']:v['kind']for v in self.previous['targets']if v['id']not in{t['id']for t in row['targets']}}
            self.killed.update(removed.values())
            if self.case in['spellA','kasen-spellA']and self.previous['handler']and self.spell_bound:self.cast=True
        self.previous=row
        if not row['handler']:self.spell_bound=False
        elif row['teams'][0]['motion']==4000:self.spell_bound=True
        if (self.case=='aliens'and self.killed>=self.required)or(self.case in['spellA','kasen-spellA']and self.cast):
            if self.success_at is None:self.success_at=frame
            if frame-self.success_at>=180:self.returning=True
            return 0,0
        forward=2 if p['direction']>0 else 1
        if self.case=='aliens':
            targets=row['targets'];target=next((v for v in targets if v['kind']not in self.killed),targets[0]if targets else None)
            if target:
                side=1 if target['x']>=p['x']else-1;tx=target['x']+side*(300 if target['kind']=='A'else 180);ty=360
                dx=tx-q['x'];dy=ty-q['y']
                if target['life']>0:
                    if abs(dx)>22:pads|=2 if dx>0 else 1
                    if target['kind']!='A'and abs(q['x']-target['x'])<270 and abs(dy)<65:
                        pads|=64 if frame%120<12 else 32 if 40<=frame%120<70 else 0
                if target['kind']=='A':
                    if self.a_target!=target['id']:self.a_target=target['id'];self.a_start=None
                    if self.a_start is None and abs(dx)<45 and abs(dy)<65 and q['free']and p['free']:self.a_start=frame
                    if self.a_start is not None:
                        age=frame-self.a_start;pads=32 if age<96 else forward if age>=110 else 0
                        if 110<=age<124 and p['free']and frame-self.last_pulse>90:
                            self.keys=48|forward;self.until=frame+12;self.last_pulse=frame
                        if age>300:self.a_start=None
                elif p['free']and frame-self.last_pulse>90 and (target['life']<=0 or(abs(dx)<45 and abs(dy)<65 and 2000<=q['motion']<4000)):
                    self.keys=48|forward;self.until=frame+12;self.last_pulse=frame
            elif p['free']and frame-self.last_pulse>120:
                self.keys=48;self.until=frame+12;self.last_pulse=frame
            if frame<self.until:pkeys=self.keys
        else:
            ready=p['spell_active']or p['sp']>=p['sp_max']
            if not p['spell_active']and p['motion']!=4000:
                self.spell_charge=None;self.spell_align=None;self.spell_started=False;self.spell_released=False
                self.grab_stop=None
            if not ready:
                dx=p['x']+p['direction']*85-q['x']
                if abs(dx)>18:pads|=2 if dx>0 else 1
                if abs(dx)<100 and abs(p['y']-q['y'])<70:pads|=16 if frame%24<12 else 0
            elif not p['spell_active']and p['motion']!=4000 and p['free']and frame-self.last_pulse>120:
                self.keys=96;self.until=frame+12;self.last_pulse=frame
            elif p['spell_active']or p['motion']==4000:
                distance=180 if self.spell_attack=='grab'else 400
                dx=max(60,min(1220,p['x']+p['direction']*distance))-q['x']
                if self.spell_charge is None:
                    if abs(dx)>22:pads|=2 if dx>0 else 1;self.spell_align=None
                    elif q['free']and p['free']:
                        if self.spell_align is None:self.spell_align=frame
                        if frame-self.spell_align>=30:self.spell_charge=frame
                if self.spell_charge is not None:
                    age=frame-self.spell_charge
                    if self.spell_attack=='charged'and not self.spell_released:pads=32
                    if age>=(30 if self.spell_attack=='charged'else 0)and p['free']and not self.spell_started:
                        self.keys=96;self.until=frame+12;self.last_pulse=frame;self.spell_started=True
                    if row['handler']and p['motion']==4000:
                        if self.spell_attack=='charged':self.spell_released=True;pads=0
                        elif self.spell_attack=='occult':
                            if not self.spell_released:self.spell_released=True;self.kasen_until=frame+12
                            pads=48 if frame<self.kasen_until else 0
                        else:
                            toward=2 if p['x']>q['x']else 1
                            pads=toward|(16 if abs(p['x']-q['x'])<65 else 0)
            if frame<self.until:pkeys=self.keys
        return pkeys,pads


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['assets','driver','fixture','output']:p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--case',choices=['aliens','miko-mantle','miko-spell','spellA','grab-control','nitori-capture','kasen-occult','kasen-spellA','kasen-owner-hit','futo-dish','futo-occult','mokou-health','hijiri-chant','hijiri-interrupt','udonge-san','sinmyoumaru-climax','doremy-mukon','doremy-levels','doremy-owner-hit','kokoro-emotion','jyoon-occult','jyoon-timeout','jyoon-owner-hit','jyoon-air-swap','koishi-auto','koishi-reinput','koishi-skill-hit','koishi-skill-auto','koishi-skill-manual'],default='aliens');p.add_argument('--producer',type=Path)
    p.add_argument('--targets',default='A,B,C',help='Alien families that stop the physical controller after observed resource loss.')
    p.add_argument('--spell-attack',choices=['charged','grab'],default='charged')
    p.add_argument('--save-frame',type=int,default=0,help='Save the actual live recorder at this physical update; no actor state loaded.')
    p.add_argument('--gpu',action='store_true');p.add_argument('--frames',type=int,default=14000)
    p.add_argument('--combat-frames',type=int,default=7200);p.add_argument('--timeout',type=int,default=120)
    p.add_argument('--workspace',type=Path,default=ROOT/'sandbox/replay-worker');a=p.parse_args()
    if a.case=='kasen-spellA':a.spell_attack='occult'
    if a.case=='miko-mantle':
        if a.targets=='A,B,C':a.targets='1'
        if a.targets not in ['1','2']:p.error('Miko requires --targets1 or2, each in its own cold match.')
    if a.case=='miko-spell':
        if a.targets=='A,B,C':a.targets='1'
        if a.targets not in ['0','1','2']:p.error('Miko spell requires one --targets value0,1 or2 per cold match.')
    if a.gpu and not a.producer:p.error('GPU requires frozen producer')
    out=fresh_output(a.output);out.mkdir();lease=Lease(a.workspace,a.assets);atexit.register(lease.close);bank=lease.bank
    pins={n:sha(a.fixture/n)for n in ['system.dat','score.dat']}
    for n in pins:shutil.copyfile(a.fixture/n,bank/n)
    from check_native_table import decode,data_only
    config=data_only(decode(a.fixture/'system.dat'))[b'input'];keyboard=config[b'key'][0];padmap=config[b'pad'][1]
    mapping=[(bit,keyboard[name.encode()])for bit,name in [(1,'left'),(2,'right'),(4,'up'),(8,'down'),(16,'b0'),(32,'b1'),(64,'b2'),(128,'b3')]]+[(512,1)]
    source=OBSERVER;old=None
    if a.producer:
        plan0=json.loads((a.producer/'plan.json').read_text());old=json.loads((a.producer/'report.json').read_text())
        a.case=plan0['case'];a.targets=plan0.get('target_families','A,B,C');a.spell_attack=plan0.get('spell_attack','charged')
        if not a.save_frame:a.save_frame=plan0.get('recording_save_frame',0)
        assert sha(a.producer/'plan.json')==old['plan_sha256']and pins==plan0['fixture_sha256']and sha(a.assets/'manifest.json')==plan0['manifest_sha256']
        source=(a.producer/'observer.nut').read_text();assert sha(a.producer/'observer.nut')==plan0['observer_sha256']
        raw=(a.producer/'physical.bin').read_bytes();assert sha(a.producer/'physical.bin')==old['physical_sha256'];frames,pads=struct.unpack_from('<II',raw,8)
        assert raw[:8]==b'TH155INP'and pads==1 and len(raw)==16+frames*320
    clock=b'::Now <- 1000;NativeWindowHost.TimeMS <- function(){return Now;};NativeWindowHost.SleepMS <- function(ms){Now+=ms;};\n'
    exporter=''
    previous_replay=(bank/'replay/phase1.rep').read_bytes()if a.save_frame and(bank/'replay/phase1.rep').exists()else None
    if a.save_frame:
        exporter='\nlocal saveFile=NativeReplayHost.Save;NativeReplayHost.Save=function(handle,path,version,data){local ok=saveFile(handle,path,version,data);print("DUEL_SAVED_FILE "+json({path=path,saved=ok})+"\\n");return ok;};\nlocal next=AdvanceLocalBattle;::AdvanceLocalBattle=function(l,r,f){local result=next(l,r,f);if(DuelProbe.frame=='+str(a.save_frame)+'){local ok=replay.Save("phase1");print("DUEL_SAVE "+json({frame=DuelProbe.frame,saved=ok})+"\\n");}\nreturn result;};\n'
    (out/'exporter.nut').write_bytes(exporter.encode())
    entry=clock+(a.assets/'battle_host.nut').read_bytes()+JSON_SERIALIZER.encode()+source.replace('GPU_MODE',str(a.gpu).lower()).encode()+exporter.encode()
    (bank/'battle_host.nut').write_bytes(entry);(out/'entry.nut').write_bytes(entry);(out/'observer.nut').write_text(source,encoding='utf8');(out/'generator.py').write_bytes(Path(__file__).read_bytes())
    plan=dict(scope=__doc__,case=a.case,driver_sha256=sha(a.driver),manifest_sha256=sha(a.assets/'manifest.json'),fixture_sha256=pins,
        observer_sha256=sha(out/'observer.nut'),entry_sha256=sha(out/'entry.nut'),generator_sha256=sha(out/'generator.py'),
        target_families=a.targets,spell_attack=a.spell_attack,recording_save_frame=a.save_frame,exporter_sha256=sha(out/'exporter.nut'),original_clock='16ms/update',keyboard_and_physical_pad=True,actor_device_or_outcome_writes=False,full_resource_copy=False,workspace=str(a.workspace),producer=str(a.producer)if a.producer else None)
    write(out/'plan.json',plan);start=time.monotonic();error=None;timed_out=[];complete=False;policy=None;policy_steps=[]
    if a.producer:
        (out/'physical.bin').write_bytes(raw);cmd=[str(a.driver.resolve()),str(bank.resolve())]
        cmd+=['--offscreen','--physical-inputs',str((out/'physical.bin').resolve()),'--frames',str(frames),'--render-every','120']if a.gpu else[str((out/'physical.bin').resolve())]
        with(out/'stdout.txt').open('wb')as stdout,(out/'stderr.txt').open('wb')as stderr:run=subprocess.run(cmd,stdout=stdout,stderr=stderr,timeout=a.timeout)
        code=run.returncode;complete=True
    else:
        arrows=['left','down','up','down','up']if a.case in['kasen-owner-hit','doremy-owner-hit','jyoon-occult','jyoon-timeout','jyoon-owner-hit','jyoon-air-swap','koishi-auto','koishi-reinput','koishi-skill-hit','koishi-skill-auto','koishi-skill-manual']else['down','down','down','down','right']
        opening=make_inputs('vs_player',arrows,0,spell_arrows=['down','down']if a.case=='miko-spell'else[])+[bytes(256)]*240
        pad_navigation={}
        if a.case=='nitori-capture':
            moves=[i for i,k in enumerate(opening)if i>640 and any(k[j]for j in[200,203,205,208])]
            confirms=[i for i,k in enumerate(opening)if i>moves[-1]and k[44]]
            pad_navigation=dict(zip(moves[:2],[1,8]));pad_navigation[confirms[1]+12]=8
        if a.case=='kasen-owner-hit':
            moves=[i for i,k in enumerate(opening)if i>640 and any(k[j]for j in[200,203,205,208])]
            pad_navigation=dict(zip(moves[:3],[8]*3))
        if a.case.startswith('futo-'):
            first=next(i for i,k in enumerate(opening)if i>640 and k[208]);pad_navigation={first:8}
        if a.case=='mokou-health':
            moves=[i for i,k in enumerate(opening)if i>640 and any(k[j]for j in[200,203,205,208])]
            confirm=next(i for i,k in enumerate(opening)if i>moves[-1]and k[44])
            opening=opening[:confirm]+[bytes(256)]*91+opening[confirm:]
            pad_navigation=dict(zip(moves+[confirm],[1,1,8,8,8,8]))
        if a.case.startswith('hijiri-'):
            moves=[i for i,k in enumerate(opening)if i>640 and any(k[j]for j in[200,203,205,208])]
            pad_navigation=dict(zip(moves,[1,1,8,8]))
        if a.case=='udonge-san':
            moves=[i for i,k in enumerate(opening)if i>640 and any(k[j]for j in[200,203,205,208])]
            pad_navigation=dict(zip(moves,[8]*5));pad_navigation.update({moves[-1]+12:1,moves[-1]+24:1})
        if a.case=='sinmyoumaru-climax':
            moves=[i for i,k in enumerate(opening)if i>640 and any(k[j]for j in[200,203,205,208])]
            pad_navigation=dict(zip(moves[:4],[8]*4))
        if a.case.startswith('doremy-'):
            moves=[i for i,k in enumerate(opening)if i>640 and any(k[j]for j in[200,203,205,208])]
            pad_navigation=dict(zip(moves,[8]*5));pad_navigation[moves[-1]+12]=1
        if a.case in['miko-mantle','miko-spell']:
            moves=[i for i,k in enumerate(opening)if i>640 and any(k[j]for j in[200,203,205,208])]
            pad_navigation=dict(zip(moves[:2],[8]*2))
            if a.case=='miko-spell':pad_navigation.update(dict(zip(moves[-2:],[8]*2)))
        if a.case=='kokoro-emotion':
            moves=[i for i,k in enumerate(opening)if i>640 and any(k[j]for j in[200,203,205,208])]
            pad_navigation=dict(zip(moves[:2],[8]*2));pad_navigation[moves[-1]+12]=1
        if a.case.startswith('koishi-'):
            moves=[i for i,k in enumerate(opening)if i>640 and any(k[j]for j in[200,203,205,208])]
            pad_navigation=dict(zip(moves[:3],[8]*3));pad_navigation[moves[-1]+12]=1
        if a.case.startswith('jyoon-'):
            moves=[i for i,k in enumerate(opening)if i>640 and any(k[j]for j in[200,203,205,208])]
            pad_navigation=dict(zip(moves,[8]*5));pad_navigation[moves[-1]+12]=8;pad_navigation[moves[-1]+24]=1
        policy=Policy(len(opening),a.case,a.combat_frames,set(a.targets.split(',')),a.spell_attack);rows=[];mask=pmask=0;pad_down=0
        with(out/'stdout.txt').open('wb')as stdout,(out/'stderr.txt').open('wb')as stderr:
            child=subprocess.Popen([str(a.driver.resolve()),str(bank.resolve()),'-'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=stderr,bufsize=0)
            def deadline():
                if child.poll()is None:timed_out.append(True);child.kill()
            timer=threading.Timer(a.timeout,deadline);timer.start()
            try:
                child.stdin.write(b'TH155INP'+struct.pack('<II',0,1))
                for i in range(a.frames):
                    keys=bytearray(256);physical_pad=0
                    if i<len(opening):
                        keys=opening[i];physical_pad=16 if i>640 and keys[44]else 0
                        if a.case.startswith('kasen-')and a.case!='kasen-owner-hit'and i>640 and keys[208]and pad_down<3:
                            physical_pad=8;pad_down+=1
                        if i in pad_navigation:physical_pad=pad_navigation[i]
                        if a.case in['kasen-owner-hit','doremy-owner-hit','jyoon-occult','jyoon-timeout','jyoon-owner-hit','jyoon-air-swap','koishi-auto','koishi-reinput','koishi-skill-hit','koishi-skill-auto','koishi-skill-manual']and policy.slave_page and not policy.slave_moved:
                            keys=bytearray(256);keys[keyboard[b'right']]=128;policy.slave_moved=True
                        if(a.case in['kasen-owner-hit','udonge-san','sinmyoumaru-climax','jyoon-occult','jyoon-timeout','jyoon-owner-hit','jyoon-air-swap','koishi-auto','koishi-reinput','koishi-skill-hit','koishi-skill-auto','koishi-skill-manual']or a.case.startswith(('futo-','doremy-')))and policy.last_scene=='battle':keys=bytes(256);physical_pad=0
                    else:
                        for bit,scan in mapping:
                            if mask&bit:keys[scan]=128
                        physical_pad=pmask
                    data=bytearray(bytes(keys)+pad(physical_pad,padmap))
                    # A simultaneous keyboard/pad confirmation ties in retail's
                    # held-counter merger and selects keyboard. Join the pad
                    # independently with its otherwise unused system b5.
                    if i==600:
                        assert policy.last_scene=='select'and not any(keys)
                        data[256+32+5]=1
                    data=bytes(data);child.stdin.write(data)
                    line=child.stdout.readline();stdout.write(line);m=re.fullmatch(rb'DUEL_STEP (\d+) (.*)\r?\n',line)
                    if not m:break
                    assert int(m[1])==i+1;rows.append(data)
                    before_phase=policy.phase;feedback=policy.decide(json.loads(m[2]))
                    if policy.phase!=before_phase:policy_steps.append(dict(frame=i+1,before=before_phase,after=policy.phase))
                    if feedback is not None:mask,pmask=feedback
                    if policy.done:complete=True;break
            except Exception as e:error=str(e)
            finally:
                try:child.stdin.close()
                except BrokenPipeError:pass
                child.wait();timer.cancel()
        frames=len(rows);code=child.returncode;(out/'physical.bin').write_bytes(b'TH155INP'+struct.pack('<II',frames,1)+b''.join(rows))
    text=(out/'stderr.txt').read_text('cp932',errors='replace');states=[json.loads(l[11:])for l in text.splitlines()if l.startswith('DUEL_STATE ')];events=[json.loads(l[11:])for l in text.splitlines()if l.startswith('DUEL_EVENT ')]
    write(out/'states.json',states);write(out/'events.json',events);errors=re.findall(r'AN ERROR HAS OCCUR(?:E|RE)D \[([^\r\n]*)\]',text)
    window=json.loads((out/'stdout.txt').read_text())if a.gpu and code==0 else None
    updates=window['updates']if window else len((out/'stdout.txt').read_bytes().splitlines())
    checks=dict(exit_zero=code==0,no_VM_error=not errors,all_updates=updates==frames,completed_flow=complete and not error and not timed_out,
        title_teardown=bool(events)and events[-1]['scene']=='title'and events[-1]['live_count']==0,
        fixture_unchanged=all(sha(a.fixture/n)==h for n,h in pins.items()))
    if a.case=='kasen-owner-hit':
        hits=[e for e in events if e.get('kasen_object')and e.get('kasen_owner',{}).get('damage')]
        checks['actual_owner_hit_with_live_occult']=bool(hits)
        checks['occult_released_after_owner_hit']=bool(hits)and any(e['scene']=='battle'and e['frame']==hits[0]['frame']+1 and not e['kasen_object']and not e['kasen_shots']for e in events)
    if a.case=='udonge-san':
        changes=[e for e in events if 'udonge'in e];entered=next((e for e in changes if e['udonge']['mode']),None)
        checks['actual_SAN_mode_entered']=entered is not None
        checks['actual_SAN_mode_drained']=entered is not None and any(e['frame']>entered['frame']and not e['udonge']['mode']and e['udonge']['san']==0 for e in changes)
    if a.case=='sinmyoumaru-climax':
        rows=[e['sinmyoumaru']for e in events if 'sinmyoumaru'in e]
        checks['actual_hammer_player_latch']=any(r['hammer']and r['hammer']['latched']for r in rows)
        checks['actual_target_capture']=any(r['target_motion']==304 and not r['target_free']for r in rows)
    if a.case=='jyoon-occult':
        rows=[e['jyoon']for e in events if 'jyoon'in e];motions=[r['child']['motion']for r in rows if r['child']]
        checks['actual_shion_occult_entry']=5300 in motions
        checks['actual_shion_occult_swap']=5310 in motions
        checks['actual_active_occult_swap']=any(r['active']and r['child']and r['child']['motion']==5310 and r['owner_motion']==2502 for r in rows)
        checks['actual_shion_occult_reentry_and_exit']=sum(m==5300 and previous!=5300 for previous,m in zip([0]+motions[:-1],motions))>=2 and bool(rows)and not rows[-1]['active']
    if a.case=='jyoon-air-swap':
        rows=[e['jyoon']for e in events if 'jyoon'in e]
        checks['actual_air_occult_entry']=any(r['owner_motion']==2501 and r['active']and r['child']and r['child']['motion']==5300 for r in rows)
        checks['actual_air_active_swap']=any(r['owner_motion']==2502 and r['active']and r['child']and r['child']['motion']==5310 and r['child']['y']!=360 for r in rows)
    if a.case in ['jyoon-timeout','jyoon-owner-hit']:
        rows=[e['jyoon']for e in events if 'jyoon'in e]
        active=[r for r in rows if r['child']and r['child']['motion']==5300]
        checks['actual_occult_entry_and_return']=bool(active)and bool(rows)and rows[-1]['child']and rows[-1]['child']['motion']==5000 and not rows[-1]['active']
        checks['child_unharmed']=bool(active)and all(r['child']['life']==100 for r in active)and not any(r['child']and r['child']['motion']==5100 for r in rows)
        if a.case=='jyoon-timeout':
            checks['natural_timeout']=any(r['child']['take']==2 and r['child']['count']==75 for r in active)and not any(r['owner_damage']for r in rows)
        else:
            checks['isolated_owner_hit']=any(r['owner_damage']and r['child']and r['child']['life']==100 and r['child']['motion']==5300 and r['child']['count']<75 for r in rows)
    if a.case=='miko-mantle':
        miko_rows=[e['miko']for e in events if 'miko'in e]
        requested=sorted(map(int,a.targets.split(',')))if set(a.targets.split(','))<={'1','2'}else[1,2]
        checks['requested_mantle_choices']={m['style']for m in miko_rows}>=set(requested)
        checks['ordinary_mantle_timer_sentinel']=bool(miko_rows)and miko_rows[-1]['style']==requested[-1]and miko_rows[-1]['time']==1000
    if a.case=='miko-spell':
        target=int(a.targets);miko_states=[s for s in states if s['scene']=='battle'and 'miko'in s]
        casts=[s for s in miko_states if s['teams'][1]['motion']in [4030,4031]]
        checks['actual_selected_spell_variant']=bool(casts)and all(s['teams'][1]['motion']==(4031 if target else 4030)for s in casts)
        checks['actual_mantle_consumption']=bool(casts)and all(s['miko']['style']==0 and s['miko']['time']==0 for s in casts)and(target==0 or any(s['frame']<casts[0]['frame']and s['miko']['style']==target for s in miko_states))
        checks['natural_meter_declaration']=any(s['teams'][1]['sp']>=1000 and s['teams'][1]['spell_active']for s in miko_states)
    if a.case=='kokoro-emotion':checks['three_actual_emotions']={e['kokoro']['emotion']for e in events if 'kokoro'in e}>={0,1,2}
    if a.case=='koishi-auto':
        rows=[e['koishi']for e in events if 'koishi'in e]
        checks['actual_front_queue_profile']=any(r['present'][0]and r['kind'][0]==6 and r['level'][0]==30 and r['count'][0]==300 and r['pre'][0]==120 for r in rows)
        checks['two_actual_consumptions']=bool(rows)and rows[-1]['times'][0]>=2 and not rows[-1]['present'][0]
        consumed=[(x,y)for x,y in zip(rows,rows[1:])if y['times'][0]>x['times'][0]and not y['present'][0]]
        checks['actual_range_trigger']=any(x['pre'][0]==0 and x['count'][0]>1 and y['motion']==1230 for x,y in consumed)
        checks['actual_expiry_clear']=any(x['pre'][0]==0 and x['count'][0]==1 and y['motion']==0 for x,y in consumed)
    if a.case=='koishi-reinput':
        rows=[e['koishi']for e in events if 'koishi'in e]
        checks['actual_same_type_cancels']=any(x['kind'][0]==6 and x['count'][0]>1 and not y['present'][0]and y['kind'][0]==0 and x['times']==y['times']for x,y in zip(rows,rows[1:]))
        checks['actual_different_type_replaces']=any(x['kind'][0]==6 and y['kind'][0]==2 and x['present'][0]and y['present'][0]and y['count'][0]==300 and y['pre'][0]==120 for x,y in zip(rows,rows[1:]))
    if a.case=='nitori-capture':
        rows=[s for s in states if s['scene']=='battle']
        checks['nitori_second_spell_selected']=bool(rows)and all(s['nitori']['spell']==1 for s in rows)
        checks['actual_nitori_spell']=any(s['teams'][1]['motion']==4010 for s in rows)
        checks['actual_capture']=any(s['nitori']['object']and s['nitori']['object']['take']==4 and s['teams'][0]['motion']in [201,301]for s in rows)
    if a.case=='koishi-skill-hit':
        rows=[e['koishi']for e in events if 'koishi'in e]
        armed=next((r for r in rows if r['present'][2]and r['kind'][2]==150),None)
        checks['actual_dual_queue_armed']=armed is not None and armed['present'][0]and armed['kind'][0]==6
        checks['actual_skill_owner_hurt_clear']=armed is not None and any(r['life']<9999 and r['damage']==1 and not r['present'][2]and r['kind'][2]==0 and r['present'][0]and r['kind'][0]==6 for r in rows)
    if a.case=='koishi-skill-auto':
        rows=[e['koishi']for e in events if 'koishi'in e]
        checks['actual_skill_queue_armed']=any(r['present'][2]and r['kind'][2]==150 for r in rows)
        checks['actual_auto_bloom_motion']=any(r['motion']==3052 for r in rows)
        checks['owner_unhurt']=bool(rows)and all(r['life']==9999 and not r['damage']for r in rows)
    if a.case=='koishi-skill-manual':
        rows=[e['koishi']for e in events if 'koishi'in e]
        checks['actual_skill_queue_armed']=any(r['present'][2]and r['kind'][2]==150 for r in rows)
        checks['actual_manual_bloom_only']=any(r['motion']==3051 for r in rows)and not any(r['motion']==3052 for r in rows)
        checks['owner_unhurt']=bool(rows)and all(r['life']==9999 and not r['damage']for r in rows)
    if a.case.startswith('doremy-'):
        rows=[e['doremy']for e in events if 'doremy'in e]
        checks['actual_dream_charge_cap']=bool(rows)and max(r['charge']for r in rows)==100 and any(a['charge']==b['charge']==100 and len(b['stock'])==4 and {i['id']for i in b['items']if i['take']==5}-{i['id']for i in a['items']if i['take']==5}for a,b in zip(rows,rows[1:]))
        checks['actual_occult_dream_consumption']=any(a['charge']>=25 and b['charge']==a['charge']-25 and len(b['stock'])==len(a['stock'])-1 for a,b in zip(rows,rows[1:]))
        if a.case=='doremy-levels':checks['all_five_actual_hole_scales']={h['scale']for r in rows for h in r['holes']}=={1,2,2.5,3,3.5}
        if a.case=='doremy-owner-hit':
            checks['actual_occult_projectile_seen']=any(r['shots']for r in rows)
            checks['actual_owner_hit_and_hole_stopped']=any(r['owner']['damage']and any(h['stopped']for h in r['holes'])for r in rows)
    if a.producer:
        checks['frozen_states_exact']=states==json.loads((a.producer/'states.json').read_text());checks['frozen_events_exact']=events==json.loads((a.producer/'events.json').read_text())
    if 'selection_device_ids'in source:
        checks['separate_devices_joined']=any(s.get('selection_device_ids')==[-1,0]for s in states)
        battle_rows=[s for s in states if s['scene']=='battle']
        if a.case=='grab-control':
            locks=[s for s in battle_rows if s['teams'][0]['motion']==301 and s['teams'][1]['motion']==1802]
            checks['actual_grab_and_damage']=any(t['frame']>s['frame']and t['teams'][0]['life']<s['teams'][0]['life']for s in locks for t in battle_rows)
        if a.case=='spellA':checks['actual_protected_spell']=any(s['handler']and s['teams'][0]['motion']==4000 for s in battle_rows)
    if a.gpu:checks['gpu_no_missing']=window is not None and window['frames_with_missing_visuals']==0
    recording=None
    if a.save_frame:
        saves=[json.loads(l[10:])for l in text.splitlines()if l.startswith('DUEL_SAVE ')]
        saved_files=[json.loads(l[16:])for l in text.splitlines()if l.startswith('DUEL_SAVED_FILE ')]
        checks['recorder_save_confirmed']=saves==[dict(frame=a.save_frame,saved=True)]and len(saved_files)==1 and saved_files[0]['saved']
        if checks['recorder_save_confirmed']:
            saved_path=(bank/saved_files[0]['path'].lstrip('/\\')).resolve()
            assert saved_path.is_relative_to((bank/'replay').resolve())and saved_path.is_file()
            assert not(out/'recorded.rep').exists()
            # Archive the actual collision-resolved filename, not an older phase1.rep.
            shutil.move(str(saved_path),str(out/'recorded.rep'))
            from replay_info import read_tracks
            metadata,tracks=read_tracks((out/'recorded.rep').read_bytes())
            recording=dict(sha256=sha(out/'recorded.rep'),metadata=metadata,frames=[len(t)for t in tracks],original_save_path=saved_files[0]['path'])
            checks['two_real_tracks_saved']=len(tracks)==2 and len(tracks[0])==len(tracks[1])>0
            checks['recording_metadata_matches_selected']=metadata['master_name']==['marisa'if a.case in['kasen-owner-hit','doremy-owner-hit','jyoon-occult','jyoon-timeout','jyoon-owner-hit','jyoon-air-swap','koishi-auto','koishi-reinput','koishi-skill-hit','koishi-skill-auto','koishi-skill-manual']else'mamizou','nitori'if a.case=='nitori-capture'else'jyoon'if a.case.startswith('jyoon-')else'koishi'if a.case.startswith('koishi-')else'kokoro'if a.case=='kokoro-emotion'else'miko'if a.case in['miko-mantle','miko-spell']else'doremy'if a.case.startswith('doremy-')else'sinmyoumaru'if a.case=='sinmyoumaru-climax'else'udonge'if a.case=='udonge-san'else'futo'if a.case.startswith('futo-')else'hijiri'if a.case.startswith('hijiri-')else'mokou'if a.case=='mokou-health'else'kasen'if a.case.startswith('kasen-')else'marisa']
            first=next(s for s in states if s['scene']=='battle')
            checks['recording_covers_requested_update']=all(len(t)==a.save_frame-first['frame']+first['count']for t in tracks)
        if previous_replay is not None:(bank/'replay/phase1.rep').write_bytes(previous_replay)
    write(out/'policy-steps.json',policy_steps)
    report=dict(passed=all(checks.values()),checks=checks,errors=errors,policy_error=error,policy_phase=policy.phase if policy else None,frames=frames,elapsed_seconds=time.monotonic()-start,
        policy_killed=sorted(policy.killed)if policy else None,policy_spell_hit=policy.cast if policy else None,recording=recording,
        plan_sha256=sha(out/'plan.json'),physical_sha256=sha(out/'physical.bin'),window=window,original_process_or_pixels_compared=False,hit_acceptance_not_implied_by_flow=True)
    write(out/'report.json',report);lease.close();print(json.dumps({k:v for k,v in report.items()if k!='window'}));return 0 if report['passed']else 1


if __name__=='__main__':raise SystemExit(main())
