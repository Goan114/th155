"""Generate reproducible physical keyboard traces using existing stdin driver andread-only fight feedback.

By default the policy requests keys only. Explicit resource-refill and damage
multiplier options are declared test fixtures, not physical-only combat proofs.
Production AI,stage,scene andoutcomes remain untouched.
"""
import argparse,atexit,hashlib,json,re,shutil,struct,subprocess,threading,time
from pathlib import Path
from check_native_story_flow import ROOT,fixture_route,story_prefix,sha,write,profile_provenance
from native_ui_replay_fixture import overlay,fresh_output

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['assets','driver','fixture','output']:p.add_argument('--'+n,type=Path,required=True)
 p.add_argument('--route',required=True);p.add_argument('--frames',type=int,default=100000);p.add_argument('--timeout',type=int,default=360)
 p.add_argument('--approach-distance',type=int,default=125);p.add_argument('--melee-distance',type=int,default=150)
 p.add_argument('--policy',choices=['pursuit','zone'],default='pursuit')
 p.add_argument('--prefer-slave',action='store_true',help='Request the configured b3 possession key while the master isactive;normal OP/rules decide whether it switches.')
 p.add_argument('--vary-after-continue',action='store_true',help='Offset physical attack timing after actual Continues so a losing periodic input sequence isnotrepeated unchanged.')
 p.add_argument('--spell-policy',choices=['aligned-full','ready'],default='aligned-full',help='ready requestsordinary spells atoriginal master cost;game SP/cancel/state gates remain authoritative.')
 p.add_argument('--shion-survival',action='store_true',help='Request a rectangular graze route during original Shion motion5009;only reads actor position/motion and sends physical keys.')
 p.add_argument('--forced-spell-defense',action='store_true',help='During an original unlimited declaration,graze between affordable spell requests instead of starting vulnerable normal skills.')
 p.add_argument('--forced-spell-guard',action='store_true',help='With forced-spell-defense,request back guard and occasional X shots instead of continuous graze.')
 p.add_argument('--forced-spell-close',action='store_true',help='With forced-spell-defense,graze toward the boss and request spells atclose aligned range;use short melee between casts.')
 p.add_argument('--shion-barrier',action='store_true',help='Request neutral b4 Guard_Stance during Shion survival/forced defense;release before affordable spell pulses.')
 p.add_argument('--shion-dodge',action='store_true',help='Predict nearby enemy shot positions using read-only Foreach feedback andrequest one ofeight physical movement directions.')
 p.add_argument('--namazu-shooter',action='store_true',help='In actual Jyoon stg_mode, hold physical B for original automatic fire and pulse C for affordable spells, rather than ordinary close melee.')
 p.add_argument('--namazu-dodge',action='store_true',help='With namazu-shooter, use existing read-only shot prediction for physical evasion when threatened.')
 p.add_argument('--namazu-burst',action='store_true',help='Release physical B to recharge below50MP, resume at500MP; only shoot toward an aligned target to avoid wasting the original60-update recharge delay.')
 p.add_argument('--namazu-box-dodge',action='store_true',help='Predict the original Namazu5003 attack rectangles instead of treating its large body as a point.')
 p.add_argument('--namazu-lead',action='store_true',help='Aim physical movement at the boss intercept for original10-unit horizontal shots spawned25units above the player.')
 p.add_argument('--namazu-hit-window',action='store_true',help='Save MP/SP during the original shot-immunity mask; fire B-linked Shion shots when shootable without straight-shot alignment gating.')
 p.add_argument('--namazu-melee',action='store_true',help='During the final original boss phase, approach shootable/melee-vulnerable windows and pulse the actual STG A-combo instead of relying only on low-damage B fire.')
 p.add_argument('--namazu-reserve-spell',action='store_true',help='In STG mode withhold C until the final boss phase, then request it only when SP suffices and the boss accepts shots.')
 p.add_argument('--namazu-phase5-boxes',action='store_true',help='Include the experimental phase5 large-body predictor; omitted to preserve the earlier final-sword baseline.')
 p.add_argument('--namazu-phase5-melee',action='store_true',help='Use the original STG A combo during the preceding fish phase to preserve SP for the final phase.')
 p.add_argument('--debug-stg-resources',action='store_true',help='Explicit diagnostic only: refill own life/regain_life/MP/SP in the final STG phase. Excluded from normal route acceptance.')
 p.add_argument('--test-damage-multiplier',type=int,default=1,choices=range(1,101),help='Explicit final-STG ending-flow fixture; original enemy damage method receives a scaled argument. No resource refill.')
 p.add_argument('--avoid-jyoon-air-shot',action='store_true',help='Legacy input-policy option for reproducing historical captures; original2004 is a valid PAT footer alias after the parser fix.')
 p.add_argument('--prefix',type=Path,help='Replay a frozen physical prefix before requesting new keys;no captured game state is restored.')
 p.add_argument('--prefix-frames',type=int,help='Consume only this many updates of an existing frozen tape; source hash and exact used prefix remain recorded.')
 p.add_argument('--expected-difficulty',type=int,choices=range(5),help='Require the difficulty actually selected through physical menu input.')
 p.add_argument('--resource-cache',type=Path,default=ROOT/'sandbox/replay-worker',help='Shared immutable-resource workspace; each run is a cold process with the declared private profile.')
 p.add_argument('--fixture-proof',type=Path,help='Declare an edited private unlock fixture; not natural unlock evidence.')
 p.add_argument('--stop-after-namazu-mode-updates',type=int,default=0,help='End this input experiment after observed Jyoon OD mode updates; not a route-clear acceptance.')
 p.add_argument('--expected-initial-stage',type=int,help='Check the stage selected through original STORY UI.')
 p.add_argument('--expected-spell',type=int,choices=range(3),help='Check the spell selected through original STORY UI.')
 p.add_argument('--damage-scope',choices=['jyoon-final','story-route'],default='jyoon-final',help='Declared isolated damage test: original final Jyoon phase or all selected STORY fights.')
 p.add_argument('--test-player-damage-percent',type=int,choices=[0,100],default=100,help='Declared isolated test: incoming damage percentage, zero for scripted survival phases.')
 a=p.parse_args();assert 3290<a.frames<=200000
 assert not a.debug_stg_resources or (a.route=='jyoon' and a.namazu_shooter)
 assert a.test_player_damage_percent==100 or a.test_damage_multiplier>1
 assert a.test_damage_multiplier==1 or (not a.debug_stg_resources and (a.damage_scope=='story-route' or (a.route=='jyoon' and a.namazu_shooter)))
 assert a.prefix_frames is None or a.prefix is not None
 available,index,count=fixture_route(a.assets,a.fixture,a.route,a.expected_difficulty)
 opening=[]
 if not a.prefix:_,opening=story_prefix(index)
 from check_native_table import decode,data_only
 keyboard=data_only(decode(a.fixture/'system.dat'))[b'input'][b'key'][0]
 scanmap=[(bit,keyboard[name.encode()])for bit,name in [(1,'left'),(2,'right'),(4,'up'),(8,'down'),(16,'b0'),(32,'b1'),(64,'b2'),(128,'b3'),(256,'b4'),(1024,'b10')]]+[(2048,28)]
 if a.prefix:
  raw=a.prefix.read_bytes();assert raw[:8]==b'TH155INP'and struct.unpack_from('<I',raw,12)[0]==0
  source_frames=struct.unpack_from('<I',raw,8)[0];assert len(raw)==16+256*source_frames
  n=source_frames if a.prefix_frames is None else a.prefix_frames;assert 3290<=n<=source_frames and n<a.frames
  opening=[raw[16+256*i:16+256*(i+1)]for i in range(n)]
 output=fresh_output(a.output);output.mkdir();bank=output/'assets';resource_lease=None
 if a.resource_cache:
  from native_replay_workspace import Lease
  resource_lease=Lease(a.resource_cache,a.assets);atexit.register(resource_lease.close);bank=resource_lease.bank
  (output/'cache-helper.py').write_bytes((ROOT/'tools/native_replay_workspace.py').read_bytes())
  (output/'native-session.nut').write_bytes((bank/'native-session.nut').read_bytes())
 else:overlay(a.assets,bank)
 namazu_boxes=[];namazu_dream_boxes=[];namazu_pattern=None;blade_boxes=[];blade_pattern=None
 if a.namazu_box_dodge:
  from pat_timing import Reader
  extensions=json.loads((a.assets/'actor-script-extensions.json').read_text('utf8'))
  namazu_pattern=a.assets/extensions['pattern_files']['data/actor/namazu/namazu.pat']
  manifest=json.loads((a.assets/'manifest.json').read_text('utf8'))
  assert sha(namazu_pattern)==manifest[namazu_pattern.name]
  namazu_motions=Reader(namazu_pattern.read_bytes()).parse()
  for take in namazu_motions[5003]:
   assert all(k.boxes[2]==take.keys[0].boxes[2]for k in take.keys)
   assert all(b.kind==0 and b.angle==0 for b in take.keys[0].boxes[2])
   namazu_boxes.append([[b.half_width,b.half_height,b.x,b.y]for b in take.keys[0].boxes[2]])
  for take in namazu_motions[5002]:
   assert all(k.boxes[2]==take.keys[0].boxes[2]for k in take.keys)
   assert all(b.kind==0 and b.angle==0 for b in take.keys[0].boxes[2])
   namazu_dream_boxes.append([[b.half_width,b.half_height,b.x,b.y]for b in take.keys[0].boxes[2]])
  definitions=json.loads((a.assets/'actor-definitions.json').read_text('utf8'))
  blade_sha=definitions['sources']['data/actor/tenshi/tenshi.pat']['sha256']
  names=[n for n,h in manifest.items()if n.startswith('actor-pattern-')and h==blade_sha]
  assert len(names)==1
  blade_pattern=a.assets/names[0];assert sha(blade_pattern)==blade_sha
  for take in Reader(blade_pattern.read_bytes()).parse()[4978]:
   assert all(b.kind==0 and b.angle==0 for k in take.keys for b in k.boxes[2])
   blade_boxes.append([[[b.half_width,b.half_height,b.x,b.y]for b in k.boxes[2]]for k in take.keys])
 for n in ['system.dat','score.dat']:shutil.copyfile(a.fixture/n,bank/n)
 policy=r'''
local advance=AdvanceLocalBattle,frame=0,ended=false,entered=false,lastLog="",survivalCorner=0,observedDifficulty=-1,namazuUpdates=0,namazuFiring=true,lastStgMotion=-1,debugRefills=0;
local namazuBoxes=NAMAZU_BOXES;
local namazuDreamBoxes=NAMAZU_DREAM_BOXES;
local bladeBoxes=BLADE_BOXES;
local interceptY=function(p,q){
 local relative=10.0-q.va.x,flight=0.0;
 if(relative>0.0 && q.x>p.x+25.0)flight=(q.x-p.x-25.0)/relative;
 if(flight>90.0)flight=90.0;
 return q.y+q.va.y*flight+25.0;
};
// Foreach is inspected in native_actor_proc_group_vm.h/native_actor_proc_group.h:
// no pruning or member mutation. This callback only copies primitive shot data;
// it does not call actor actions,contacts,updates,randomness or callbacks.
local dodge=function(p,q,stg=false){
 local shots=[],px=p.x,py=p.y,feedbackError=null;
 local radarActors=0,radarNamazu=0;
 local named=(stg && "namazu"in q && q.namazu!=null)?q.namazu:null;
 local left=65.0,right=1215.0,top=65.0,bottom=655.0,speedX=8.0,speedY=8.0,goalX=320.0,goalY=360.0;
 if(stg){
  left=battle.corner_left+50.0;right=battle.corner_right-50.0;
  top=camera.camera2d.top+50.0;bottom=camera.camera2d.bottom-50.0;
  speedX=p.flag2.vx;speedY=p.flag2.vy;
  goalX=left+(right-left)*0.3;goalY=q.y;
  if(NAMAZU_LEAD)goalY=interceptY(p,q);
  else if("namazu"in q && q.namazu!=null)goalY=q.namazu.y;
  if(((NAMAZU_MELEE && battle.boss_spell.len()==1) || (NAMAZU_PHASE5_MELEE && battle.boss_spell.len()==2)) && (q.hit_state&1)!=0){goalX=q.x-150.0;goalY=q.y;}
  if(goalX<left)goalX=left;if(goalX>right)goalX=right;
  if(goalY<top)goalY=top;if(goalY>bottom)goalY=bottom;
 }
 // The original named large body is not in q.shot_actor. Observe that
 // existing actor directly; it follows the boss motion, not the ordinary
 // shot collection's lifetime or movement policy.
 if(stg && NAMAZU_BOX_DODGE && named!=null && ((NAMAZU_PHASE5_BOXES && named.motion==5002) || named.motion==5003)){
  local dream=named.motion==5002,boxes=dream?namazuDreamBoxes:namazuBoxes;
  local sx=dream?named.sx:1.0,sy=dream?named.sy:1.0;
  foreach(b in boxes[named.keyTake])shots.append([named.x+b[2]*sx*named.direction,named.y+b[3]*sy,
   q.va.x+(dream?named.va.x:0.0),q.va.y+(dream?named.va.y:0.0),b[0]*(sx<0?-sx:sx),b[1]*(sy<0?-sy:sy)]);
 }
 local addBlade=function(a){
  local c=cos(a.rz),s=sin(a.rz),scaled=a.keyTake<=1 || a.keyTake==5;
  local sx=scaled?a.sx:1.0,sy=scaled?a.sy:1.0;
  foreach(b in bladeBoxes[a.keyTake][a.keyFrame]){
   local cx=b[2]*sx,cy=b[3]*sy,wx=c*b[0]*sx,wy=s*b[1]*sy,hx=s*b[0]*sx,hy=c*b[1]*sy;
   local w=(wx<0?-wx:wx)+(wy<0?-wy:wy),h=(hx<0?-hx:hx)+(hy<0?-hy:hy);
   shots.append([a.x+(c*cx-s*cy)*a.direction,a.y+s*cx+c*cy,a.va.x,a.va.y,w,h]);
  }
 };
 q.shot_actor.Foreach(function(){try{local x=this.x-px,y=this.y-py;
  ++radarActors;if(this.motion==5003)++radarNamazu;
  if(stg && NAMAZU_BOX_DODGE && this.motion==4978){addBlade(this);}
  else if(stg && NAMAZU_BOX_DODGE && this.motion==5003){
   foreach(b in namazuBoxes[this.keyTake])shots.append([this.x+b[2]*this.direction,this.y+b[3],this.va.x,this.va.y,b[0],b[1]]);
  }else if(x*x+y*y<302500)shots.append([this.x,this.y,this.va.x,this.va.y]);}catch(error){feedbackError=error;}});
 // Retail Foreach intentionally suppresses callback errors. The controller
 // must surface its own read failures instead of silently using an empty radar.
 if(feedbackError!=null)throw "physical dodge feedback: "+feedbackError;
 if(stg && frame%240==0){
  print(format("BOT_NAMAZU_RADAR %d %d %d %d %d %d %.9g %.9g\n",frame,radarActors,radarNamazu,shots.len(),named==null?-1:named.motion,named==null?-1:named.keyTake,named==null?0.0:named.x,named==null?0.0:named.y));}
 local dirs=[[0,0,0],[-1,0,1],[1,0,2],[0,-1,4],[0,1,8],[-0.707,-0.707,5],[0.707,-0.707,6],[-0.707,0.707,9],[0.707,0.707,10]];
 local best=0,bestCost=1.0e30;
 foreach(d in dirs){local cost=d[2]==0?0.0:80.0;
  foreach(h in [4,12,24]){local x=px+p.va.x*2+d[0]*speedX*(h-2),y=py+p.va.y*2+d[1]*speedY*(h-2);
   if(x<left)cost+=(left-x)*2000;if(x>right)cost+=(x-right)*2000;
   if(y<top)cost+=(top-y)*2000;if(y>bottom)cost+=(y-bottom)*2000;
   cost+=(x-goalX)*(x-goalX)*0.001+(y-goalY)*(y-goalY)*(stg?0.02:0.004);
   foreach(s in shots){local dx=x-s[0]-s[2]*h,dy=y-s[1]-s[3]*h;
    if(s.len()==6){dx=(dx<0?-dx:dx)-s[4];dy=(dy<0?-dy:dy)-s[5];if(dx<0)dx=0;if(dy<0)dy=0;}
    local r=dx*dx+dy*dy;
    if(r<12100)cost+=(12100-r)*(30-h);}
   if(q.motion!=5009){local dx=x-q.x,dy=y-q.y,r=dx*dx+dy*dy;if(r<22500)cost+=(22500-r)*5;}
  }
  if(cost<bestCost){bestCost=cost;best=d[2];}
 }
 return [best,bestCost,shots.len()];
};
::FontRenderPacket=function(){return "[]";};
::AdvanceLocalBattle=function(l,r,f){Now+=16;++frame;advance(l,r,f);
 local keys=0,done=0,top=loop.GetCurrentScene();
 if(ed!=null && top==ed && story.name=="ROUTE")ended=true;
 if("title"in menu && top==menu.title && entered)done=ended?1:2;
 local active="story"in getroottable() && loop.env_stack.find(story)!=null;
 if(active){entered=true;if(story.name!="ROUTE")throw "adaptive input selected wrong scenario";}
 if(active && story.difficulty!=observedDifficulty){observedDifficulty=story.difficulty;
  print(format("BOT_DIFFICULTY %d %d %d\n",frame,config.difficulty.story,story.difficulty));
  print(format("BOT_SELECTION %d %s %d %d %d\n",frame,story.name,story.stage,story.difficulty,story.spell));
  if(EXPECT_DIFFICULTY>=0 && story.difficulty!=EXPECT_DIFFICULTY)throw "physical menu selected wrong difficulty";
  if(EXPECT_STAGE>=0 && story.stage!=EXPECT_STAGE)throw "physical menu selected wrong initial stage";
  if(EXPECT_SPELL>=0 && story.spell!=EXPECT_SPELL)throw "physical menu selected wrong spell";
 }
 if(active && "state"in battle && battle.state==8 && !talk.is_active){
  local t=battle.team[0],p=t.current,q=battle.team[1].current,dx=q.x-p.x,dy=q.y-p.y,ax=dx<0?-dx:dx,ay=dy<0?-dy:dy;
  if(DEBUG_STG_RESOURCES && t.master_name=="jyoon" && p==t.master && p.stg_mode && battle.boss_spell.len()==1){
   t.life=9999;t.regain_life=9999;t.mp=1000;t.mp_stop=0;t.sp=2000;++debugRefills;
   if(debugRefills==1 || frame%240==0)print(format("BOT_DEBUG_RESOURCES %d %d %d %d %d %d\n",frame,debugRefills,t.life,t.mp,t.sp,battle.team[1].life));
  }
  if(ay>30)keys=keys|(dy<0?4:8);
  if(POLICY_ZONE){if(ax<250)keys=keys|(dx<0?2:1);else if(ax>480)keys=keys|(dx<0?1:2);}
  else if(ax>APPROACH_DISTANCE)keys=keys|(dx<0?1:2);
  if(ax>(POLICY_ZONE?650:320))keys=keys|256;
  // Release/pulsebuttons through normal input processing;no actor calls.
  local inputTick=frame+(VARY_CONTINUE?37*story.continue_count:0),phase=inputTick%180;
  if(PREFER_SLAVE && t.current==t.master && t.op>0 && inputTick%180<3)keys=128;
  else if(SPELL_READY && (t.spell_active || t.sp>=t.sp_max) && inputTick%30<3)keys=96;
  else if(!SPELL_READY && t.spell_active && ax<700 && ay<90 && inputTick%120<3)keys=(keys&15)|96;
  else if(!SPELL_READY && !t.spell_active && t.sp>=t.sp_max2 && inputTick%240<3)keys=(keys&15)|96;
  else if(!POLICY_ZONE && ax<MELEE_DISTANCE && ay<75){if(inputTick%12<6)keys=keys|16;}
  else if(ay<80){if(phase<3 && ax<650)keys=(keys&15)|64;else if(inputTick%12<7)keys=keys|32;}
  local forcedDefense=FORCED_SPELL_DEFENSE && t.spell_active && t.spell_use_count<0;
  // Original break motion200 precedes ForceSpecialCall_Init. Do not spend
  // ordinary SP in that gap:negative-count casts retain the original SP gate.
  if((SHION_SURVIVAL && q==battle.team[1].master && battle.team[1].master_name=="shion" && (q.motion==5009 || q.motion==200)) || forcedDefense){
   local corners=[[300,180],[980,180],[980,540],[300,540]],c=corners[survivalCorner];
   local cx=c[0]-p.x,cy=c[1]-p.y;
   if(cx*cx+cy*cy<6400){survivalCorner=(survivalCorner+1)%4;c=corners[survivalCorner];cx=c[0]-p.x;cy=c[1]-p.y;}
   keys=256;if(cx>25)keys=keys|2;else if(cx< -25)keys=keys|1;
   if(cy>25)keys=keys|8;else if(cy< -25)keys=keys|4;
   if(forcedDefense && FORCED_SPELL_GUARD){keys=dx<0?2:1;if(inputTick%90<3)keys=keys|32;}
   if(forcedDefense && t.sp>=t.sp_max && inputTick%30<3)keys=96;
   if(forcedDefense && FORCED_SPELL_CLOSE){
    keys=0;if(ax>150)keys=(dx<0?1:2)|256;if(ay>35)keys=keys|(dy<0?4:8)|256;
    if(t.sp>=t.sp_max && ax<260 && ay<100 && inputTick%30<3)keys=96;
    else if(ax<180 && ay<80 && inputTick%12<6)keys=keys|16;
   }
   if(SHION_BARRIER){keys=256;if(forcedDefense && t.sp>=t.sp_max && inputTick%60<8)keys=inputTick%60>=4 && inputTick%60<7?96:0;}
   if(SHION_DODGE){local choice=dodge(p,q);keys=choice[0]==0?0:choice[0]|256;
    if(frame%240==0)print(format("BOT_DODGE %d %d %.9g %d\n",frame,choice[2],choice[1],choice[0]));
    if(forcedDefense){
     if(t.sp>=t.sp_max && inputTick%60<8)keys=inputTick%60>=4 && inputTick%60<7?96:0;
     else if(t.sp<t.sp_max && choice[1]<5000 && ay<80 && inputTick%60<3)keys=(keys&15)|32;
    }
   }
   if(frame%240==0){local count=(typeof q.flag5=="table" && "totalCount"in q.flag5)?q.flag5.totalCount:-1;
    print(format("BOT_SURVIVAL %d %d %d %d %.9g %.9g %d %d %d %d %d\n",frame,story.continue_count,count,t.life,p.x,p.y,keys,t.sp,t.spell_use_count,p.motion,q.motion));}
  }
  if(NAMAZU_SHOOTER && t.master_name=="jyoon" && p==t.master && p.stg_mode){
   // Original VS_NamazuMove callback: B>0 fires every shotCycle, C>0
   // casts Attack_SpellShot when SP allows. A is a separate melee action.
   // All movement and attacks still pass through the physical input driver.
   keys=32;
   if(ay>25)keys=keys|(dy<0?4:8);
   if(dx>500)keys=keys|2;else if(dx<250)keys=keys|1;
   // Hit/recovery actions reuse flag2. STG speed feedback exists only
   // while the original movement action owns its vx/vy table.
   local moving=typeof p.flag2=="table" && "vx"in p.flag2 && "vy"in p.flag2;
   if(NAMAZU_DODGE && moving){local choice=dodge(p,q,true);keys=32|choice[0];}
   if(NAMAZU_BURST){
    if(t.mp<50)namazuFiring=false;else if(t.mp>=500)namazuFiring=true;
    local aim= NAMAZU_LEAD?interceptY(p,q)-p.y:dy;
    if(!namazuFiring || q.x<=p.x || aim>100 || aim< -100)keys=keys&(~32);
   }
   local shootable=(q.hit_state&2)!=0;
   if(NAMAZU_HIT_WINDOW){if(namazuFiring && shootable)keys=keys|32;else keys=keys&(~32);}
   local meleePhase=(NAMAZU_MELEE && battle.boss_spell.len()==1) || (NAMAZU_PHASE5_MELEE && battle.boss_spell.len()==2);
   if(meleePhase && (q.hit_state&1)!=0 && dx> -40 && dx<350 && ay<150 && inputTick%12<6)keys=(keys&15)|16;
   local spellAllowed= !NAMAZU_RESERVE_SPELL || (battle.boss_spell.len()==1 && shootable);
   if(t.sp>=t.sp_max && inputTick%30<3 && (!NAMAZU_HIT_WINDOW || shootable) && spellAllowed)keys=(keys&15)|64;
   if(p.motion==4974 && lastStgMotion!=4974)print(format("BOT_STG_SPELL %d %d %d %d %d %.9g %.9g %.9g %.9g\n",frame,battle.boss_spell.len(),t.sp,t.life,battle.team[1].life,p.x,p.y,q.x,q.y));
   lastStgMotion=p.motion;
   if(frame%240==0){print(format("BOT_NAMAZU_FIGHT %d %d %d %d %d\n",frame,t.life,battle.team[1].life,p.motion,keys));
    local enabled=typeof p.flag5=="table" && "input"in p.flag5?(p.flag5.input?1:0):-1;
    print(format("BOT_STG_GATES %d %d %d %d %d %d %d %d\n",frame,q.motion,q.keyTake,q.flagState,q.hit_state,battle.enable_contact_test?1:0,p.wait_input?1:0,enabled));
    print(format("BOT_NAMAZU_RESOURCES %d %d %d %d %.9g %.9g %.9g %.9g\n",frame,t.mp,t.mp_stop,t.sp,p.x,p.y,q.x,q.y));
    if(moving)print(format("BOT_NAMAZU_BOUNDS %d %.9g %.9g %.9g %.9g %.9g %.9g\n",frame,battle.corner_left,battle.corner_right,camera.camera2d.top,camera.camera2d.bottom,p.flag2.vx,p.flag2.vy));}
  }
  if(AVOID_JYOON_AIR_SHOT && t.master_name=="jyoon" && p==t.master){
   if((keys&32) && !(keys&64) && p.centerStop*p.centerStop>1)keys=keys&(~32);
   if((keys&4) && p.command.rsv_k1>0)keys=keys&(~4);
  }
  if(frame%240==0){
   print(format("BOT_STOCK %d %d\n",frame,story.stock));
   print(format("BOT_FIGHT %d %d %d %d %d %.9g %.9g %.9g %.9g %d\n",frame,story.stage,story.continue_count,t.life,battle.team[1].life,p.x,p.y,q.x,q.y,keys));
   print(format("BOT_CONTEXT %d %d %d %s %s %s %s %s %d %d %d %d %d %d %d\n",
    frame,story.stage,battle.boss_spell.len(),t.master_name,t.slave_name,t.current==t.master?"master":"slave",
    battle.team[1].master_name,q==battle.team[1].master?"master":"slave",p.motion,q.motion,
    t.sp,t.sp_max,t.spell_use_count,t.spell_active?1:0,t.sp_max2));
  }
  if(NAMAZU_LIMIT>0 && story.stage==5 && story.difficulty==4 && t.master_name=="jyoon" && t.master.stg_mode){
   ++namazuUpdates;
   if(namazuUpdates==1 || namazuUpdates>=NAMAZU_LIMIT)print(format("BOT_NAMAZU %d %d\n",frame,namazuUpdates));
   if(namazuUpdates>=NAMAZU_LIMIT)done=3;
  }
 }else{
  if(frame%12<5)keys=64;
  if(frame%45==0)keys=16;
  if(ed!=null && top==ed && frame%90==0)keys=2048;
 }
 if(active){local log=story.stage+":"+story.continue_count+":"+battle.state;
  if(log!=lastLog){lastLog=log;print(format("BOT_STAGE %d %s %d %d %d\n",frame,story.name,story.stage,story.continue_count,battle.state));}}
 return format("BOT_STEP %d %d %d",frame,keys,done);
};
'''.replace('ROUTE',a.route).replace('POLICY_ZONE',str(a.policy=='zone').lower()).replace('PREFER_SLAVE',str(a.prefer_slave).lower()).replace('VARY_CONTINUE',str(a.vary_after_continue).lower()).replace('SPELL_READY',str(a.spell_policy=='ready').lower()).replace('SHION_SURVIVAL',str(a.shion_survival).lower()).replace('FORCED_SPELL_DEFENSE',str(a.forced_spell_defense).lower()).replace('FORCED_SPELL_GUARD',str(a.forced_spell_guard).lower()).replace('FORCED_SPELL_CLOSE',str(a.forced_spell_close).lower()).replace('SHION_BARRIER',str(a.shion_barrier).lower()).replace('SHION_DODGE',str(a.shion_dodge).lower()).replace('AVOID_JYOON_AIR_SHOT',str(a.avoid_jyoon_air_shot).lower()).replace('APPROACH_DISTANCE',str(a.approach_distance)).replace('MELEE_DISTANCE',str(a.melee_distance)).encode('ascii')
 policy=policy.replace(b'EXPECT_DIFFICULTY',str(a.expected_difficulty if a.expected_difficulty is not None else -1).encode('ascii'))
 policy=policy.replace(b'NAMAZU_SHOOTER',str(a.namazu_shooter).lower().encode('ascii'))
 policy=policy.replace(b'NAMAZU_DODGE',str(a.namazu_dodge).lower().encode('ascii'))
 policy=policy.replace(b'NAMAZU_BURST',str(a.namazu_burst).lower().encode('ascii'))
 policy=policy.replace(b'NAMAZU_BOX_DODGE',str(a.namazu_box_dodge).lower().encode('ascii'))
 policy=policy.replace(b'NAMAZU_BOXES',json.dumps(namazu_boxes).encode('ascii'))
 policy=policy.replace(b'NAMAZU_DREAM_BOXES',json.dumps(namazu_dream_boxes).encode('ascii'))
 policy=policy.replace(b'BLADE_BOXES',json.dumps(blade_boxes).encode('ascii'))
 policy=policy.replace(b'NAMAZU_LEAD',str(a.namazu_lead).lower().encode('ascii'))
 policy=policy.replace(b'NAMAZU_HIT_WINDOW',str(a.namazu_hit_window).lower().encode('ascii'))
 policy=policy.replace(b'NAMAZU_MELEE',str(a.namazu_melee).lower().encode('ascii'))
 policy=policy.replace(b'NAMAZU_RESERVE_SPELL',str(a.namazu_reserve_spell).lower().encode('ascii'))
 policy=policy.replace(b'NAMAZU_PHASE5_BOXES',str(a.namazu_phase5_boxes).lower().encode('ascii'))
 policy=policy.replace(b'NAMAZU_PHASE5_MELEE',str(a.namazu_phase5_melee).lower().encode('ascii'))
 policy=policy.replace(b'DEBUG_STG_RESOURCES',str(a.debug_stg_resources).lower().encode('ascii'))
 policy=policy.replace(b'NAMAZU_LIMIT',str(a.stop_after_namazu_mode_updates).encode('ascii'))
 policy=policy.replace(b'EXPECT_STAGE',str(a.expected_initial_stage if a.expected_initial_stage is not None else -1).encode('ascii'))
 policy=policy.replace(b'EXPECT_SPELL',str(a.expected_spell if a.expected_spell is not None else -1).encode('ascii'))
 clock=b'::Now <- 1000;NativeWindowHost.TimeMS <- function(){return Now;};NativeWindowHost.SleepMS <- function(ms){Now+=ms;};\n'
 from native_story_damage_test import script as damage_script,declaration as damage_declaration
 damage_fixture=b''
 if a.test_damage_multiplier!=1:
  damage_fixture=damage_script(a.test_damage_multiplier,a.damage_scope,a.test_player_damage_percent)
  policy=policy.replace(b'advance(l,r,f);',b'advance(l,r,f);endpointDamageApply(frame);')
 entry=clock+(a.assets/'battle_host.nut').read_bytes()+damage_fixture+policy
 (bank/'battle_host.nut').write_bytes(entry);(output/'entry.nut').write_bytes(entry);shutil.copyfile(Path(__file__),output/'generator.py')
 manifest=json.loads((bank/'manifest.json').read_text('utf8'))
 for n in ['battle_host.nut','system.dat','score.dat']:
  if n in manifest:manifest[n]=sha(bank/n)
 effective_manifest=output/'effective-manifest.json'if resource_lease else bank/'manifest.json'
 write(effective_manifest,manifest)
 plan=dict(route=a.route,available_routes=available,selected_index=index,stages=count,assets_manifest_sha256=sha(a.assets/'manifest.json'),effective_manifest_sha256=sha(effective_manifest),driver_sha256=sha(a.driver),entry_sha256=sha(output/'entry.nut'),generator_sha256=sha(Path(__file__)),
  fixture=str(a.fixture),fixture_sha256={n:sha(a.fixture/n)for n in ['system.dat','score.dat']},keyboard_only=not a.debug_stg_resources and a.test_damage_multiplier==1,physical_feedback_only=not a.debug_stg_resources and a.test_damage_multiplier==1,actor_or_outcome_writes=a.debug_stg_resources or a.test_damage_multiplier!=1,clock='16ms/update',producer_max_frames=a.frames)
 plan['damage_test']=damage_declaration(a.test_damage_multiplier,a.damage_scope,a.test_player_damage_percent)
 if damage_fixture:plan['damage_fixture_sha256']=hashlib.sha256(damage_fixture).hexdigest()
 plan['debug_resource_refill']=dict(enabled=a.debug_stg_resources,scope='Own final-STG team resources only',values=dict(life=9999,regain_life=9999,mp=1000,mp_stop=0,sp=2000),enemy_life_written=False,outcome_or_scene_written=False,normal_acceptance_allowed=not a.debug_stg_resources)
 plan['physical_policy']=dict(name=a.policy,approach_distance=a.approach_distance,melee_distance=a.melee_distance,prefer_slave=a.prefer_slave,vary_after_continue=a.vary_after_continue,spell_policy=a.spell_policy,shion_survival=a.shion_survival,forced_spell_defense=a.forced_spell_defense,forced_spell_guard=a.forced_spell_guard,forced_spell_close=a.forced_spell_close,shion_barrier=a.shion_barrier,shion_dodge=a.shion_dodge,avoid_jyoon_air_shot=a.avoid_jyoon_air_shot)
 plan['physical_keyboard_map']={str(bit):code for bit,code in scanmap}
 plan['expected_difficulty']=a.expected_difficulty
 plan['physical_policy']['namazu_shooter']=a.namazu_shooter
 plan['physical_policy']['namazu_dodge']=a.namazu_dodge
 plan['physical_policy']['namazu_burst']=a.namazu_burst
 plan['physical_policy']['namazu_box_dodge']=a.namazu_box_dodge
 plan['physical_policy']['namazu_lead']=a.namazu_lead
 plan['physical_policy']['namazu_hit_window']=a.namazu_hit_window
 plan['physical_policy']['namazu_melee']=a.namazu_melee
 plan['physical_policy']['namazu_reserve_spell']=a.namazu_reserve_spell
 plan['physical_policy']['namazu_phase5_boxes']=a.namazu_phase5_boxes
 plan['physical_policy']['namazu_phase5_melee']=a.namazu_phase5_melee
 if namazu_pattern:plan['physical_policy']['namazu_box_source']=dict(path=str(namazu_pattern),sha256=sha(namazu_pattern),rectangles=namazu_boxes,phase5_rectangles=namazu_dream_boxes,game_geometry_modified=False)
 if blade_pattern:plan['physical_policy']['blade_box_source']=dict(path=str(blade_pattern),sha256=sha(blade_pattern),motion=4978,rectangles_by_take_and_key=blade_boxes,game_geometry_modified=False,scaling='Original FitBoxfromSprite for takes0/1/5; rotation-only for barrage3/7.')
 plan['initial_profile_provenance']=profile_provenance(a.fixture_proof,a.fixture)
 plan['stop_after_namazu_mode_updates']=a.stop_after_namazu_mode_updates
 plan.update(expected_initial_stage=a.expected_initial_stage,expected_spell=a.expected_spell)
 plan['fight_context_columns']=['frame','stage','remaining_boss_phases','master','slave','current_role','enemy_master','enemy_role','motion','enemy_motion','sp','sp_max','spell_use_count','spell_active','sp_max2']
 if resource_lease:plan['resource_cache']=dict(path=str(a.resource_cache),plan_sha256=sha(a.resource_cache/'plan.json'),cold_process_per_run=True,battle_state_restored=False,immutable_manifest_not_modified=True)
 if a.prefix:plan['frozen_prefix']=dict(path=str(a.prefix),sha256=sha(a.prefix),frames=len(opening),source_frames=source_frames,used_rows_sha256=hashlib.sha256(b''.join(opening)).hexdigest())
 write(output/'plan.json',plan);rows=[];mask=0;done=0;timed_out=[];command=[str(a.driver.resolve()),str(bank.resolve()),'-'];started=time.monotonic()
 with(output/'stderr.txt').open('wb')as err,(output/'stdout.txt').open('wb')as trace:
  child=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,bufsize=0)
  plan.update(command=command,owned_pid=child.pid);write(output/'plan.json',plan)
  def deadline():
   if child.poll()is None:timed_out.append(True);child.kill()
  timer=threading.Timer(a.timeout,deadline);timer.start()
  try:
   child.stdin.write(b'TH155INP'+struct.pack('<II',0,0))
   for index in range(a.frames):
    if index<len(opening):row=opening[index]
    else:
     row=bytearray(256)
     for bit,code in scanmap:
      if mask&bit:row[code]=128
     row=bytes(row)
    try:child.stdin.write(row)
    except BrokenPipeError:break
    line=child.stdout.readline();trace.write(line)
    match=re.fullmatch(rb'BOT_STEP (\d+) (\d+) (\d+)\r?\n',line)
    if not match:break
    assert int(match[1])==index+1;rows.append(row);mask=int(match[2]);done=int(match[3])
    if done:break
  finally:
   try:child.stdin.close()
   except BrokenPipeError:pass
   child.wait();timer.cancel()
 physical=output/'physical.bin';physical.write_bytes(b'TH155INP'+struct.pack('<II',len(rows),0)+b''.join(rows))
 text=(output/'stderr.txt').read_text('cp932',errors='replace');errors=re.findall(r'AN ERROR HAS OCCUR(?:E|RE)D \[([^\r\n]*)\]',text)
 mode_logs=[list(map(int,v))for v in re.findall(r'^BOT_NAMAZU (\d+) (\d+)$',text,re.M)]
 mode_complete=done==3 and a.stop_after_namazu_mode_updates>0 and bool(mode_logs)and mode_logs[-1][1]>=a.stop_after_namazu_mode_updates
 r=dict(passed=child.returncode==0 and (done==1 or mode_complete) and not errors and not timed_out,exit_code=child.returncode,errors=errors,frames=len(rows),route=a.route,done=done,timed_out=bool(timed_out),elapsed_seconds=time.monotonic()-started,physical_sha256=sha(physical),plan_sha256=sha(output/'plan.json'),
  fixture_unchanged=all(sha(a.fixture/n)==plan['fixture_sha256'][n]for n in ['system.dat','score.dat']),native_replay_validation_required=True,physical_input_only=True,game_or_actor_state_writes=False,original_states_or_pixels_compared=False)
 r['observed_difficulties']=[list(map(int,v))for v in re.findall(r'^BOT_DIFFICULTY (\d+) (\d+) (\d+)$',text,re.M)]
 r['expected_difficulty']=a.expected_difficulty
 r['initial_story_selection']=[dict(frame=int(f),route=name,stage=int(stage),difficulty=int(diff),spell=int(spell))for f,name,stage,diff,spell in re.findall(r'^BOT_SELECTION (\d+) (\w+) (\d+) (\d+) (\d+)$',text,re.M)]
 initial_stage=r['initial_story_selection'][0]['stage']if r['initial_story_selection']else None
 r.update(natural_route_complete=done==1 and initial_stage==0,checkpoint_to_ending_complete=done==1 and initial_stage is not None and initial_stage>0,
  namazu_mode_input_experiment_complete=mode_complete,namazu_mode_observations=mode_logs)
 if a.expected_difficulty is not None:r['passed']=r['passed']and bool(r['observed_difficulties'])and all(v[1:]==[a.expected_difficulty]*2 for v in r['observed_difficulties'])
 post=output/'post-profile';post.mkdir()
 for n in ['system.dat','score.dat']:shutil.copyfile(bank/n,post/n)
 r['post_profile_sha256']={n:sha(post/n)for n in ['system.dat','score.dat']}
 if a.debug_stg_resources:
  r.update(debug_checkpoint_to_ending_complete=r['passed']and done==1,debug_resource_refill_enabled=True,debug_refill_samples=[list(map(int,m))for m in re.findall(r'^BOT_DEBUG_RESOURCES (\d+) (\d+) (\d+) (\d+) (\d+) (\d+)$',text,re.M)],passed=False,natural_route_complete=False,checkpoint_to_ending_complete=False,physical_input_only=False,game_or_actor_state_writes=True,native_replay_validation_required=False,diagnostic_replay_validation_required=True)
 if a.test_damage_multiplier!=1:
  r.update(endpoint_flow_complete=r['passed']and done==1,damage_test_multiplier=a.test_damage_multiplier,unmodified_combat_accepted=False,passed=False,natural_route_complete=False,checkpoint_to_ending_complete=False,physical_input_only=False,game_or_actor_state_writes=True,native_replay_validation_required=False,damage_fixture_GPU_replay_required=True)
 if resource_lease:
  assert sha(bank/'manifest.json')==plan['assets_manifest_sha256']
  resource_lease.close()
 write(output/'report.json',r);print(json.dumps(r));return 0 if r['passed']or r.get('debug_checkpoint_to_ending_complete',False)or r.get('endpoint_flow_complete',False)else 1
if __name__=='__main__':raise SystemExit(main())
