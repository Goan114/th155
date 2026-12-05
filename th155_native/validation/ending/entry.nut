::Now <- 1000;NativeWindowHost.TimeMS <- function(){return Now;};NativeWindowHost.SleepMS <- function(ms){Now+=ms;};
// Normal play follows the boot/title/select scene stack. Bounded replay
// diagnostics retain their explicitly prepared replay-battle-entry module.
dofile("/boot_host.nut");

local endpointDamageTeam=null,endpointDamageWrapper=null;
local endpointDamageApply=function(frame){
 if(!("story"in getroottable()) || loop.env_stack.find(story)==null ||
    !("team"in battle) || battle.team==null || battle.team.len()!=2 ||
    battle.state!=8 || battle.boss_spell.len()!=1 ||
    battle.team[0].master_name!="jyoon" || !battle.team[0].master.stg_mode)return;
 local target=battle.team[1];
 if(endpointDamageTeam!=null && endpointDamageTeam.ref()==target)return;
 local original=target.SetDamage;
 if(original.getinfos().name!="SetDamageBoss")throw "damage fixture requires original SetDamageBoss";
 endpointDamageWrapper=function(damage,disable_ko=false){
  local before=this.life,scaled=damage*100;
  local result=original.call(this,scaled,disable_ko);
  print(format("ENDPOINT_TEST_DAMAGE %.9g %.9g %d %d %d\n",damage.tofloat(),scaled.tofloat(),before,this.life,disable_ko?1:0));
  return result;
 };
 target.SetDamage=endpointDamageWrapper;endpointDamageTeam=target.weakref();
 print(format("ENDPOINT_TEST_INSTALL %d %d\n",frame,100));
};

local advance=AdvanceLocalBattle,frame=0,previous="",lastStage=-1,attempt=1,wasEnding=false,hooked=false,gpu=true,serialize=FontRenderPacket,stagePlayers={};
::FontRenderPacket=function(){return gpu && (frame%240==0 || frame==59642)?serialize():"[]";};
local json;json=function(v){local t=typeof v;if(t=="null")return "null";if(t=="bool")return v?"true":"false";
 if(t=="integer")return v.tostring();
 if(t=="float"){local n=v.tostring();return n.find("nan")!=null || n.find("inf")!=null?"{\"$float\":\""+n+"\"}":n;}
 if(t=="string")return "\""+v+"\"";
 local s=t=="array"?"[":"{",comma="";foreach(k,x in v){s+=comma+(t=="array"?"":"\""+k+"\":")+json(x);comma=",";}return s+(t=="array"?"]":"}");};
