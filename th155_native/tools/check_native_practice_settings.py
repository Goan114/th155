"""Exercise public practice settings through physical keys, then replay frozen inputs.

The observer delegates original Apply/PracticeRestart unchanged. It only reads
state; the adaptive producer can request keyboard presses, never game API calls.
"""
import argparse, ast, atexit, json, re, shutil, struct, subprocess, threading, time
from pathlib import Path
from check_native_story_flow import ROOT, sha, write
from native_ui_replay_fixture import fresh_output
from native_practice_support import make_inputs,JSON_SERIALIZER
from native_replay_workspace import Lease,prepare

SETTINGS = [(side, name) for side in range(2) for name in ['position','life','mp','op','sp']]
SETTINGS += [(2, name) for name in ['player2','difficulty','counter_mode','guard_mode','ex_guard_mode','recover_mode','slave_2p']]
SETTINGS += [(3, 'macro_index')]

OBSERVER = r'''
::PracticeProbe <- {frame=0,apply=0,restart=0,options=null,lastResource="",lastRaccoon="",summons=[],objectTraceInstalled=false};
local initialize=vs.Initialize;
vs.Initialize=function(param){local result=initialize.call(this,param);
 foreach(name in ["Apply","PracticeRestart"]){local method=battle[name],label=name;
  battle[name]=function(...){if(label=="Apply")++PracticeProbe.apply;else ++PracticeProbe.restart;
   local args=[this];args.extend(vargv);return method.acall(args);};}
 if(TRACE_COMMAND_CHANGE){local a=battle.team[0].master,commandChange=a.command_change;
  a.command_change=function(...){
   if(this.command.rsv_k3>0)print("PRACTICE_COMMAND "+json({frame=PracticeProbe.frame,op=this.team.op,
    stop=this.team.op_stop,ban=this.team.slave_ban,reserve=this.command.rsv_k3,motion=this.motion,attack=this.IsAttack(),cancel60=this.Cancel_Check(60)})+"\n");
   local args=[this];args.extend(vargv);return commandChange.acall(args);
  };
 }
 return result;
};
local advance=AdvanceLocalBattle,serialize=FontRenderPacket;
::FontRenderPacket=function(){return GPU_MODE && PracticeProbe.frame%DRAW_EVERY==0?serialize():"[]";};
::AdvanceLocalBattle=function(l,r,f){Now+=16;++PracticeProbe.frame;local packet=advance(l,r,f),row=null;
 if(TRACE_RACCOON){
  if(TRACE_OBJECTS && !PracticeProbe.objectTraceInstalled && loop.GetCurrentScene()==vs && "team"in battle && battle.team.len()==2){
   local a=battle.team[0].master,create=a.SetObject;
   a.getclass().SetObject <- function(...){local args=[this];args.extend(vargv);local object=create.acall(args);
    foreach(name in ["SPShot_E2","SPShot_E3"])
     if(object && vargv[3]==this[name])PracticeProbe.summons.append({kind=name,object=object.weakref()});
    return object;
   };
   PracticeProbe.objectTraceInstalled=true;
  }
  local live=NativeActorHost.LiveActors(),children=[],proxies=[];
  foreach(child in live){if(child.motion==5996)children.append(child.serial);
   if(child.motion==3079 || child.motion==6040 || child.motion==6041 || child.motion==6042)
    proxies.append({serial=child.serial,motion=child.motion,parent=child.parent_id});}
  local summons=[];foreach(entry in PracticeProbe.summons){local object=entry.object;
   if(object)summons.append({kind=entry.kind,id=NativeActorHost.Snapshot(object).id,life=object.life,motion=object.motion});}
  local event={frame=PracticeProbe.frame,scene=loop.GetCurrentScene()==vs?"battle":"other",children=children,proxies=proxies,summons=summons};
  foreach(name,tag in {practice="practice",title="title",character_select="select"})if(name in menu && loop.GetCurrentScene()==menu[name])event.scene=tag;
  if(loop.GetCurrentScene()==vs && "team"in battle && battle.team.len()==2){local a=battle.team[0].master;
   if("raccoon"in a){event.stock <- a.raccoon;event.revive <- a.revive;event.damage <- a.IsDamage();
    event.motion <- a.motion;event.handler <- a.event_getAttack==a.DamageLostRaccoon;
    event.master_id <- NativeActorHost.Snapshot(a).id;
    event.proxies=proxies.filter(function(i,p){return p.motion!=3079 || p.parent==event.master_id;});
    event.karasaka <- a.karasaka?{id=NativeActorHost.Snapshot(a.karasaka).id,life=a.karasaka.life,motion=a.karasaka.motion}:null;
    event.alien_slots <- a.alien.len();event.alien_nulls <- 0;
    foreach(object in a.alien){if(object){local kind=object.motion==2505?"Occult_AlienA":object.motion==2506?"Occult_AlienB":"Occult_AlienC";
      summons.append({kind=kind,id=NativeActorHost.Snapshot(object).id,life=object.life,motion=object.motion});}
     else ++event.alien_nulls;}
   }
  }
  if(event.scene!="battle")event.live_count <- live.len();
  event.frame=0;local signature=json(event);event.frame=PracticeProbe.frame;
  if(signature!=PracticeProbe.lastRaccoon){PracticeProbe.lastRaccoon=signature;
   print("RACCOON_STATE "+json(event)+"\n");}
 }
 if(loop.GetCurrentScene()==vs && "team"in battle && battle.team.len()==2){
  local t=battle.team[0],a=t.current,role=a==t.master?"master":"slave";
  local key=format("%d %d %d %s %d %d %d",t.mp,t.op,a.motion,role,a.IsAttack(),a.cancelLV,a.command.rsv_k3);
  if(key!=PracticeProbe.lastResource){PracticeProbe.lastResource=key;
   print("PRACTICE_RESOURCE "+json({frame=PracticeProbe.frame,count=battle.count,mp=t.mp,op=t.op,
    mp_stop=t.mp_stop,op_stop=t.op_stop,motion=a.motion,role=role,b1=t.input.b1,b3=t.input.b3,
    attack=a.IsAttack(),cancel=a.cancelLV,reserve3=a.command.rsv_k3})+"\n");}
 }
 if(loop.GetCurrentScene()==vs && "team"in battle && battle.team.len()==2){local a=battle.team[1].current;
  if(a.IsDamage() || a.IsGuard() || a.input.b0 || a.input.b3)
   print("PRACTICE_ACTION "+json({frame=PracticeProbe.frame,recover=config.practice.recover_mode,guard_mode=config.practice.guard_mode,
    ex_guard_mode=config.practice.ex_guard_mode,autoGuard=a.autoGuard,autoBaria=a.autoBaria,
    damage=a.IsDamage(),guard=a.IsGuard(),motion=a.motion,direction=a.direction,x=a.x,y=a.y,input_x=a.input.x,input_y=a.input.y,b0=a.input.b0,b3=a.input.b3,b4=a.input.b4})+"\n");
 }
 if(PracticeProbe.frame%12==0){
  local top=loop.GetCurrentScene(),scene=top==vs?"battle":"other";
  foreach(name,tag in {practice="practice",title="title",character_select="select"})if(name in menu && top==menu[name])scene=tag;
  row={frame=PracticeProbe.frame,scene=scene,pause=loop.pause_count,apply=PracticeProbe.apply,restart=PracticeProbe.restart};
  if(scene=="practice"){
   if(PracticeProbe.options==null){local options={};foreach(name in ["life","regain","mp","op","sp"])options[name] <- practice[name];
    PracticeProbe.options=options;print("PRACTICE_OPTIONS "+json(options)+"\n");}
   local p=menu.practice;row.page <- p.cursor_page.val;row.cursor <- p.cursor_item.val;
   row.items <- p.item_list[p.cursor_page.val];row.editing <- p.Update!=p.UpdateMain;
   if(row.editing){row.target <- p.cur_target;row.edit_value <- p.cur_cursor.val;
    row.axis <- p.cur_cursor.update==p.cur_cursor.UpdateV?"vertical":"horizontal";}
  }
  if("practice"in config)row.config <- config.practice;
  if((scene=="battle" || scene=="practice") && "team"in battle && battle.team.len()==2){
   local limits={},teams=[];
   foreach(n in ["life_max","regain_max","mp_max","op_max","sp_max","slave_2p"])if(n in battle)limits[n] <- battle[n];
   foreach(t in battle.team){local a=t.current,v={master=t.master_name,slave=t.slave_name,current_role=t.current==t.master?"master":"slave"};
    foreach(n in ["life","regain_life","mp","op","sp","sp_max","sp_max2"])if(n in t)v[n] <- t[n];
    local actor={x=a.x,y=a.y,direction=a.direction,motion=a.motion,centerStop=a.centerStop};foreach(n in ["autoGuard","autoBaria","force_counter","cpuState","com_difficulty","com_level","disableGuard"])if(n in a)actor[n] <- n=="cpuState"?a[n]!=null:a[n];
    v.actor <- actor;v.input <- {x=t.input.x,y=t.input.y,b0=t.input.b0,b1=t.input.b1,b2=t.input.b2};
    local roles={};foreach(role in ["master","slave"]){local p=t[role],resource={};
     foreach(n in ["okltSelect","chant","brokenDish","style","styleTime","raccoon","revive","emotion","san","san_mode","mukon_charge"])if(n in p)resource[n] <- p[n];
     foreach(n in ["styleAura","mukon_stock"])if(n in p)resource[n+"_count"] <- p[n]==null?0:p[n].len();
     roles[role] <- resource;
    }
    v.resources <- roles;teams.append(v);
   }
   row.limits <- limits;row.teams <- teams;row.count <- battle.count;
  }
  print("PRACTICE_STATE "+json(row)+"\n");
 }
 return GPU_MODE?packet:format("PRACTICE_STEP %d %s",PracticeProbe.frame,json(row));
};
'''


