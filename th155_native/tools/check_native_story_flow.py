"""Cold physical STORY continuation;observe real KO/dialogue/stage callers without forcing outcomes."""
import argparse,atexit,hashlib,json,re,shutil,struct,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tests'))
from native_ui_replay_fixture import overlay,fresh_output
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,r):p.write_text(json.dumps(r,indent=2)+'\n','utf8')
def profile_provenance(proof,fixture):
 if proof is None:return None
 value=json.loads(proof.read_text('utf8'))
 assert value['passed']and value['test_fixture']and not value['natural_unlock_accepted']
 assert value['fixture_sha256']=={n:sha(fixture/n)for n in ['score.dat','system.dat']}
 return dict(test_fixture=True,proof=str(proof),proof_sha256=sha(proof),changed_leaves=value['changed_leaves']if 'changed_leaves'in value else[value['changed_leaf']],natural_unlock_accepted=False)
def story_routes(assets):
 metadata=assets/'story-spell-tables.json'
 if metadata.exists():report=json.loads(metadata.read_text('utf8'))
 else:
  # Non-runtime preparation reports are embedded in the recovery recipe,
  # rather than copied into every prepared bank. Reuse their pinned data.
  from prepare_resources import get_plan
  report=json.loads(get_plan()['metadata']['story-spell-tables.json'])
 assert sha(assets/'story_scene_host.nut')==report['runtime_host_sha256']
 return report['routes']

def fixture_route(assets,fixture,route,difficulty=None):
 from check_native_table import decode,data_only
 score=data_only(decode(fixture/'score.dat'));routes=story_routes(assets);names=[r['name']for r in routes]
 if route not in names:raise ValueError('Unknown original STORY route: '+route)
 available=[name for name in names if (score[b'story'][name.encode()][b'overdrive']!=0 if difficulty==4 else score[b'story'][name.encode()][b'available']==('bool',b'\x01'))]
 if route not in available:raise ValueError('Route isnotavailable inprovided original-format fixture: '+route)
 return available,available.index(route),len(next(r for r in routes if r['name']==route)['battle_ordinals'])
