"""Read-only input-entry observation for actual production-browser replay actors."""
import json

OBSERVER = br'''
local replayEntryFrame=0,replayEntryInit=vs.Initialize;
vs.Initialize=function(param){
 local result=replayEntryInit.call(this,param),trace="NativeFunctionTrace"in getroottable();
 print(format("REPLAY_ENTRY_TRACE %s\n",trace.tostring()));
 if(trace)NativeFunctionTrace.Reset();
 foreach(side,t in battle.team)foreach(kind,role in ["master","slave"]){
  local a=t[role],who=role=="master"?t.master_name:t.slave_name,count=0;
  if(trace)NativeFunctionTrace.Watch(a,format("%d:%d:%s",side,kind,who));
  foreach(name in REPLAY_ENTRY_NAMES[who])if(name in a && typeof a[name]=="function"){
   ++count;if(trace)NativeFunctionTrace.WatchMethod(a,name,a[name]);
  }
  print(format("REPLAY_ENTRY_WATCH %d %d %s %d\n",side,kind,who,count));
 }
 if(trace)NativeFunctionTrace.Enable();return result;
};
local replayEntryAdvance=AdvanceLocalBattle;
::AdvanceLocalBattle=function(l,r,f){
 ++replayEntryFrame;
 if("NativeFunctionTrace"in getroottable())NativeFunctionTrace.Tick(replayEntryFrame);
 local result=replayEntryAdvance(l,r,f);
 if(loop.GetCurrentScene()==vs && "team"in battle && battle.team.len()==2){
  foreach(side,t in battle.team)foreach(kind,a in [t.master,t.slave])
   print(format("MOVE_STATE %d %d %d %d %d %d %d %.9g %.9g %.9g %.9g %.9g %.9g %.9g %.9g %d %d %d\n",
    replayEntryFrame,battle.count,battle.state,("round"in battle)?battle.round:-1,side,kind,t.life,
    a.x,a.y,a.vx,a.vy,a.direction,t.mp.tofloat(),t.sp.tofloat(),t.op.tofloat(),a.motion,a.keyTake,a.keyFrame));
 }
 return result;
};
'''


def observer(catalog):
    names={r['character']:r['observation_method_names'] for r in catalog['roles']}
    return ('::REPLAY_ENTRY_NAMES <- '+json.dumps(names,separators=(',',':'))+';\n').encode('ascii')+OBSERVER


def collect(output,text,metadata):
    states=[r.removeprefix('MOVE_STATE ') for r in text.splitlines() if r.startswith('MOVE_STATE ')]
    functions=[r.removeprefix('NATIVE_FUNCTION ') for r in text.splitlines() if r.startswith('NATIVE_FUNCTION ')]
    watched=[r.removeprefix('REPLAY_ENTRY_WATCH ').split() for r in text.splitlines() if r.startswith('REPLAY_ENTRY_WATCH ')]
    expected=[(str(side),str(kind),metadata['master_name' if kind==0 else 'slave_name'][side])for side in range(2)for kind in range(2)]
    tracing='REPLAY_ENTRY_TRACE true' in text
    checks=dict(actual_four_actor_bindings=[tuple(r[:3])for r in watched]==expected,
                original_methods_available=bool(watched)and all(int(r[3])>0 for r in watched),
                actual_four_actor_states=bool(states)and len(states)%4==0)
    if tracing:checks['actual_native_function_calls']=any(r.split()[1]=='c' for r in functions)
    (output/'states.txt').write_text('\n'.join(states)+'\n','ascii')
    (output/'functions.txt').write_text('\n'.join(functions)+'\n','ascii')
    return dict(checks=checks,state_rows=len(states),function_events=len(functions),diagnostic_trace_enabled=tracing,watched=watched,
                full_move_or_character_accepted=False,original_full_states_or_pixels=False)