class PhysicalPolicy:
    def __init__(self, opening, cases):
        self.opening=opening;self.index=0;self.stage='navigate';self.expected=None
        self.before=None;self.applied=None;self.wait=0;self.samples=[];self.returned=False
        self.cases=cases;self.hold=0
        self.action_start=None
        self.back=1

    def timed_keys(self,frame):
        if self.stage!='reset_wait' or self.action_start is None:return None
        if frame<self.action_start:return 0
        case=self.cases[self.index]
        if case.get('combat')=='mamizou_defense':
            offset=frame-self.action_start
            return 64 if offset%96<24 else 0
        if case.get('combat')=='mamizou_taiko':
            offset=(frame-self.action_start)%180
            return 4 if offset<12 else self.back if offset<24 else self.back|64 if offset<48 else 0
        if case.get('combat')=='mamizou_karasaka':
            offset=(frame-self.action_start)%180
            return 72 if offset<24 else self.back if offset<90 else 0
        if case.get('combat')=='mamizou_upC':
            return 68 if (frame-self.action_start)%120<24 else 0
        if case.get('combat')=='mamizou_upC_high':
            offset=(frame-self.action_start)%180
            return 4 if offset<36 else 68 if offset<60 else 0
        if case.get('combat')=='mamizou_forwardC':
            offset=(frame-self.action_start)%180
            return (2 if self.back==1 else 1)|64 if offset<24 else self.back if offset<90 else 0
        if case.get('combat')=='mamizou_occult':
            offset=(frame-self.action_start)%900
            if offset<540:
                phase=offset%180
                return 48 if phase<24 else self.back if phase<90 else 0
            return (2 if self.back==1 else 1)|48 if offset<564 else 0
        if case.get('combat')=='mamizou_spellA':
            return 96 if (frame-self.action_start)%120<24 else 0
        if case.get('combat')!='shoot_tag':return None
        offset=frame-self.action_start
        return (32 if 600<=offset<660 else 0)|(130 if 611<=offset<624 else 128 if 1008<=offset<1020 else 0)

    def decide(self, row):
        if not row:return self.hold,False
        self.hold=0
        if row['frame']<=self.opening:return 0,False
        scene=row['scene'];frame=row['frame']
        if self.index==len(self.cases):
            if scene=='title':self.returned=True;return 0,True
            if scene=='battle':return 512,False
            if scene=='practice':
                if row['editing']:return 32,False
                target=row['items'].index('ret_title')
                return (16 if row['cursor']==target else 8 if row['cursor']<target else 4),False
            return 16,False
        case=self.cases[self.index];page,name=case['page'],case['name']
        if self.stage=='navigate':
            if scene=='battle':return 512,False
            if scene!='practice':return 0,False
            if row['editing']:raise ValueError('Unexpected open editor before row navigation')
            if row['page']!=page:return (2 if row['page']<page else 1),False
            target=row['items'].index(name)
            if row['cursor']!=target:return (8 if row['cursor']<target else 4),False
            self.before=row;old=row['config'][name]
            old=old[page]if isinstance(old,list)else old
            self.expected=case.get('value',old-1 if page<2 and name!='position'else old+1)
            self.stage='edit';return 16,False
        if self.stage=='edit':
            if scene!='practice':raise ValueError('Editor unexpectedly left practice menu')
            if row['editing']:
                if row['target']=='regain':return 16,False
                if row['edit_value']!=self.expected:
                    positive=row['edit_value']<self.expected
                    return ((8 if positive else 4)if row['axis']=='vertical'else(2 if positive else 1)),False
                return 16,False
            value=row['config'][name];value=value[page]if isinstance(value,list)else value
            if value!=self.expected:raise ValueError('Editor returned without committing '+name)
            self.stage='apply_wait';self.wait=frame+84;return 32,False
        if self.stage=='apply_wait':
            if frame<self.wait:return 0,False
            if scene!='battle':raise ValueError('Closing practice menu did not resume battle')
            if row['apply']<=self.before['apply']:raise ValueError('Original Apply was not called')
            self.applied=row;self.stage='reset';return 512,False
        if self.stage=='reset':
            if scene=='practice':self.stage='reset_wait';self.action_start=None;self.wait=frame+case.get('soak_frames',108);return 64,False
            return 0,False
        if self.stage=='reset_wait':
            if frame<self.wait:
                if case.get('combat')in ['shoot','tag','shoot_tag','mamizou_defense','mamizou_taiko','mamizou_karasaka','mamizou_upC','mamizou_upC_high','mamizou_forwardC','mamizou_occult','mamizou_spellA']and scene=='battle':
                    if self.action_start is None:self.action_start=frame+case.get('settle_frames',0)
                    if frame<self.action_start:return 0,False
                    self.back=1 if row['teams'][0]['actor']['direction']>0 else 2
                    offset=frame-self.action_start
                    if case['combat']in ['shoot_tag','mamizou_defense','mamizou_taiko','mamizou_karasaka','mamizou_upC','mamizou_upC_high','mamizou_forwardC','mamizou_occult','mamizou_spellA']:
                        self.hold=self.timed_keys(frame)
                    else:self.hold=(32 if offset<120 and offset%48<12 else 0)if case['combat']=='shoot'else(128 if offset in [0,252]else 0)
                    return self.hold,False
                if case.get('combat')=='pursuit'and scene=='battle':
                    p,q=[t['actor']for t in row['teams']];dx=q['x']-p['x'];dy=q['y']-p['y']
                    self.hold=(1 if dx<0 else 2)if abs(dx)>65 else 0
                    if abs(dy)>40:self.hold|=4 if dy<0 else 8
                    return self.hold|(16 if abs(dx)<100 and abs(dy)<80 else 0),False
                return 0,False
            if scene!='battle' or row['restart']<=self.applied['restart']:raise ValueError('Physical reset did not restart practice')
            self.samples.append(dict(page=page,name=name,expected=self.expected,before=self.before,applied=self.applied,reset=row,
                combat=case.get('combat'),trial_start=self.action_start,trial_end=frame))
            self.index+=1;self.stage='navigate';return 0,False
        raise ValueError(self.stage)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['assets','driver','fixture','output']:p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--producer',type=Path,help='Replay producer physical.bin using its pinned observer; no policy loaded.')
    p.add_argument('--case-plan',type=Path,help='Explicit physical UI choices: array of page,name,value,optional soak_frames. No game state loaded.')
    p.add_argument('--arrows',default='',help='Physical P0 master selection arrows,comma separated.')
    p.add_argument('--slave-arrows',default='',help='Physical P0 slave selection arrows,comma separated.')
    p.add_argument('--gpu',action='store_true');p.add_argument('--render-every',type=int,default=120)
    p.add_argument('--frames',type=int,default=14000);p.add_argument('--timeout',type=int,default=240)
    p.add_argument('--workspace',type=Path,default=ROOT/'sandbox/replay-worker',help='One shared private resource bank; each invocation still starts a cold process.')
    p.add_argument('--trace-command-change',action='store_true',help='Diagnostic only: delegate and log original master command_change preconditions.')
    p.add_argument('--trace-raccoon',action='store_true',help='Read-only stock/timer and motion-5996 child lifetime diagnostics.')
    p.add_argument('--audit-no-object-trace',action='store_true',help='Frozen-input observer control: disable only the delegated SetObject logger.')
    args=p.parse_args();executed_source=Path(__file__).read_bytes();cases=json.loads(args.case_plan.read_text('utf8'))if args.case_plan else[dict(page=p,name=n)for p,n in SETTINGS]
    assert isinstance(cases,list)and cases and all(0<=v['page']<=3 and isinstance(v['name'],str)and v.get('soak_frames',108)>=108 for v in cases)
    if args.gpu and not args.producer:p.error('GPU verification requires frozen producer')
    if args.audit_no_object_trace and not args.producer:p.error('Observer control requires frozen producer')
    args.trace_objects=not args.audit_no_object_trace
    out=fresh_output(args.output);out.mkdir()
    if not args.workspace.exists():prepare(args.assets,args.workspace)
    lease=Lease(args.workspace,args.assets);atexit.register(lease.close);bank=lease.bank
    pins={n:sha(args.fixture/n)for n in ['system.dat','score.dat']}
    for n in pins:shutil.copyfile(args.fixture/n,bank/n)
    source=OBSERVER;physical=None;producer_report=None
    if args.producer:
        plan0=json.loads((args.producer/'plan.json').read_text('utf8'));producer_report=json.loads((args.producer/'report.json').read_text('utf8'))
        args.trace_command_change=plan0.get('trace_command_change',False)
        args.trace_raccoon=plan0.get('trace_raccoon',False)
        cases=[dict(page=v[0],name=v[1])if isinstance(v,list)else v for v in plan0['settings']]
        assert sha(args.producer/'generator.py')==plan0['generator_sha256']
        assert sha(args.producer/'plan.json')==producer_report['plan_sha256']
        assert pins==plan0['fixture_sha256'] and sha(args.assets/'manifest.json')==plan0['manifest_sha256']
        source=next(ast.literal_eval(n.value)for n in ast.parse((args.producer/'generator.py').read_text('utf8')).body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='OBSERVER'for t in n.targets))
        physical=(args.producer/'physical.bin').read_bytes();assert sha(args.producer/'physical.bin')==producer_report['physical_sha256']
        frames,pads=struct.unpack_from('<II',physical,8);assert physical[:8]==b'TH155INP'and pads==0 and len(physical)==16+frames*256
        (out/'physical.bin').write_bytes(physical)
    legacy_object_guard=False
    if args.audit_no_object_trace and 'TRACE_OBJECTS'not in source:
        marker='if(!PracticeProbe.objectTraceInstalled'
        assert source.count(marker)==1,'Frozen observer has no unique object logger to disable'
        source=source.replace(marker,'if(TRACE_OBJECTS && !PracticeProbe.objectTraceInstalled');legacy_object_guard=True
    serializer=JSON_SERIALIZER
    clock=b'::Now <- 1000;NativeWindowHost.TimeMS <- function(){return Now;};NativeWindowHost.SleepMS <- function(ms){Now+=ms;};\n'
    entry=clock+(args.assets/'battle_host.nut').read_bytes()+serializer.encode('ascii')+source.replace('GPU_MODE',str(args.gpu).lower()).replace('DRAW_EVERY',str(args.render_every)).replace('TRACE_COMMAND_CHANGE',str(args.trace_command_change).lower()).replace('TRACE_RACCOON',str(args.trace_raccoon).lower()).replace('TRACE_OBJECTS',str(args.trace_objects).lower()).encode('ascii')
    (bank/'battle_host.nut').write_bytes(entry);(out/'entry.nut').write_bytes(entry);(out/'generator.py').write_bytes(executed_source)
    (out/'support.py').write_bytes((ROOT/'tools/native_practice_support.py').read_bytes())
    plan=dict(driver_sha256=sha(args.driver),manifest_sha256=sha(args.assets/'manifest.json'),fixture_sha256=pins,fixture=str(args.fixture.resolve()),entry_sha256=sha(out/'entry.nut'),generator_sha256=sha(out/'generator.py'),settings=cases,arrows=args.arrows,slave_arrows=args.slave_arrows,actor_scene_or_config_writes=False,original_methods_only_delegated=True,producer=str(args.producer)if args.producer else None,workspace=str(args.workspace.resolve()),full_resource_copy=False)
    if args.case_plan:
        shutil.copyfile(args.case_plan,out/'case-plan.json');plan['case_plan_sha256']=sha(out/'case-plan.json')
    plan['support_sha256']=sha(out/'support.py')
    plan['trace_command_change']=args.trace_command_change
    plan['trace_raccoon']=args.trace_raccoon
    plan['object_trace_enabled']=args.trace_objects
    plan['observer_control_legacy_guard_added']=legacy_object_guard
    write(out/'plan.json',plan);started=time.monotonic();timed_out=[];policy_error=None;done=False
    if args.producer:
        command=[str(args.driver.resolve()),str(bank.resolve())]
        command+=['--offscreen','--physical-inputs',str((out/'physical.bin').resolve()),'--frames',str(frames),'--render-every',str(args.render_every)]if args.gpu else[str((out/'physical.bin').resolve())]
        with(out/'stdout.txt').open('wb')as stdout,(out/'stderr.txt').open('wb')as stderr:run=subprocess.run(command,stdout=stdout,stderr=stderr,timeout=args.timeout)
        returncode=run.returncode;done=True
    else:
        opening=make_inputs('practice',args.arrows.split(',')if args.arrows else[],0,slave_arrows=args.slave_arrows.split(',')if args.slave_arrows else[])+[bytes(256)]*300;policy=PhysicalPolicy(len(opening),cases);rows=[];mask=0
        from check_native_table import decode,data_only
        keyboard=data_only(decode(args.fixture/'system.dat'))[b'input'][b'key'][0]
        mapping=[(bit,keyboard[name.encode()])for bit,name in [(1,'left'),(2,'right'),(4,'up'),(8,'down'),(16,'b0'),(32,'b1'),(64,'b2'),(128,'b3')]]+[(512,1)]
        with(out/'stdout.txt').open('wb')as stdout,(out/'stderr.txt').open('wb')as stderr:
            child=subprocess.Popen([str(args.driver.resolve()),str(bank.resolve()),'-'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=stderr,bufsize=0)
            def deadline():
                if child.poll()is None:timed_out.append(True);child.kill()
            timer=threading.Timer(args.timeout,deadline);timer.start()
            try:
                child.stdin.write(b'TH155INP'+struct.pack('<II',0,0))
                for index in range(args.frames):
                    row=bytearray(256)
                    if index<len(opening):row=opening[index]
                    else:
                        timed=policy.timed_keys(index+1)
                        if timed is not None:mask=timed
                        for bit,code in mapping:
                            if mask&bit:row[code]=128
                    try:child.stdin.write(bytes(row))
                    except BrokenPipeError:break
                    line=child.stdout.readline();stdout.write(line);match=re.fullmatch(rb'PRACTICE_STEP (\d+) (.*)\r?\n',line)
                    if not match:break
                    assert int(match[1])==index+1;rows.append(bytes(row));state=json.loads(match[2]);mask,done=policy.decide(state)
                    if done:break
            except Exception as error:policy_error=str(error)
            finally:
                try:child.stdin.close()
                except BrokenPipeError:pass
                child.wait();timer.cancel()
        frames=len(rows);returncode=child.returncode
        (out/'physical.bin').write_bytes(b'TH155INP'+struct.pack('<II',frames,0)+b''.join(rows))
        write(out/'settings-samples.json',policy.samples)
    text=(out/'stderr.txt').read_text('cp932',errors='replace')
    errors=re.findall(r'AN ERROR HAS OCCUR(?:E|RE)D \[([^\r\n]*)\]',text)
    states=[json.loads(l[len('PRACTICE_STATE '):])for l in text.splitlines()if l.startswith('PRACTICE_STATE ')]
    write(out/'states.json',states)
    options=[json.loads(l[len('PRACTICE_OPTIONS '):])for l in text.splitlines()if l.startswith('PRACTICE_OPTIONS ')]
    write(out/'options.json',options)
    resources=[json.loads(l[len('PRACTICE_RESOURCE '):])for l in text.splitlines()if l.startswith('PRACTICE_RESOURCE ')]
    write(out/'resource-events.json',resources)
    if args.trace_raccoon:
        raccoon=[json.loads(l[len('RACCOON_STATE '):])for l in text.splitlines()if l.startswith('RACCOON_STATE ')]
        write(out/'raccoon-events.json',raccoon)
    (out/'assets').mkdir()
    for name in pins:shutil.copyfile(bank/name,out/'assets'/name)
    window=json.loads((out/'stdout.txt').read_text('ascii'))if args.gpu and returncode==0 else None
    updates=window['updates']if window else len((out/'stdout.txt').read_bytes().splitlines())
    checks=dict(exit_zero=returncode==0,no_VM_error=not errors,all_updates=updates==frames,policy_completed=done and not policy_error and not timed_out,returned_title=bool(states)and states[-1]['scene']=='title',fixture_unchanged=all(sha(args.fixture/n)==h for n,h in pins.items()))
    if args.producer:
        checks['frozen_state_trajectory_exact']=states==json.loads((args.producer/'states.json').read_text('utf8'))
        if(args.producer/'resource-events.json').exists():
            checks['frozen_resource_events_exact']=resources==json.loads((args.producer/'resource-events.json').read_text('utf8'))
        else:checks['legacy_producer_has_no_resource_events']=not resources
        checks['producer_passed']=producer_report['passed']
        if args.trace_raccoon:
            old=json.loads((args.producer/'raccoon-events.json').read_text('utf8'))
            if args.audit_no_object_trace:
                def core(values):
                    result=[];last=None
                    for v in values:
                        item={k:x for k,x in v.items()if k not in ['frame','summons']}
                        if item!=last:result.append(dict(frame=v['frame'],state=item));last=item
                    return result
                checks['core_raccoon_unchanged_without_object_trace']=core(raccoon)==core(old)
                checks['object_observer_really_disabled']=not any(v.get('summons')for v in raccoon)
            else:checks['frozen_raccoon_events_exact']=raccoon==old
    else:checks['all_requested_edits_apply_and_reset']=len(policy.samples)==len(cases)
    if args.gpu:checks['gpu_no_missing_visuals']=bool(window and window['frames_with_missing_visuals']==0)
    report=dict(passed=all(checks.values()),checks=checks,errors=errors,policy_error=policy_error,frames=frames,completed_settings=len(policy.samples)if not args.producer else producer_report['completed_settings'],settings_total=len(cases)if not args.producer else producer_report['settings_total'],plan_sha256=sha(out/'plan.json'),physical_sha256=sha(out/'physical.bin'),elapsed_seconds=time.monotonic()-started,window=window,original_state_or_pixels_compared=False,all_setting_choices_or_character_specific_settings_accepted=False)
    write(out/'report.json',report);lease.close();print(json.dumps({k:v for k,v in report.items()if k!='window'}));return 0 if report['passed']else 1


if __name__=='__main__':raise SystemExit(main())
