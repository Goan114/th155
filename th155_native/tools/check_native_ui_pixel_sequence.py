"""Cold native UI replay of captured effective inputs and original script clocks.

Supply initial effect seed, input fixture and clock results. Optional
--replay-op-visits/--replay-cursor-visits pair captured callback counts
for diagnosis only. --replay-cursor-order pairs task order on target changes.
--replay-select-order pairs the first task visit on entry. SELECT telemetry
is required for selection acceptance. CRT and effect traces remain separate.
--serial-effects requires a serial reference and preserves actual RNG draws.
No mid-session state/particle restoration or captured render rows are used.
"""
import math
import argparse,hashlib,json,struct,subprocess,re,os
from collections import Counter
from contextlib import closing
from itertools import zip_longest
from pathlib import Path
from native_replay_workspace import Lease,PRIVATE
from check_native_table import decode,data_only
from read_present_timeline import decode as read_timeline
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def clock_request_counts(clocks,calls,completed):
 # One extra request shifts every later ordinal in a sequential clock tape.
 # Count requests separately, including an attempted read past the tape.
 # Do not treat the remaining reference tail as missed after an early exit.
 expected=Counter(r[0]+1 for r in clocks)
 actual=Counter(frame for index,frame in calls)
 stop=max(completed,max(actual,default=0))
 differences=[dict(frame=i,original=expected[i],native=actual[i])for i in range(1,stop+1)if expected[i]!=actual[i]]
 return dict(clock_request_frames_observed=stop,clock_request_count_mismatch_frames=len(differences),
             first_clock_request_count_differences=differences[:12],clock_requests_past_tape=max(0,len(calls)-len(clocks)))

def cursor_order(timeline,visits):
 # A target can be changed on either side of the cursor's task during
 # scene transitions. Infer only the ordering bit, never assign a field.
 before=[];after=[]
 for i,(old,new) in enumerate(zip(timeline,timeline[1:]),2):
  if visits[i]!=1 or not all('cursor_target_x'in r for r in (old,new)):continue
  axes=[a for a in ('x','y') if old['cursor_target_'+a]!=new['cursor_target_'+a]]
  if not axes:continue
  # Entering the music room can reset X directly while Y continues
  # interpolating. Use each informative axis and require agreement.
  orders=set()
  for axis in axes:
   def distance(target):
    return abs(new['cursor_'+axis]-(.8*old['cursor_'+axis]+.2*target['cursor_target_'+axis]))
   early,late=distance(old),distance(new)
   if min(early,late)<=.001<max(early,late):orders.add(early<late)
  if not orders:continue
  assert len(orders)==1,('Contradictory cursor order',i)
  (before if orders.pop()else after).append(i)
 return before,after

def story_visit(original,trace,step):
 # The title-to-story transition changes the UI phase from title to
 # unclassified. Confirm the task birth in the native trace as well.
 birth,=[i+1 for i in range(1,step) if trace[i-1][1]=='1' and trace[i][1]=='0']
 # Before the first team change the emblem rotates by a decaying increment.
 # Use the orientation only to distinguish 0 vs 1 first-tick callbacks.
 # Do not copy transforms, animation counters or any framebuffer values.
 raw=(original/'reference/story-route/draw/draw-constants.bin').read_bytes()
 assert raw[:8]==b'TH155CBC'
 pos=8;angles=[]
 while pos<len(raw):
  _,length=struct.unpack_from('<2I',raw,pos);pos+=8
  if length>=64:
   m=struct.unpack_from('<16f',raw,pos)
   x,y=m[0]*640,-m[1]*360
   if abs(math.hypot(x,y)-1.5)<1e-5:angles.append(math.atan2(y,x))
  pos+=length
 assert pos==len(raw) and len(angles)>=2
 angle=0.;speed=.005;matches=[]
 for i in range(step-birth+2):
  if i>=step-birth and all(abs(a-angle)<1e-5 for a in angles):matches.append(i-(step-birth))
  angle+=speed
  if speed>.002:speed*=.95
 assert len(matches)==1,('Ambiguous story entry',birth,step,angles)
 return {birth:matches[0]}

def practice_visit(original,first,step):
 # The panel enters with a 20-tick quadratic slide. Infer one dispatch
 # bit from the title and first label, never assign their matrices.
 raw=(original/'reference/practice-pause/draw/draw-constants.bin').read_bytes()
 assert raw[:8]==b'TH155CBC'
 pos=8;positions=set()
 while pos<len(raw):
  _,length=struct.unpack_from('<2I',raw,pos);pos+=8
  if length>=64:
   m=struct.unpack_from('<16f',raw,pos)
   if abs(m[0]-1/640)<1e-8 and abs(m[5]+1/360)<1e-8:
    positions.add((round(640*(1+m[12]),3),round(360*(1-m[13]),3)))
  pos+=length
 assert pos==len(raw)
 if step-first>=20:return {}
 matches=[]
 for ran in (0,1):
  dx=-4*max(0,20-(step-first)-ran)**2
  if (448+dx,64)in positions and (400+dx,160)in positions:matches.append(ran)
 assert len(matches)==1,'Cannot infer practice entry dispatch'
 return {first:matches[0]}

