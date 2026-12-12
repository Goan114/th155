"""Cold native UI replay of captured effective inputs and original script clocks.

Supply initial effect seed, input fixture and clock results. Optional
--replay-op-visits/--replay-cursor-visits pair captured callback counts
for diagnosis only. --replay-cursor-order pairs task order on target changes.
--serial-effects requires a serial reference and preserves actual RNG draws.
No mid-session state/particle restoration or captured render rows are used.
"""
import argparse,hashlib,json,struct,subprocess,re,os
from collections import Counter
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
  def distance(target):
   return max(abs(new['cursor_'+a]-(.8*old['cursor_'+a]+.2*target['cursor_target_'+a]))for a in axes)
  if min(distance(old),distance(new))>.001:continue  # direct reset, no inferred order
  (before if distance(old)<distance(new)else after).append(i)
 return before,after

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--original',type=lambda v:Path(v).resolve(),required=True)
 p.add_argument('--output',type=lambda v:Path(v).resolve(),required=True)
 p.add_argument('--host-override',action='append',type=lambda v:Path(v).resolve(),default=[])
 p.add_argument('--driver',type=lambda v:Path(v).resolve(),default=ROOT/'bin/th155-input.exe')
 p.add_argument('--serial-effects',action='store_true')
 p.add_argument('--through',help='End at this actual Present, excluding subsequent inputs and clock calls.')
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
 assets=ROOT/'build/prepared-resources';work=ROOT/'sandbox/replay-worker';bank=work/'assets';fixture=ROOT/'profiles/default';keys=next(k for k in data_only(decode(fixture/'system.dat'))[b'input'][b'key']if all(0<=k[n]<256 for n in [b'b0',b'down']))
 rows=[]
 for r in trace:
  values=list(map(int,r[12:]));assert len(values)==14;bits=bytearray(256);x,y=values[:2]
  for active,key in [(x<0,b'left'),(x>0,b'right'),(y<0,b'up'),(y>0,b'down')]+[(values[2+i]>0,('b'+str(i)).encode())for i in range(6)]:
   if active:bits[keys[key]]=128
  if values[12]>0:bits[keys[b'b10']]=128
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
  local scene=loop.GetCurrentScene();foreach(i,k in ["title","config","key_config","character_select"])if(k in menu && scene==menu[k])phase=i+1;
  if("cursor"in menu && "rot"in menu.cursor){rotation=menu.cursor.rot;px=menu.cursor.x;py=menu.cursor.y;scale=menu.cursor.scale;}
  if("title"in menu && "op"in menu.title && menu.title.op!=null && "current"in menu.title.op)current=menu.title.op.current;
 }
 print(format("UI_STATE %d %d %d %.9g %.9g %.9g %.9g %d\\n",uiFrame,phase,current,rotation,px,py,scale,UiClockAt));
 if(phase==4)print(format("UI_SELECT %d %d %.9g\\n",uiFrame,menu.character_select.count,menu.character_select.anime.data[6].rot));
 if(uiFrame in uiCases){local file=file("OUT/"+uiCases[uiFrame]+".packet","wb");foreach(ch in packet)file.writen(ch,'b');file.close();}
 return "UI_STEP "+uiFrame;
};
'''.replace('REPLAYCURSOR',str(a.replay_cursor_visits).lower()).replace('CURSORVISITS',json.dumps(cursor_visits)).replace('REPLAYOP',str(a.replay_op_visits).lower()).replace('OPVISITS',json.dumps([sum(r[0]+1==frame and r[2]==1 for r in clocks)for frame in range(frames+1)])).replace('CASES','{'+','.join('['+str(k)+']="'+v+'"'for k,v in cases.items())+'}').replace('OUT',out.as_posix())
 reference_serial=(last.parent/'serial-effects.txt').is_file()
 if a.serial_effects:
  assert reference_serial and 'current_dispatch_flag=1' in (last.parent/'serial-effects.txt').read_text()
  probe='\nNativeMenuEffects.parallel=false;\n'+probe
 if a.replay_cursor_order:
  order='\nlocal uiEarly={'+','.join('['+str(k)+']=true'for k in before_targets)+'},uiLate={'+','.join('['+str(k)+']=true'for k in after_targets)+'};'
  probe=order+probe.replace('if(uiCursorBudget>0)','if(uiCursorBudget>0 && !(UiReplayFrame in uiLate))').replace('local packet=uiStep','if(UiReplayFrame in uiEarly){--uiCursorBudget;uiCursorUpdate.call(menu.cursor);}\n local packet=uiStep')
 entry=prefix.encode()+(assets/'battle_host.nut').read_bytes()+probe.encode();(out/'entry.nut').write_bytes(entry);before={n:(bank/n).read_bytes()if(bank/n).exists()else None for n in PRIVATE};lease=None;host_backups={}
 for host in a.host_override:
  assert host.name.endswith('.nut')and sha(bank/host.name)==json.loads((assets/'manifest.json').read_text('utf8'))[host.name]
  previous=out/('previous-'+host.name);os.link(bank/host.name,previous);host_backups[host.name]=previous
 try:
  lease=Lease(work,assets)
  for host in a.host_override:
   temporary=bank/(host.name+'.ui-host.tmp');assert not temporary.exists();temporary.write_bytes(host.read_bytes());temporary.replace(bank/host.name)
  for n in ['system.dat','score.dat']:(bank/n).write_bytes((fixture/n).read_bytes())
  (bank/'battle_host.nut').write_bytes(entry);cmd=[str(a.driver),str(bank),str(physical)]
  with(out/'stdout.txt').open('wb')as stdout,(out/'stderr.txt').open('wb')as stderr:r=subprocess.run(cmd,stdout=stdout,stderr=stderr,timeout=90,env={**os.environ,"TH155_EFFECT_TRACE_OUTPUT":str(out/"random-native.bin")})
 finally:
  if lease is None:lease=Lease(work,assets)
  for n,raw in before.items():
   p=bank/n
   if raw is None:
    if p.exists():p.unlink()
   else:t=p.with_name(p.name+'.ui-sequence.tmp');assert not t.exists();t.write_bytes(raw);t.replace(p)
  for name,previous in host_backups.items():
   temporary=bank/(name+'.ui-host-restore.tmp');assert not temporary.exists();os.link(previous,temporary);temporary.replace(bank/name)
  restored=all(sha(bank/name)==sha(previous)for name,previous in host_backups.items())and all(((bank/n).read_bytes()if(bank/n).exists()else None)==raw for n,raw in before.items());lease.close()
 text=(out/'stderr.txt').read_text('cp932','replace');states=[l.split()[1:]for l in text.splitlines()if l.startswith('UI_STATE ')];phase_diff=[]
 for state,ref in zip(states,trace):
  if int(state[1])!=int(ref[1]):phase_diff.append([int(state[0]),int(state[1]),int(ref[1])])
 report=dict(host_overrides={host.name:sha(host)for host in a.host_override},scope=__doc__,exit=r.returncode,all_updates=len(states)==frames,private_files_restored=restored,frames=frames,initial_seed=seed,clock_values=len(clocks),clocks_consumed=int(states[-1][-1])if states else None,cases={name:dict(frame=frame,packet_sha256=sha(out/(name+'.packet'))if(out/(name+'.packet')).exists()else None)for frame,name in cases.items()},phase_mismatches=len(phase_diff),first_phase_mismatches=phase_diff[:12],no_state_restoration=True,manifest_sha256=sha(assets/'manifest.json'),driver_sha256=sha(a.driver),driver=str(a.driver),verifier_sha256=sha(Path(__file__)))
 clock_calls=[list(map(int,l.split()[1:]))for l in text.splitlines()if l.startswith('UI_CLOCK ')]
 report.update(clock_request_counts(clocks,clock_calls,len(states)))
 clock_diff=[dict(read=i,original_frame=ref[0]+1,native_frame=got[1],original_role=ref[2])for i,(ref,got)in enumerate(zip(clocks,clock_calls))if ref[0]+1!=got[1]]
 report.update(op_callback_schedule_replayed=a.replay_op_visits,cursor_callback_schedule_replayed=a.replay_cursor_visits,natural_task_order=not(a.replay_op_visits or a.replay_cursor_visits),clock_schedule_mismatches=len(clock_diff),first_clock_schedule_mismatches=clock_diff[:12],clock_reads_complete=len(clock_calls)==len(clocks),tail_after_last_capture_excluded=True)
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
 report['same_present_ready']=not any(v['mismatches']for v in coordinates.values()) and r.returncode==0 and restored and len(states)==frames and not phase_diff and not clock_diff and report['clock_reads_complete']and not op_diff and not rotation_diff
 (out/'report.json').write_bytes((json.dumps(report,indent=2)+'\n').encode());print(json.dumps(report));return 0 if report['same_present_ready'] else 1
if __name__=='__main__':raise SystemExit(main())