local traceHook=function(event,source,line,name){
 if(frame<0 || frame>0 || !("team"in battle) || battle.team==null)return;
 local c=battle.team[0].current,info=getstackinfos(2);if(c==null)return;
 if(info!=null && "this"in info.locals && info.locals["this"]!=c)return;
 if(event==108 && !((line>=630 && line<=780) || (line>=1620 && line<=1720)))return;
 print("STORY_VM_CALL "+json({frame=frame,event=event,line=line,name=name,motion=c.motion,take=c.keyTake,key=c.keyFrame,
  vx=c.va.x,vy=c.va.y,count=c.count,label=c.stateLabel==null?null:c.stateLabel.getinfos().name,key_action=typeof c.keyAction})+"\n");
};
::AdvanceLocalBattle=function(l,r,f){Now+=16;++frame;if(0>0 && frame==0)setdebughook(traceHook);local packet=advance(l,r,f);endpointDamageApply(frame);if(0>0 && frame==0)setdebughook(null);
 if(!hooked && "story"in getroottable()){
  hooked=true;local observe=function(name,original){return function(...){
   print("STORY_CALL "+json({frame=frame,method=name,stage=story.stage,attempt=attempt,name=story.name})+"\n");local args=[this];args.extend(vargv);return original.acall(args);
  };};
  foreach(name in ["NextStage","Continue","BeginEnding"])story[name]=observe(name,story[name]);
 }
 if("story"in getroottable() && story.name!=null){
  local top=loop.GetCurrentScene(),active=loop.env_stack.find(story)!=null;
  if(active && story.stage==0 && lastStage>0){++attempt;wasEnding=false;}
  lastStage=story.stage;
  local s={frame=frame,name=story.name,difficulty=story.difficulty,stage=story.stage,stock=story.stock,continues=story.continue_count,depth=loop.env_stack.len(),attempt=attempt,
   scene_story=top==story,scene_ending=top==ed,scene_title=top==menu.title,talk_active=talk.is_active,talk_line=talk.current_line};
  if(active)foreach(k in ["count","state","demoCount","time","enable_contact_test"])if(k in battle)s[k] <- battle[k];
  s.phase_count <- (active && "boss_spell"in battle && battle.boss_spell!=null)?battle.boss_spell.len():-1;
  local stageKey=attempt+":"+story.stage;
  local key=stageKey+":"+story.stock+":"+s.phase_count+":"+("state"in s?s.state:-1)+":"+s.talk_active+":"+s.depth+":"+s.scene_ending+":"+s.scene_title;
  local record=frame%240==0 || frame==59642 || key!=previous;
  s.teams <- [];
  if(::stage!=null && "background"in ::stage && "id"in ::stage.background)s.background_id <- ::stage.background.id;
  if(active && "team"in battle && battle.team!=null)foreach(t in battle.team)if(t!=null){
   local x={};foreach(k in ["master_name","slave_name","life","life_max","sp","sp_max","sp_max2","spell_active","spell_use_count","op"])if(k in t)x[k] <- t[k];
   if(t.current!=null){local c=t.current;x.actor <- {id=c.id,motion=c.motion,take=c.keyTake,x=c.x,y=c.y,center=c.centerStop,hitstop=c.hitStopTime,role=c==t.master?"master":c==t.slave?"slave":"unknown"};
    if(record){x.actor.velocity <- [c.va.x,c.va.y,c.va.z];
    foreach(k in ["freeMap","flagState","dashCount","slideCount","cancelLV","isVisible","count","baseGravity","baseSlideSpeed","centerY","centerStopCheck","stg_mode","wait_input","airSlide","flag1","flag2","flag3","flag4"])if(k in c){local value=c[k],kind=typeof value;if(kind=="integer" || kind=="float" || kind=="bool")x.actor[k] <- value;}
    x.actor.center_function <- c.CenterUpdate.getinfos().name;
    if(c.stateLabel!=null){local info=c.stateLabel.getinfos();x.actor.state_label <- {name=info.name,source=("src"in info)?info.src:null};}}
   }
   s.teams.append(x);
  }
  if(!(stageKey in stagePlayers) && s.teams.len()==2 && "actor"in s.teams[0]){
   local ids=[];foreach(t in battle.team)foreach(role in ["master","slave"])if(t[role]!=null)ids.append(t[role].id);stagePlayers[stageKey] <- ids;
  }
  if(record){previous=key;print("STORY_FLOW "+json(s)+"\n");}
  if(frame==59642){local live={};foreach(a in NativeActorHost.LiveActors())live[a.id] <- a;local old=[];
   foreach(index,ids in stagePlayers)if(!active || index!=stageKey)foreach(id in ids){local a=(id in live)?live[id]:null;old.append({stage=index,id=id,exists=a!=null,attached=a==null?false:a.group_attached,rendered=a==null?false:a.render_connected});}
   print("STORY_OLD_PLAYERS "+json(old)+"\n");
   if(false && active && s.teams.len()==2){local c=battle.team[0].current,files=[];
    foreach(name in ["stateLabel","subState","CenterUpdate","SlideUp","MainLoopCount","Update_Normal"])
     if(name in c && c[name]!=null && typeof c[name]=="function" && !c[name].getinfos().native){local file="observed-"+name+".bin";writeclosuretofile(file,c[name]);files.append(file);}
    if(c.keyAction!=null && c.keyTake<c.keyAction.len() && c.keyAction[c.keyTake]!=null){writeclosuretofile("observed-keyAction.bin",c.keyAction[c.keyTake]);files.append("observed-keyAction.bin");}
    print("STORY_CLOSURES "+json(files)+"\n");
   }
  }
 }
 return gpu?packet:format("STORY_STEP %d",frame);
};