def logic_trace(lines,text,frames):
 # Reconstruct the CRT state from observed srand inputs and rand results.
 # The retail observer reads it independently at Present, never at replay.
 states={int(i):int(x) for i,x in (l.split()[1:] for l in lines if l.startswith('LOGIC ')) if int(i)<=frames}
 assert set(states)==set(range(1,frames+1))
 observed=[tuple(map(int,l.split()[1:])) for l in text.splitlines() if l.startswith('UI_CRT_STATE ')]
 if observed:
  assert [i for i,_ in observed]==list(range(1,frames+1)), 'Incomplete native CRT trace'
  diff=[[i,states[i],v] for i,v in observed if states[i]!=v]
  return dict(steps=frames,source='native CRT state after each update',mismatches=len(diff),first=diff[:4],
              seeds=[list(map(int,l.split()[1:])) for l in text.splitlines() if l.startswith('CRT_SEED ')],
              state_sha256=hashlib.sha256(b''.join(struct.pack('<I',v)for _,v in observed)).hexdigest())
 events=[l.split() for l in text.splitlines() if l.startswith(('CRT_SEED ','CRT_RAND '))]
 expected=1;step=1;values=[];seeds=[];draws=0
 for label,t,v in events:
  t=int(t);v=int(v)
  assert step<=t<=frames
  values.extend([expected]*(t-step));step=t
  if label=='CRT_SEED':
   expected=v&0xffffffff;seeds.append([t,expected])
  else:
   expected=(expected*214013+2531011)&0xffffffff;draws+=1
   assert (expected>>16)&32767==v
 values.extend([expected]*(frames+1-step))
 diff=[[i,states[i],v]for i,v in enumerate(values,1)if states[i]!=v]
 return dict(steps=frames,draws=draws,seeds=seeds,mismatches=len(diff),first=diff[:4])

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--original',type=lambda v:Path(v).resolve(),required=True)
 p.add_argument('--output',type=lambda v:Path(v).resolve(),required=True)
 p.add_argument('--host-override',action='append',type=lambda v:Path(v).resolve(),default=[])
 p.add_argument('--driver',type=lambda v:Path(v).resolve(),default=ROOT/'bin/th155-input.exe')
 p.add_argument('--serial-effects',action='store_true')
 p.add_argument('--through',help='End at this actual Present, excluding subsequent inputs and clock calls.')
 p.add_argument('--next-gauge-first-visit',type=int,choices=[0,1],help='Pair the next stage gauge task on registration only.')
 p.add_argument('--postfight-load',action='append',nargs=2,metavar=('PORTRAIT','EXTRA_UPDATES'),default=[],
                help='Diagnostic only. Pair first post-fight portrait completion times, without changing animation data.')
 p.add_argument('--result-load-delay',action='store_true',help='Pair the later of the two observed portrait load batches with a one-update delay.')
 p.add_argument('--replay-story-order',action='store_true',help='Pair only the story animation task birth visit using the first team emblem angle.')
 p.add_argument('--replay-practice-order',action='store_true',help='Pair the first practice menu task visit during its entry slide.')
 p.add_argument('--replay-select-order',action='store_true',help='Pair only the first visit of a newly registered character-select task. Requires per-Present SELECT telemetry.')
 p.add_argument('--replay-cursor-order',action='store_true',help='Pair cursor task order on target changes without assigning fields. Requires --replay-cursor-visits.')
 p.add_argument('--shift',type=int,default=0)
 p.add_argument('--replay-cursor-visits',action='store_true',help='Controlled cursor callback-count pairing only; never assign cursor fields.')
 p.add_argument('--replay-op-visits',action='store_true',help='Controlled callback schedule pairing only; not natural task-order acceptance.')
 a=p.parse_args()
 out=a.output
 assert out.is_relative_to(ROOT/'artifacts');out.mkdir()
 original=json.loads((a.original/'reference/capture.json').read_text('utf8'));lines=(a.original/'ui-present.tsv').read_text().splitlines();trace=[l.split()[1:]for l in lines if l.startswith('UI ')];assert len(trace)>=2 and [int(r[0])for r in trace]==list(range(len(trace))) and all(int(r[11])==1 for r in trace)
 seed=original['initial_effect_seed'];assert seed is not None and original['initial_pool_count']==24
 if a.replay_cursor_order:assert a.replay_cursor_visits
 if a.through:
  names=[r['name']for r in original['cases']]
  original['cases']=original['cases'][:names.index(a.through)+1]
 last=a.original/'reference'/original['cases'][-1]['name']/'draw/script-clock.bin';clock=last.read_bytes();assert clock[:8]==b'TH155CLK';n,stride,overflow,installed=struct.unpack_from('<4I',clock,8);assert stride==24 and not overflow and installed
 clocks=list(struct.iter_unpack('<6I',clock[24:]));assert len(clocks)==n
 cases={}
 for case in original['cases']:
  name=case['name'];d=a.original/'reference'/name/'draw';timeline=read_timeline(d/'present-timeline.bin')['rows'];target=timeline[-1]['present']+1+a.shift
  assert target not in cases and 1<=target<=len(trace);cases[target]=name
 trace=trace[:max(cases)]
 op_counts=Counter(r[0]+1 for r in clocks if r[2]==1)
 assets=ROOT/'build/prepared-resources';work=ROOT/'sandbox/replay-worker';bank=work/'assets';fixture=ROOT/'profiles/default';keys=next(k for k in data_only(decode(fixture/'system.dat'))[b'input'][b'key']if all(0<=k[n]<256 for n in [b'b0',b'down']))
 rows=[]
 # Escape aliases cancel in input_all, but battle reads the physical key.
 # The practice route sends Escape once, then X to resume.
 practice='practice-pause'in cases.values()
 story='story-difficulty'in cases.values()
 local_vs='vs-result'in cases.values()
 ending='story-ending' in cases.values()
 score=ROOT/'validation/ending/score.dat' if (a.original/'checkpoint.sha256').exists() else fixture/'score.dat'
 if score!=fixture/'score.dat':
  assert story and (a.original/'checkpoint.sha256').read_text()==sha(score)
 escape=None
 for r in trace:
  values=list(map(int,r[12:]));assert len(values)==14;bits=bytearray(256);x,y=values[:2]
  for active,key in [(x<0,b'left'),(x>0,b'right'),(y<0,b'up'),(y>0,b'down')]+[(values[2+i]>0,('b'+str(i)).encode())for i in range(6)]:
   if active:bits[keys[key]]=128
  if values[12]>0:bits[keys[b'b10']]=128
  if practice and escape is None and r[1]=='7' and values[3]==1:
   bits[keys[b'b1']]=0;bits[1]=128;escape=len(rows)+1
  rows.append(bytes(bits))
 frames=len(rows);physical=out/'physical.bin';physical.write_bytes(b'TH155INP'+struct.pack('<II',frames,0)+b''.join(rows))
 cursor_visits=[0];rotation=0.0;f32=lambda value:struct.unpack('<f',struct.pack('<f',value))[0]
 for row in trace:
  target=int(row[5],16);count=0
  while struct.unpack('<I',struct.pack('<f',rotation))[0]!=target and count<4:rotation=f32(rotation+f32(.03));count+=1
  assert struct.unpack('<I',struct.pack('<f',rotation))[0]==target,'Unexplained original cursor rotation update'
  cursor_visits.append(count)
 before_targets,after_targets=cursor_order(timeline,cursor_visits) if not a.shift else ([],[])
 prefix='''
::UiClockValues <- CLOCKS;::UiClockAt <- 0;::UiReplayFrame <- 0;
NativeWindowHost.TimeMS <- function(){local i=UiClockAt++;print("UI_CLOCK "+i+" "+UiReplayFrame+"\\n");
if(i>=UiClockValues.len())throw "unrecorded clock read";return UiClockValues[i];};
NativeWindowHost.SleepMS <- function(ms){};
EffectRandom.Configure(SEED,24);
'''.replace('CLOCKS',json.dumps([r[1]for r in clocks])).replace('SEED',str(seed))
 probe='''
local uiStep=AdvanceLocalBattle,uiFrame=0,uiCases=CASES;
local uiOPUpdate=null,uiBudget=0,uiVisitCounts=OPVISITS;
local uiCursorBudget=0,uiCursorVisits=CURSORVISITS,uiCursorUpdate=menu.cursor.Update;
if(REPLAYCURSOR)menu.cursor.Update=function(){if(uiCursorBudget>0){--uiCursorBudget;uiCursorUpdate.call(this);}};
if(REPLAYOP || REPLAYCURSOR){local effectStep=NativeMenuEffects.advance;NativeMenuEffects.advance=function(){
 while(uiBudget>0){--uiBudget;uiOPUpdate.call(menu.title.op);}
 while(uiCursorBudget>0){--uiCursorBudget;uiCursorUpdate.call(menu.cursor);}
 effectStep.call(this);
};}
::AdvanceLocalBattle=function(l,r,f){::UiReplayFrame=uiFrame+1;
 if(REPLAYCURSOR)uiCursorBudget=uiCursorVisits[UiReplayFrame];
 if(REPLAYOP){
  uiBudget=uiVisitCounts[UiReplayFrame];
  if(uiOPUpdate==null && "title"in menu && "op"in menu.title && menu.title.op!=null && "Update"in menu.title.op){
   uiOPUpdate=menu.title.op.Update;
   menu.title.op.Update=function(){if(uiBudget>0){--uiBudget;uiOPUpdate.call(this);}};
  }
 }
 local packet=uiStep(l,r,f);++uiFrame;
 local phase=0,rotation=0.0,px=0.0,py=0.0,scale=0.0,current=-1;
 if("menu"in getroottable()){
  local scene=loop.GetCurrentScene();foreach(i,k in ["title","config","key_config","character_select","music_room","replay_select","practice"])if(k in menu && scene==menu[k])phase=i+1;
  if("cursor"in menu && "rot"in menu.cursor){rotation=menu.cursor.rot;px=menu.cursor.x;py=menu.cursor.y;scale=menu.cursor.scale;}
  if("title"in menu && "op"in menu.title && menu.title.op!=null && "current"in menu.title.op)current=menu.title.op.current;
 }
 print(format("UI_STATE %d %d %d %.9g %.9g %.9g %.9g %d\\n",uiFrame,phase,current,rotation,px,py,scale,UiClockAt));
 if(phase>=5){
  local m=loop.GetCurrentScene(),key=phase==7?"cursor_item":"cursor";
  print(format("UI_MENU %d %d %d %d\\n",uiFrame,phase,key in m && m[key]!=null?m[key].val:-1,"cursor_page"in m && m.cursor_page!=null?m.cursor_page.val:-1));
 }
 if(phase==4)print(format("UI_SELECT %d %d %.9g\\n",uiFrame,menu.character_select.count,menu.character_select.anime.data[6].rot));
 if(uiFrame in uiCases){local file=file("OUT/"+uiCases[uiFrame]+".packet","wb");foreach(ch in packet)file.writen(ch,'b');file.close();}
 return "UI_STEP "+uiFrame;
};
'''.replace('REPLAYCURSOR',str(a.replay_cursor_visits).lower()).replace('CURSORVISITS',json.dumps(cursor_visits)).replace('REPLAYOP',str(a.replay_op_visits).lower()).replace('OPVISITS',json.dumps([op_counts[frame]for frame in range(frames+1)])).replace('CASES','{'+','.join('['+str(k)+']="'+v+'"'for k,v in cases.items())+'}').replace('OUT',out.as_posix())
 logic=any(l.startswith('LOGIC ')for l in lines)
 if logic:
  probe="""
local uiSeed=srand,uiRand=rand;
::srand=function(i){print("CRT_SEED "+UiReplayFrame+" "+i+"\\n");uiSeed(i);};
::rand=function(){local v=uiRand();print("CRT_RAND "+UiReplayFrame+" "+v+"\\n");return v;};
"""+probe
 if local_vs:
  probe=probe.replace(' if(phase>=5){',r'''
 if("vs"in getroottable() && loop.GetCurrentScene()==vs && "count"in battle){
  print(format("UI_VS %d %d %d %d %d %d\n",uiFrame,battle.count,battle.round,battle.state,
    "winner"in battle && battle.winner!=null?battle.winner:0,"talk"in getroottable() && talk.is_active?1:0));
 }
 if(phase>=5){''')
 story_trace=story and any(l.startswith('STORY ') for l in lines)
 if story_trace:
  probe=probe.replace(' if(phase>=5){',r'''
 if("story"in getroottable() && loop.GetCurrentScene()==story && "count"in battle){
  print(format("UI_STORY %d %d %d %d %d %d\n",uiFrame,battle.count,story.stage,battle.state,
    battle.enable_contact_test?1:0,"talk"in getroottable() && talk.is_active?1:0));
 }
 if(phase>=5){''')
 if ending:
  probe=probe.replace(' if(phase>=5){',r'''
 if("ed"in getroottable() && loop.GetCurrentScene()==ed){
  print(format("UI_ED %d %d %d %d\n",uiFrame,ed.count,ed.staffroll.current.tointeger(),talk.is_active?1:0));
 }
 if(phase>=5){''')
 if practice or story or local_vs:
  fps={int(i):int(f)for i,f in (l.split()[1:]for l in lines if l.startswith('FPS '))if int(i)<=frames}
  assert list(fps)==list(range(1,frames+1))
  probe='local uiFPS='+json.dumps([0]+list(fps.values()))+';\n'+probe.replace('uiStep(l,r,f)','uiStep(l,r,uiFPS[UiReplayFrame])')
 reference_serial=(last.parent/'serial-effects.txt').is_file()
 if a.serial_effects:
  assert reference_serial and 'current_dispatch_flag=1' in (last.parent/'serial-effects.txt').read_text()
  probe='\nNativeMenuEffects.parallel=false;\n'+probe
 practice_first={}
 if a.replay_practice_order:
  assert practice and escape
  practice_first=practice_visit(a.original,escape,next(i for i,n in cases.items()if n=='practice-pause'))
 select_first={}
 if a.replay_select_order:
  # Squirrel may visit a newly inserted task on this iteration or the
  # next one. Determine that bit from the first zero-count observation.
  observed={int(i):(int(c),int(rot,16))for i,c,rot in (l.split()[1:]for l in lines if l.startswith('SELECT '))}
  for i,row in enumerate(trace,1):
   if row[1]!='4' or (i>1 and trace[i-2][1]=='4'):continue
   c,word=observed[i]
   # A return from local VS retains the page count, but a new animation
   # starts at zero. Its first update is identifiable by the same rotation.
   assert (c==0 or (local_vs and select_first and c>0)) and word in (0,0x3ba3d70a),(i,c,word)
   select_first[i]=int(word!=0)
 if practice_first:
  # The slide belongs to a generator. The page anime task only consumes
  # its transform. Keep the generator before that reader throughout the
  # slide, including the help strip registration that can rehash the table.
  birth,visits=next(iter(practice_first.items()))
  # Run the panel before the late cursor queue so SetTarget is visible.
  probe=probe+"""
local uiStart=BIRTH,uiGen=null,uiArgs=null,uiVisit=VISITS;
local uiAdd=loop.AddTask,uiSlide=null,uiSlideUpdate=null;
loop.AddTask=function(t,...){
 local args=[this,t];args.extend(vargv);
 if(UiReplayFrame==uiStart){
  if(t instanceof loop.GeneratorTask){
   if(uiGen!=null)throw "Unexpected second practice slide";
   uiGen=t;uiArgs=args;return;
  }
  if(typeof t=="table" && "cur_page"in t && "cursor_y"in t){
   uiSlide=t;uiSlideUpdate=t.Update;
   t.Update=function(){};
  }
 }
 return uiAdd.acall(args);
};
local uiGenDispatch=NativeMenuEffects.advance;
NativeMenuEffects.advance=function(){
 local elapsed=UiReplayFrame-uiStart;
 if(elapsed>=0 && elapsed<20){
  if(uiGen==null || uiSlide!=menu.practice.anime)throw "Expected practice slide";
  if(elapsed>0 || uiVisit)uiGen.Update();
  uiSlideUpdate.call(uiSlide);
  print("UI_SLIDE "+UiReplayFrame+" "+uiSlide.page[0].x+"\\n");
  if(elapsed==19){
   uiAdd.acall(uiArgs);
   uiSlide.Update=uiSlideUpdate;
   uiGen=null;uiArgs=null;uiSlide=null;uiSlideUpdate=null;
  }
 }
 uiGenDispatch.call(this);
};
""".replace('BIRTH',str(birth)).replace('VISITS',str(visits))
 story_first={}
 if a.replay_story_order:
  assert story and not select_first
  story_first=story_visit(a.original,trace,next(i for i,n in cases.items()if n=='story-route'))
 if select_first or story_first:
  visits='{'+','.join('['+str(k)+']='+str(v)for k,v in (select_first or story_first).items())+'}'
  probe="""
local uiFirst=FIRST,uiRegister=loop.AddTask,uiAnime=null,uiOriginal=null,uiPending=0;
loop.AddTask=function(t,...){
 if(UiReplayFrame in uiFirst && typeof t=="table" && "anime_set" in t && FIELD in t){
  local birth=UiReplayFrame;
  uiAnime=t;uiOriginal=t.Update;uiPending=uiFirst[birth];
  t.Update=function(){
   if(UiReplayFrame==birth){
    if(!uiPending)return;
    --uiPending;
   }
   return uiOriginal.call(this);
  };
 }
 local args=[this,t];args.extend(vargv);return uiRegister.acall(args);
};
local uiDispatch=NativeMenuEffects.advance;
NativeMenuEffects.advance=function(){
 if(UiReplayFrame in uiFirst){
  if(uiAnime==null || uiAnime!=loop.GetCurrentScene().anime)throw "Unexpected menu animation task";
  if(uiPending)uiAnime.Update();
  // Returning to the original callback also releases its sprites on exit.
  uiAnime.Update=uiOriginal;uiAnime=null;uiOriginal=null;
 }
 uiDispatch.call(this);
};
""".replace('FIRST',visits).replace('FIELD','"device_icon"' if story_first else '"texture_master"')+probe
 if a.next_gauge_first_visit is not None:
  assert story_trace and 'story-second' in cases.values()
  gauge_step=next(i for i,n in cases.items() if n=='story-second')
  rows_story=[list(map(int,t[1:])) for t in map(str.split,lines) if t and t[0]=='STORY' and int(t[1])<=gauge_step]
  birth,=[y[0] for x,y in zip(rows_story,rows_story[1:]) if x[2]==y[2]==rows_story[-1][2] and x[3]==2 and y[3]==4]
  # Inserting into the task table during traversal can result in zero or one
  # visit. Pair only registration, leaving subsequent updates to the engine.
  hook=r"""
 local uiAddGauge=null,uiGauge=null,uiGaugeUpdate=null;
 if(UiReplayFrame==BIRTH){
  uiAddGauge=battle.AddTask;
  battle.AddTask=function(t,...){
   if(typeof t=="table" && "count" in t && t.count==120){
    if(uiGauge!=null)throw "Ambiguous gauge registration";
    uiGauge=t;uiGaugeUpdate=t.Update;
    if(VISITS==0)t.Update=function(){};
   }
   local args=[this,t];args.extend(vargv);return uiAddGauge.acall(args);
  };
 }
""".replace('BIRTH',str(birth)).replace('VISITS',str(a.next_gauge_first_visit))
  probe=probe.replace(' local packet=uiStep',hook+' local packet=uiStep')
  gauge_dispatch=r"""
 if(uiAddGauge!=null){
  battle.AddTask=uiAddGauge;
  if(uiGauge==null)throw "Missing gauge registration";
  uiGauge.Update=uiGaugeUpdate;
  if(VISITS==1 && uiGauge.count==120)uiGauge.Update();
  if(uiGauge.count!=120-VISITS)throw "Unexpected gauge registration visit";
  print("UI_GAUGE "+uiFrame+" "+uiGauge.count+"\n");
 }
 if(uiFrame==LASTSTEP)print("UI_GAUGE "+uiFrame+" "+packet.slice(0,512)+"\n");
""".replace('VISITS',str(a.next_gauge_first_visit)).replace('LASTSTEP',str(gauge_step))
  probe=probe.replace(' local phase=0,',gauge_dispatch+' local phase=0,')
 if a.postfight_load:
  assert story_trace and 'story-after' in cases.values()
  end=next(i for i,n in cases.items() if n=='story-after')
  start=max(int(t[1]) for t in map(str.split,lines) if t and t[0]=='STORY' and int(t[1])<=end and t[-1]=='0')+1
  delays={k:int(v) for k,v in a.postfight_load}
  assert len(delays)==len(a.postfight_load) and all(k.isidentifier() and 0<v<end-start for k,v in delays.items())
  probe+=r"""
local uiPostLoad=NativeUI.load, uiPostDelays={DELAYS};
local function uiDeferred(cb){
 return function(){uiPostLoad.call(NativeUI,this,cb);};
}
NativeUI.load=function(ctx,cb){
 if(UiReplayFrame==BIRTH && "root" in ctx){
  foreach(k,n in uiPostDelays)if(k in talk.object_list && talk.object_list[k]==ctx.root){
   print("UI_DELAY "+UiReplayFrame+" "+k+" "+n+"\n");
   for(local i=0;i<n;i++)cb=uiDeferred(cb);
   return uiPostLoad.call(this,ctx,cb);
  }
 }
 return uiPostLoad.call(this,ctx,cb);
};
""".replace('BIRTH',str(start)).replace('DELAYS',','.join('['+json.dumps(k)+']='+str(n) for k,n in delays.items()))
 if a.result_load_delay:
  assert local_vs
  # Pair one extra frame for the second load batch in the win sequence.
  # Keep real loading, callbacks and subsequent In() coroutines unchanged.
  probe+="""
local uiRequest=NativeUI.load,uiFirstRequest=null,uiSecondRequest=null;
NativeUI.load=function(context,callback){
 if(loop.GetCurrentScene()==vs && "talk"in getroottable() && talk.is_active){
  if(uiFirstRequest==null)uiFirstRequest=UiReplayFrame;
  else if(UiReplayFrame>uiFirstRequest && uiSecondRequest==null)uiSecondRequest=UiReplayFrame;
  if(UiReplayFrame==uiSecondRequest){
   print("UI_DELAY "+UiReplayFrame+"\\n");
   return uiRequest.call(this,context,function(){uiRequest.call(NativeUI,this,callback);});
  }
 }
 return uiRequest.call(this,context,callback);
};
"""
 if a.replay_cursor_order:
  order='\nlocal uiEarly={'+','.join('['+str(k)+']=true'for k in before_targets)+'},uiLate={'+','.join('['+str(k)+']=true'for k in after_targets)+'};'
  probe=order+probe.replace('if(uiCursorBudget>0)','if(uiCursorBudget>0 && !(UiReplayFrame in uiLate))').replace('local packet=uiStep','if(UiReplayFrame in uiEarly){--uiCursorBudget;uiCursorUpdate.call(menu.cursor);}\n local packet=uiStep')
 replay=a.original/'phase1.rep'
 private=PRIVATE|({'replay/phase1.rep'}if replay.is_file()else set())
 entry=prefix.encode()+(assets/'battle_host.nut').read_bytes()+probe.encode();(out/'entry.nut').write_bytes(entry)
 with closing(Lease(work,assets)):
  before={n:(bank/n).read_bytes()if(bank/n).exists()else None for n in private};host_backups={}
  for host in a.host_override:
   assert host.name.endswith('.nut')and sha(bank/host.name)==json.loads((assets/'manifest.json').read_text('utf8'))[host.name]
   previous=out/('previous-'+host.name);os.link(bank/host.name,previous);host_backups[host.name]=previous
  try:
   if replay.is_file():
    temporary=bank/'phase1.rep.ui.tmp';assert not temporary.exists()
    temporary.write_bytes(replay.read_bytes());temporary.replace(bank/'replay/phase1.rep')
   for host in a.host_override:
    temporary=bank/(host.name+'.ui-host.tmp');assert not temporary.exists();temporary.write_bytes(host.read_bytes());temporary.replace(bank/host.name)
   (bank/'system.dat').write_bytes((fixture/'system.dat').read_bytes())
   (bank/'score.dat').write_bytes(score.read_bytes())
   (bank/'battle_host.nut').write_bytes(entry);cmd=[str(a.driver),str(bank),str(physical)]
   with(out/'stdout.txt').open('wb')as stdout,(out/'stderr.txt').open('wb')as stderr:r=subprocess.run(cmd,stdout=stdout,stderr=stderr,timeout=max(90,frames//60),env={**os.environ,"TH155_EFFECT_TRACE_OUTPUT":str(out/"random-native.bin")})
  finally:
   for n,raw in before.items():
    p=bank/n
    if raw is None:
     if p.exists():p.unlink()
    else:t=p.with_name(p.name+'.ui-sequence.tmp');assert not t.exists();t.write_bytes(raw);t.replace(p)
   for name,previous in host_backups.items():
    temporary=bank/(name+'.ui-host-restore.tmp');assert not temporary.exists();os.link(previous,temporary);temporary.replace(bank/name)
   restored=all(sha(bank/name)==sha(previous)for name,previous in host_backups.items())and all(((bank/n).read_bytes()if(bank/n).exists()else None)==raw for n,raw in before.items())
 text=(out/'stderr.txt').read_text('cp932','replace');states=[l.split()[1:]for l in text.splitlines()if l.startswith('UI_STATE ')];phase_diff=[]
 for state,ref in zip(states,trace):
  if int(state[1])!=int(ref[1]):phase_diff.append([int(state[0]),int(state[1]),int(ref[1])])
 report=dict(host_overrides={host.name:sha(host)for host in a.host_override},scope=__doc__,exit=r.returncode,all_updates=len(states)==frames,private_files_restored=restored,frames=frames,initial_seed=seed,clock_values=len(clocks),clocks_consumed=int(states[-1][-1])if states else None,cases={name:dict(frame=frame,packet_sha256=sha(out/(name+'.packet'))if(out/(name+'.packet')).exists()else None)for frame,name in cases.items()},phase_mismatches=len(phase_diff),first_phase_mismatches=phase_diff[:12],no_state_restoration=True,manifest_sha256=sha(assets/'manifest.json'),driver_sha256=sha(a.driver),driver=str(a.driver),verifier_sha256=sha(Path(__file__)))
 clock_calls=[list(map(int,l.split()[1:]))for l in text.splitlines()if l.startswith('UI_CLOCK ')]
 report.update(clock_request_counts(clocks,clock_calls,len(states)))
 clock_diff=[dict(read=i,original_frame=ref[0]+1,native_frame=got[1],original_role=ref[2])for i,(ref,got)in enumerate(zip(clocks,clock_calls))if ref[0]+1!=got[1]]
 report.update(op_callback_schedule_replayed=a.replay_op_visits,cursor_callback_schedule_replayed=a.replay_cursor_visits,select_first_visits=select_first,story_first_visits=story_first,practice_first_visits=practice_first,natural_task_order=not(a.next_gauge_first_visit is not None or a.postfight_load or a.result_load_delay or a.replay_op_visits or a.replay_cursor_visits or a.replay_select_order or a.replay_practice_order or a.replay_story_order),clock_schedule_mismatches=len(clock_diff),first_clock_schedule_mismatches=clock_diff[:12],clock_reads_complete=len(clock_calls)==len(clocks),tail_after_last_capture_excluded=True)
 initialized=next(row[0]+1 for row in clocks if row[2]==2)
 op_diff=[dict(frame=int(got[0]),original=int(ref[3]),native=int(got[2]))for ref,got in zip(trace,states)if int(got[0])>=initialized and int(ref[3])!=int(got[2])]
 rotation_diff=[int(got[0])for ref,got in zip(trace,states)if int(ref[5],16)!=struct.unpack('<I',struct.pack('<f',float(got[3])))[0]]
 report.update(op_present_values_compared=max(0,len(states)-initialized+1),op_present_value_mismatches=len(op_diff),first_op_present_value_mismatches=op_diff[:12],cursor_rotation_mismatches=len(rotation_diff),first_cursor_rotation_mismatches=rotation_diff[:12])
 coordinates={};at_case={}
 for j,key in enumerate(('cursor_x','cursor_y','cursor_scale'),4):
  diff=[i for i,(ref,got) in enumerate(zip(timeline,states),1)if key in ref and f32(float(got[j]))!=ref[key]]
  coordinates[key]=dict(mismatches=len(diff),first=diff[:4])
  for frame,name in cases.items():
   if frame in diff:at_case.setdefault(name,[]).append(key)
 samples=[line.split()[1:]for line in text.splitlines()if line.startswith('UI_SELECT ')]
 poses={cases[int(i)]:dict(count=int(count),rotation=f32(float(rot)))for i,count,rot in samples if int(i) in cases}
 report.update(select_poses=poses,reference_serial_effects=reference_serial,through=a.through,serial_effects=a.serial_effects,cursor_order_replayed=a.replay_cursor_order,
  cursor_before_target=before_targets,cursor_after_target=after_targets,cursor_trajectory=coordinates,capture_cursor_mismatches=at_case)
 # An animation can advance without incrementing the page counter. Compare
 # both words on every observed Present, including fades into and out of VS.
 select_ref=[(int(i),int(c),int(rot,16))for i,c,rot in (l.split()[1:]for l in lines if l.startswith('SELECT ')) if int(i)<=frames]
 select_native=[(int(i),int(c),struct.unpack('<I',struct.pack('<f',float(rot)))[0])for i,c,rot in samples]
 select_steps=[int(r[0])+1 for r in trace if r[1]=='4']
 verified=not select_steps or bool(select_ref)
 if verified:
  errors=[(i,x,y)for i,x,y in zip_longest(select_steps,select_ref,select_native)if x!=y or not x or x[0]!=i]
  report.update(select_steps=len(select_steps),select_mismatches=len(errors),first_select_mismatches=errors[:6])
 report['select_trace_observed']=verified
 report['physical_sha256']=sha(physical);report['entry_sha256']=sha(out/'entry.nut')
 rng=out/'random-native.bin'
 if rng.exists() and (last.parent/'random-consumers.bin').exists():
  from battle_effect_inputs import compare_trace
  report['rng']=compare_trace(a.original/'reference',[cases[frames]],rng,ui_frames=frames)
 menu_ref=[list(map(int,l.split()[1:]))for l in lines if l.startswith('MENU ')and int(l.split()[1])<=frames]
 menu_native=[list(map(int,l.split()[1:]))for l in text.splitlines()if l.startswith('UI_MENU ')]
 if menu_ref or menu_native:
  diff=[(x,y)for x,y in zip_longest(menu_ref,menu_native)if x!=y]
  report.update(menu_steps=len(menu_ref),menu_mismatches=len(diff),first_menu_mismatches=diff[:5])
 report['score_sha256']=sha(score)
 if ending:
  orig_ed=[list(map(int,l.split()[1:]))for l in lines if l.startswith('ED ')and int(l.split()[1])<=frames]
  native_ed=[list(map(int,l.split()[1:]))for l in text.splitlines()if l.startswith('UI_ED ')]
  assert orig_ed
  diff=[(x,y)for x,y in zip_longest(orig_ed,native_ed)if x!=y]
  report.update(ending_steps=len(orig_ed),ending_mismatches=len(diff),first_ending_mismatches=diff[:5],
                ending_fields=['frame','count','staffroll_current','talk_active'])
 if story_trace:
  orig_story=[list(map(int,l.split()[1:]))for l in lines if l.startswith('STORY ')and int(l.split()[1])<=frames]
  native_story=[list(map(int,l.split()[1:]))for l in text.splitlines()if l.startswith('UI_STORY ')]
  diff=[(x,y)for x,y in zip_longest(orig_story,native_story)if x!=y]
  report.update(story_steps=len(orig_story),story_mismatches=len(diff),first_story_mismatches=diff[:5],
                story_fields=['frame','count','stage','state','contact','talk_active'])
 if a.next_gauge_first_visit is not None:
  gauge=[l.split()[1:] for l in text.splitlines() if l.startswith('UI_GAUGE ')]
  assert [int(l[0]) for l in gauge]==[birth,gauge_step],gauge
  report.update(next_gauge_first_visit=a.next_gauge_first_visit,gauge_trace=gauge)
 if a.postfight_load:
  observed=[l.split()[1:] for l in text.splitlines() if l.startswith('UI_DELAY ')]
  assert sorted(observed)==sorted([[str(start),k,str(n)]for k,n in delays.items()]),observed
  report.update(postfight_request_step=start,postfight_extra_updates=delays)
 if local_vs:
  delayed=[int(l.split()[1])for l in text.splitlines()if l.startswith('UI_DELAY ')]
  if a.result_load_delay:assert len(delayed)==2 and len(set(delayed))==1,delayed
  report.update(result_load_delay=delayed)
  orig_vs=[list(map(int,l.split()[1:]))for l in lines if l.startswith('VS ')and int(l.split()[1])<=frames]
  native_vs=[list(map(int,l.split()[1:]))for l in text.splitlines()if l.startswith('UI_VS ')]
  assert orig_vs
  diff=[(x,y)for x,y in zip_longest(orig_vs,native_vs)if x!=y]
  report.update(vs_steps=len(orig_vs),vs_mismatches=len(diff),first_vs_mismatches=diff[:5],
                vs_fields=['frame','count','round','state','winner','talk_active'])
 if practice or story or local_vs:report.update(escape_step=escape,fps_steps=len(fps))
 if replay.is_file():report['fixture_sha256']=sha(replay)
 if logic:report['logic']=logic_trace(lines,text,frames)
 report['same_present_ready']=verified and not report.get('ending_mismatches') and not report.get('story_mismatches') and not report.get('vs_mismatches') and not report.get('logic',{}).get('mismatches') and not report.get('menu_mismatches') and not report.get('select_mismatches') and report.get('rng',{}).get('equal',True) and not any(v['mismatches']for v in coordinates.values()) and r.returncode==0 and restored and len(states)==frames and not phase_diff and not clock_diff and report['clock_reads_complete']and not op_diff and not rotation_diff
 (out/'report.json').write_bytes((json.dumps(report,indent=2)+'\n').encode());print(json.dumps(report));return 0 if report['same_present_ready'] else 1
if __name__=='__main__':raise SystemExit(main())