def story_prefix(route_index):
 # The delivery boot tape is available after the documented local import.
 # Reconstruct only neutral menu confirmations; never load its ending script.
 source=ROOT/'validation/ending/physical.bin';raw=source.read_bytes()
 declaration=next(c for c in json.loads((ROOT/'validation/cases.json').read_text('utf8'))if c['name']=='ending')
 assert sha(source)==declaration['files']['physical.bin']
 assert raw[:8]==b'TH155INP'and struct.unpack_from('<I',raw,12)[0]==0 and len(raw)==16+256*struct.unpack_from('<I',raw,8)[0]
 rows=[bytes(256)for _ in range(3290)]
 for frame in [150,450,496,647,693,739,890]:rows[frame]=raw[16+frame*256:16+(frame+1)*256]
 for frame in range(950,3290,60):
  row=bytearray(256);row[44]=128;rows[frame]=bytes(row)
 for index in range(route_index):
  row=bytearray(rows[579+6*index]);row[208]=128;rows[579+6*index]=bytes(row)
 return source,rows
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['assets','driver','output']:p.add_argument('--'+n,type=Path,required=True)
 p.add_argument('--frames',type=int,default=18000);p.add_argument('--timeout',type=int,default=180)
 p.add_argument('--strategy',choices=['cycle','shoot','pressure'],default='cycle')
 p.add_argument('--gpu',action='store_true');p.add_argument('--render-every',type=int,default=60)
 p.add_argument('--complete-reimu','--complete-route',dest='complete_route',action='store_true',help='Require every selected route stage clear,original BeginEnding andtitle return inone attempt.')
 p.add_argument('--route',default='reimu');p.add_argument('--fixture',type=Path,default=ROOT/'artifacts/menu262-fixture')
 p.add_argument('--inputs',type=Path,help='Frozen external keyboard trace;frame count must match --frames.')
 p.add_argument('--resource-cache',type=Path,default=ROOT/'sandbox/replay-worker',help='Shared resource workspace; cold process and fresh declared profile.')
 p.add_argument('--expected-difficulty',type=int,choices=range(5),help='Check the difficulty observed in the unchanged story scene.')
 p.add_argument('--fixture-proof',type=Path,help='Declare an edited private unlock fixture; never count this as natural unlock evidence.')
 p.add_argument('--initial-stage',type=int,default=0,help='Declared original UI checkpoint start; nonzero requires frozen physical input and private fixture proof. Only this stage onward can be accepted.')
 p.add_argument('--test-damage-multiplier',type=int,default=1,choices=range(1,101),help='Explicit final-STG ending-flow fixture; not unmodified combat acceptance.')
 p.add_argument('--dump-player-closures',action='store_true',help='At the last update,serialize actual player callback prototypes for static inspection only;never load them into gameplay.')
 p.add_argument('--trace-vm-calls','--trace-player-calls',dest='trace_player_calls',nargs=2,type=int,default=[0,0],metavar=('FIRST','LAST'),help='Bounded VM call trace with player snapshots;stripped debug locals may prevent actor filtering. No actor callbacks are replaced.')
 p.add_argument('--damage-scope',choices=['jyoon-final','story-route'],default='jyoon-final',help='Declared isolated damage test: original final Jyoon phase or all selected STORY fights.')
 p.add_argument('--test-player-damage-percent',type=int,choices=[0,100],default=100,help='Declared isolated test: incoming damage percentage, zero for scripted survival phases.')
 a=p.parse_args();assert 3290<=a.frames<=200000
 assert a.test_player_damage_percent==100 or a.test_damage_multiplier>1
 assert a.test_damage_multiplier==1 or (a.inputs and a.complete_route and (a.damage_scope=='story-route' or a.route=='jyoon'))
 output=fresh_output(a.output);output.mkdir();bank=output/'assets';resource_lease=None
 if a.resource_cache:
  from native_replay_workspace import Lease
  resource_lease=Lease(a.resource_cache,a.assets);atexit.register(resource_lease.close);bank=resource_lease.bank
  (output/'cache-helper.py').write_bytes((ROOT/'tools/native_replay_workspace.py').read_bytes())
  (output/'native-session.nut').write_bytes((bank/'native-session.nut').read_bytes())
 else:overlay(a.assets,bank)
 fixture=a.fixture.resolve()
 available,route_index,stage_count=fixture_route(a.assets,fixture,a.route,a.expected_difficulty)
 assert 0<=a.initial_stage<stage_count
 assert a.initial_stage==0 or (a.inputs and a.fixture_proof),'Checkpoint acceptance requires frozen input and declared fixture'
 for n in ['system.dat','score.dat']:shutil.copyfile(fixture/n,bank/n)
 source,rows=(a.inputs,[])if a.inputs else story_prefix(route_index)
 for i in range(0 if a.inputs else a.frames-3290):
  row=bytearray(256);phase=i%240
  if i%120==0:row[44]=128
  if a.strategy=='cycle':
   if phase<40:row[205]=128
   elif phase<80:row[44]=128
   elif phase<120:row[45]=128
   elif phase<160:row[46]=128
   elif phase<200:row[203]=128
  elif a.strategy=='shoot':
   if phase<80:row[45]=128
   elif phase<110:row[205]=128
   elif phase<150:row[44]=128
   elif phase<190:row[46]=128
  else:
   if phase<50:row[205]=row[44]=128
   elif phase<160:row[44 if phase%12<6 else 45]=128
   elif phase<175:row[45]=row[46]=128
   elif phase<230:row[203]=128
  # C naturally skips/advances retail dialogue;do not invoke Function/labels.
  if 210<=phase<225:row[46]=128
  rows.append(row)
 if a.inputs:
  raw=a.inputs.read_bytes();assert raw[:8]==b'TH155INP'and struct.unpack_from('<II',raw,8)==(a.frames,0)and len(raw)==16+256*a.frames
  rows=[raw[16+i*256:16+(i+1)*256]for i in range(a.frames)]
 physical=output/'physical.bin';physical.write_bytes(b'TH155INP'+struct.pack('<II',len(rows),0)+b''.join(rows))
 probe=r'''
local advance=AdvanceLocalBattle,frame=0,previous="",lastStage=-1,attempt=1,wasEnding=false,hooked=false,gpu=USE_GPU,serialize=FontRenderPacket,stagePlayers={};
::FontRenderPacket=function(){return gpu && (frame%DRAW_EVERY==0 || frame==FRAME_LIMIT)?serialize():"[]";};
local json;json=function(v){local t=typeof v;if(t=="null")return "null";if(t=="bool")return v?"true":"false";
 if(t=="integer")return v.tostring();
 if(t=="float"){local n=v.tostring();return n.find("nan")!=null || n.find("inf")!=null?"{\"$float\":\""+n+"\"}":n;}
 if(t=="string")return "\""+v+"\"";
 local s=t=="array"?"[":"{",comma="";foreach(k,x in v){s+=comma+(t=="array"?"":"\""+k+"\":")+json(x);comma=",";}return s+(t=="array"?"]":"}");};
local traceHook=function(event,source,line,name){
 if(frame<TRACE_FIRST || frame>TRACE_LAST || !("team"in battle) || battle.team==null)return;
 local c=battle.team[0].current,info=getstackinfos(2);if(c==null)return;
 if(info!=null && "this"in info.locals && info.locals["this"]!=c)return;
 if(event==108 && !((line>=630 && line<=780) || (line>=1620 && line<=1720)))return;
 print("STORY_VM_CALL "+json({frame=frame,event=event,line=line,name=name,motion=c.motion,take=c.keyTake,key=c.keyFrame,
  vx=c.va.x,vy=c.va.y,count=c.count,label=c.stateLabel==null?null:c.stateLabel.getinfos().name,key_action=typeof c.keyAction})+"\n");
};
::AdvanceLocalBattle=function(l,r,f){Now+=16;++frame;if(TRACE_FIRST>0 && frame==TRACE_FIRST)setdebughook(traceHook);local packet=advance(l,r,f);if(TRACE_LAST>0 && frame==TRACE_LAST)setdebughook(null);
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
  local record=frame%240==0 || frame==FRAME_LIMIT || key!=previous;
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
  if(frame==FRAME_LIMIT){local live={};foreach(a in NativeActorHost.LiveActors())live[a.id] <- a;local old=[];
   foreach(index,ids in stagePlayers)if(!active || index!=stageKey)foreach(id in ids){local a=(id in live)?live[id]:null;old.append({stage=index,id=id,exists=a!=null,attached=a==null?false:a.group_attached,rendered=a==null?false:a.render_connected});}
   print("STORY_OLD_PLAYERS "+json(old)+"\n");
   if(DUMP_PLAYER_CLOSURES && active && s.teams.len()==2){local c=battle.team[0].current,files=[];
    foreach(name in ["stateLabel","subState","CenterUpdate","SlideUp","MainLoopCount","Update_Normal"])
     if(name in c && c[name]!=null && typeof c[name]=="function" && !c[name].getinfos().native){local file="observed-"+name+".bin";writeclosuretofile(file,c[name]);files.append(file);}
    if(c.keyAction!=null && c.keyTake<c.keyAction.len() && c.keyAction[c.keyTake]!=null){writeclosuretofile("observed-keyAction.bin",c.keyAction[c.keyTake]);files.append("observed-keyAction.bin");}
    print("STORY_CLOSURES "+json(files)+"\n");
   }
  }
 }
 return gpu?packet:format("STORY_STEP %d",frame);
};
'''.replace('FRAME_LIMIT',str(a.frames)).replace('USE_GPU',str(a.gpu).lower()).replace('DRAW_EVERY',str(a.render_every)).replace('DUMP_PLAYER_CLOSURES',str(a.dump_player_closures).lower()).replace('TRACE_FIRST',str(a.trace_player_calls[0])).replace('TRACE_LAST',str(a.trace_player_calls[1])).encode('ascii')
 clock=b'::Now <- 1000;NativeWindowHost.TimeMS <- function(){return Now;};NativeWindowHost.SleepMS <- function(ms){Now+=ms;};\n'
 from native_story_damage_test import script as damage_script,declaration as damage_declaration
 damage_fixture=b''
 if a.test_damage_multiplier!=1:
  damage_fixture=damage_script(a.test_damage_multiplier,a.damage_scope,a.test_player_damage_percent)
  probe=probe.replace(b'local packet=advance(l,r,f);',b'local packet=advance(l,r,f);endpointDamageApply(frame);')
 entry=clock+(a.assets/'battle_host.nut').read_bytes()+damage_fixture+probe
 (bank/'battle_host.nut').write_bytes(entry);(output/'entry.nut').write_bytes(entry);shutil.copyfile(Path(__file__),output/'verifier.py')
 manifest=json.loads((bank/'manifest.json').read_text('utf8'))
 for n in ['battle_host.nut','system.dat','score.dat']:
  if n in manifest:manifest[n]=sha(bank/n)
 effective_manifest=output/'effective-manifest.json'if resource_lease else bank/'manifest.json'
 write(effective_manifest,manifest)
 command=[str(a.driver.resolve()),str(bank.resolve())]
 if a.gpu:command+=['--offscreen','--physical-inputs',str(physical.resolve()),'--frames',str(a.frames),'--render-every',str(a.render_every)]
 else:command.append(str(physical.resolve()))
 plan=dict(command=command,frames=a.frames,strategy=a.strategy,physical_sha256=sha(physical),entry_sha256=sha(output/'entry.nut'),driver_sha256=sha(a.driver),source_manifest_sha256=sha(a.assets/'manifest.json'),effective_manifest_sha256=sha(effective_manifest),verifier_sha256=sha(Path(__file__)),
  fixture=str(fixture),fixture_sha256={n:sha(fixture/n)for n in ['system.dat','score.dat']},fixture_available_routes=available,route=a.route,physical_route_cursor_index=route_index,route_stage_count=stage_count,original_prefix_sha256=sha(source),clock='Declared16ms/update',outcome_state_or_scene_substituted=False,render_serialization_suppressed=not a.gpu,serialization_sampled=a.gpu,render_every=a.render_every,complete_route_required=a.complete_route)
 plan.update(static_closure_export=a.dump_player_closures,vm_debug_trace_range=a.trace_player_calls,diagnostic_functions_or_state_reloaded=False)
 plan['expected_difficulty']=a.expected_difficulty
 plan['initial_stage']=a.initial_stage
 plan['acceptance_scope']='full-route'if a.initial_stage==0 else'checkpoint-to-ending'
 plan['damage_test']=damage_declaration(a.test_damage_multiplier,a.damage_scope,a.test_player_damage_percent)
 if damage_fixture:plan['damage_fixture_sha256']=hashlib.sha256(damage_fixture).hexdigest()
 plan['initial_profile_provenance']=profile_provenance(a.fixture_proof,fixture)
 if resource_lease:plan['resource_cache']=dict(path=str(a.resource_cache),plan_sha256=sha(a.resource_cache/'plan.json'),cold_process_per_run=True,battle_state_restored=False,immutable_manifest_not_modified=True)
 if a.inputs:plan.update(input_policy='Frozen externalphysical trace',source_inputs=str(a.inputs),source_inputs_sha256=sha(a.inputs))
 write(output/'plan.json',plan)
 with(output/'stdout.txt').open('wb')as out,(output/'stderr.txt').open('wb')as err:run=subprocess.run(command,stdout=out,stderr=err,timeout=a.timeout)
 write(output/'process.json',dict(exit_code=run.returncode,plan_sha256=sha(output/'plan.json'),stdout_sha256=sha(output/'stdout.txt'),stderr_sha256=sha(output/'stderr.txt')))
 text=(output/'stderr.txt').read_text('cp932',errors='replace');states=[json.loads(l[11:])for l in text.splitlines()if l.startswith('STORY_FLOW ')]
 errors=re.findall(r'AN ERROR HAS OCCUR(?:E|RE)D \[([^\r\n]*)\]',text)
 completed=(output/'stdout.txt').read_bytes().splitlines();window=json.loads((output/'stdout.txt').read_text('ascii'))if a.gpu and run.returncode==0 else None
 all_updates=bool(window and window['updates']==a.frames)if a.gpu else completed==[f'STORY_STEP {i}'.encode()for i in range(1,a.frames+1)]
 stages=sorted({s['stage']for s in states});phase_counts=sorted({s['phase_count']for s in states if s['stage']==0})
 checks=dict(exit_zero=run.returncode==0,vm_clean=not errors,all_updates=all_updates,actual_story=any(s['scene_story']and s['stage']==a.initial_stage for s in states),
  live_combat=any(s.get('state')==8 and s.get('enable_contact_test')for s in states),next_stage=any(s['stage']>0 for s in states),next_stage_combat=any(s['stage']>0 and s['scene_story']and s.get('state')==8 and s.get('enable_contact_test')for s in states))
 if a.expected_difficulty is not None:checks['observed_difficulty']=bool(states)and all(s['difficulty']==a.expected_difficulty for s in states)
 old_players=[json.loads(v[18:])for v in text.splitlines()if v.startswith('STORY_OLD_PLAYERS ')]
 checks['prior_stage_players_detached']=len(old_players)==1 and len(old_players[0])>=4 and all(not v['attached']and not v['rendered']for v in old_players[0])
 if a.gpu:checks.update(gpu_no_missing=bool(window and window['frames_with_missing_visuals']==0),gpu_drew_stage=bool(window and window['stage_mesh_draw_calls']>0))
 calls=[json.loads(v[11:])for v in text.splitlines()if v.startswith('STORY_CALL ')]
 route_checks={}
 first_run=[s for s in states if s['attempt']==1 and s['scene_story']]
 checks['selected_route']=bool(first_run)and all(s['name']==a.route for s in first_run)
 story_start=next((s for s in first_run if s['scene_story']),None)
 checks['selected_initial_stage']=story_start is not None and story_start['stage']==a.initial_stage
 if a.initial_stage==stage_count-1:
  # No NextStage is expected when starting on the final original checkpoint.
  checks.pop('next_stage');checks.pop('next_stage_combat')
 if a.complete_route:
  for index in range(a.initial_stage,stage_count):route_checks['stage_'+str(index)+'_natural_clear']=any(c['name']==a.route and c['stage']==index and c['method']==('BeginEnding'if index==stage_count-1 else'NextStage')for c in calls)
  endings=[s for s in states if s['name']==a.route and s['scene_ending']and any(c['method']=='BeginEnding'and c['name']==a.route and c['attempt']==s['attempt']and c['frame']<=s['frame']for c in calls)]
  route_checks['natural_ending']=bool(endings)
  route_checks['ending_returns_title']=any(t['scene_title']and t['attempt']==e['attempt']and t['frame']>e['frame']for t in states for e in endings)
  route_checks['same_attempt_all_fights_and_ending']=any(all(any(s['name']==a.route and s['attempt']==e['attempt']and s['stage']==i and s.get('state')==8 and s['scene_story']for s in states)and any(c['name']==a.route and c['attempt']==e['attempt']and c['stage']==i and c['method']==('BeginEnding'if i==stage_count-1 else'NextStage')for c in calls)for i in range(a.initial_stage,stage_count))for e in endings)
  checks.update(route_checks)
 report=dict(passed=all(checks.values()),checks=checks,exit_code=run.returncode,errors=errors,states=states,observed_stages=stages,initial_stage_phase_counts=phase_counts,stdout_record_count=len(completed),actual_updates=window['updates']if window else len(completed),
  story_calls=calls,complete_route_checks=route_checks,route=a.route,source_fixture_unchanged=all(sha(fixture/n)==plan['fixture_sha256'][n]for n in ['system.dat','score.dat']),
  plan_sha256=sha(output/'plan.json'),no_forced_KO=True,no_story_stage_or_scene_writes=True,original_states_compared=False,pixels_compared=False,whole_story_accepted=False,old_players=old_players,window=window)
 nonfinite=[]
 def inspect_numeric(value,path,frame):
  if isinstance(value,dict):
   if set(value)=={'$float'}:nonfinite.append(dict(frame=frame,path=path,token=value['$float']))
   else:
    for key,child in value.items():inspect_numeric(child,path+'.'+key,frame)
  elif isinstance(value,list):
   for index,child in enumerate(value):inspect_numeric(child,path+'['+str(index)+']',frame)
 for state in states:inspect_numeric(state,'state',state['frame'])
 report.update(nonfinite_snapshot_values=nonfinite,nonfinite_snapshot_values_accepted_as_full_actor_behavior=False)
 if a.test_damage_multiplier!=1:
  report.update(damage_test_multiplier=a.test_damage_multiplier,endpoint_flow_complete=report['passed'],unmodified_combat_accepted=False,endpoint_flow_test_only=True)
 write(output/'report.json',report);print(json.dumps(dict(passed=report['passed'],checks=checks,errors=errors,stages=stages,phase_counts=phase_counts)))
 if resource_lease:
  assert sha(bank/'manifest.json')==plan['source_manifest_sha256']
  resource_lease.close()
 return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
