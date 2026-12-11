"""Inspect and exercise original practice macro UI with physical keys and real devices."""
import argparse,hashlib,json,re,shutil,struct,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
from native_practice_support import make_inputs
from native_replay_workspace import Lease
from replay_info import read_tracks
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def execute(a,bank):
 for n in ['system.dat','score.dat']:shutil.copyfile(a.fixture/n,bank/n)
 expected_frames=211
 if a.source_macro:
  _,source_tracks=read_tracks(a.source_macro.read_bytes(),expected_version=0)
  assert len(source_tracks)==1 and len(source_tracks[0])>1 and source_tracks[0][-1]==16384
  expected_frames=len(source_tracks[0])
 rows=make_inputs('practice',['down','down','right'],0);labels={}
 def idle(n):rows.extend([bytes(256)]*n)
 def key(code,n=45):
  k=bytearray(256);k[code]=128;rows.append(k);idle(n)
 def sample(n):labels[len(rows)]=n
 idle(300);sample('ready');key(1);sample('page0')
 for page in range(1,4):key(205);sample('page'+str(page))
 if not a.inspect_only:
  if a.source_macro is None:
   for _ in range(3):key(208,20)
   sample('record_selected');key(44,90);sample('recording')
   for i in range(120):
    keys=bytearray(256)
    if i<30:keys[205]=128
    if 40<=i<55:keys[44]=128
    rows.append(keys)
   sample('record_tail');key(1,90);sample('stopped')
  if a.play:
   for _ in range(2):key(208,20)
   sample('play_selected');key(44,expected_frames//2 if a.source_macro else 90);sample('playing')
   idle(2*expected_frames if a.source_macro else 200);sample('play_looped');key(1,90);sample('play_stopped')
 probe=r'''
local advance=AdvanceLocalBattle,frame=0,beginPlays=0;
::FontRenderPacket=function(){return "[]";};
local save=NativeReplayHost.Save;
NativeReplayHost.Save=function(handle,path,version,metadata){local result=save(handle,path,version,metadata);print(format("MACRO_SAVE %s %d %s\n",path,version,result.tostring()));return result;};
local beginPlay=NativeReplayHost.BeginPlay;
NativeReplayHost.BeginPlay=function(handle,slot){++beginPlays;return beginPlay(handle,slot);};
local json;json=function(v){local t=typeof v;if(t=="null")return "null";if(t=="bool")return v?"true":"false";
 if(t=="integer"||t=="float")return v.tostring();if(t=="string")return "\""+v+"\"";
 local out=t=="array"?"[":"{",comma="";foreach(k,x in v){out+=comma+(t=="array"?"":"\""+k+"\":")+json(x);comma=",";}return out+(t=="array"?"]":"}");};
::AdvanceLocalBattle=function(l,r,f){Now+=16;++frame;local packet=advance(l,r,f);
 if(frame in MACRO_LABELS){
  local top=loop.GetCurrentScene(),isMenu=top==menu.practice;
  local state={frame=frame,menu=isMenu,macro_state=battle.macro_state,count=battle.count,begin_plays=beginPlays};
  if(isMenu){state.page <- menu.practice.cursor_page.val;state.cursor <- menu.practice.cursor_item.val;state.items <- menu.practice.item_list[state.page];}
  if("recorder"in battle && battle.recorder!=null)state.tracks <- NativeReplayHost.Snapshot(battle.recorder.handle);
  if("recorder"in battle && battle.recorder!=null){state.automatic <- battle.recorder.automatic;state.native_device <- NativePlayerInputHost.IsDevice(battle.recorder.devices[0]);}
  if("macro_file_name"in battle)state.file <- battle.macro_file_name;
  print("MACRO_POINT "+MACRO_LABELS[frame]+" "+json(state)+"\n");
 }
 return format("MACRO_STEP %d",frame);
};
'''
 decl='::MACRO_LABELS <- {'+','.join('['+str(k)+']="'+v+'"'for k,v in labels.items())+'};\n'
 clock=b'::Now <- 1000;NativeWindowHost.TimeMS <- function(){return Now;};NativeWindowHost.SleepMS <- function(ms){Now+=ms;};\n'
 entry=clock+(a.assets/'battle_host.nut').read_bytes()+decl.encode()+probe.encode();(bank/'battle_host.nut').write_bytes(entry);(a.output/'entry.nut').write_bytes(entry)
 physical=a.output/'physical.bin';physical.write_bytes(b'TH155INP'+struct.pack('<II',len(rows),0)+b''.join(rows))
 with(a.output/'stdout.txt').open('wb')as out,(a.output/'stderr.txt').open('wb')as err:
  run=subprocess.run([str(a.driver.resolve()),str(bank.resolve()),str(physical.resolve())],stdout=out,stderr=err,timeout=90)
 text=(a.output/'stderr.txt').read_text('cp932',errors='replace');states={}
 for line in text.splitlines():
  if line.startswith('MACRO_POINT '):_,label,raw=line.split(' ',2);states[label]=json.loads(raw)
 errors=re.findall(r'AN ERROR HAS OCCUR(?:E|RE)D \[([^\r\n]*)\]',text)
 coverage=dict(all_checkpoints=set(states)==set(labels.values()),all_updates=(a.output/'stdout.txt').read_bytes().splitlines()==[f'MACRO_STEP {i}'.encode()for i in range(1,len(rows)+1)])
 files=[]
 if not a.inspect_only:
  if a.source_macro is None:
   coverage['record_menu_target']=states.get('record_selected',{}).get('cursor')==4
   coverage['automatic_native_recording']=all(states.get(n,{}).get('macro_state')==1 and states.get(n,{}).get('automatic')and states.get(n,{}).get('native_device')for n in ['recording','record_tail'])
   coverage['record_updates_advance']=bool(states.get('record_tail',{}).get('tracks'))and states['record_tail']['tracks'][0][1]-states['recording']['tracks'][0][1]==120
   coverage['stop_restores_menu']=states.get('stopped',{}).get('macro_state')==0 and states.get('stopped',{}).get('menu',False)
  for path in [bank/'macro/marisa_reimu_1.mcr']:
   if not path.exists():continue
   raw=path.read_bytes();version=struct.unpack_from('<I',raw,5)[0];metadata,tracks=read_tracks(raw,expected_version=0)
   archived=a.output/'recorded.mcr';shutil.copyfile(path,archived)
   files.append(dict(path=str(archived),worker_path=str(path),sha256=sha(path),version=version,frames=list(map(len,tracks)),active_words=[sum(v!=0 for v in t)for t in tracks],metadata=metadata))
  coverage['loaded_nonempty_macro'if a.source_macro else'saved_nonempty_macro']=len(files)==1 and files[0]['frames']==[expected_frames]and files[0]['active_words'][0]>0
  if a.source_macro:
   coverage['source_macro_unchanged']=sha(bank/'macro/marisa_reimu_1.mcr')==sha(a.source_macro)
   coverage['no_recording_during_source_play']=not re.findall(r'^MACRO_SAVE ',text,re.M)
  if a.play:
   coverage['play_menu_target']=states.get('play_selected',{}).get('cursor')==3
   playing=states.get('playing',{});looped=states.get('play_looped',{});ended=states.get('play_stopped',{})
   coverage['real_playback_consumption']=playing.get('macro_state')==2 and playing.get('automatic')and bool(playing.get('tracks'))and 0<playing['tracks'][0][0]<expected_frames
   coverage['recorded_end_cue_loops']=looped.get('macro_state')==2 and looped.get('begin_plays',0)>=(3 if a.source_macro else 2)and bool(looped.get('tracks'))and 0<looped['tracks'][0][0]<expected_frames
   coverage['pause_stops_playback']=ended.get('macro_state')==0 and ended.get('menu',False)
 result=dict(passed=run.returncode==0 and not errors and all(coverage.values()),scope=__doc__,inspection_only=a.inspect_only,states=states,errors=errors,exit_code=run.returncode,saves=re.findall(r'^MACRO_SAVE (.+)$',text,re.M),coverage=coverage,files=files,
  driver_sha256=sha(a.driver),base_manifest_sha256=sha(a.assets/'manifest.json'),entry_sha256=sha(bank/'battle_host.nut'),physical_sha256=sha(physical),scene_or_device_replaced=False,render_serialization_suppressed=True,original_state_compared=False,pixels_compared=False,
  workspace=str(bank.parent),full_resource_copies=0,fixture_sha256={n:sha(a.fixture/n)for n in ['system.dat','score.dat']},
  source_macro=str(a.source_macro)if a.source_macro else None,source_macro_sha256=sha(a.source_macro)if a.source_macro else None)
 (a.output/'report.json').write_text(json.dumps(result,indent=2)+'\n','utf8');print(json.dumps(result));return 0 if result['passed']else 1

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['assets','driver','output']:p.add_argument('--'+n,type=Path,required=True)
 p.add_argument('--fixture',type=Path,default=ROOT/'profiles/default')
 p.add_argument('--source-macro',type=Path,help='Play an owned version0 macro instead of recording a new one.')
 p.add_argument('--inspect-only',action='store_true');p.add_argument('--play',action='store_true')
 a=p.parse_args()
 if a.source_macro:
  if a.inspect_only:p.error('--source-macro cannot be combined with --inspect-only')
  a.play=True
 a.output.mkdir();(a.output/'verifier.py').write_bytes(Path(__file__).read_bytes())
 lease=Lease(ROOT/'sandbox/replay-worker',a.assets)
 target=lease.bank/'macro/marisa_reimu_1.mcr';before=None;loaded=False
 try:
  target.parent.mkdir(exist_ok=True)
  before=target.read_bytes()if target.exists()else None;loaded=True
  if before is not None:(a.output/'previous-worker.mcr').write_bytes(before)
  if a.source_macro:shutil.copyfile(a.source_macro,target)
  return execute(a,lease.bank)
 finally:
  try:
   if loaded:
    if before is None:
     if target.exists():target.unlink()
    else:target.write_bytes(before)
    (a.output/'worker-restoration.json').write_text(json.dumps(dict(
     previous_macro_sha256=hashlib.sha256(before).hexdigest()if before is not None else None,
     restored=target.read_bytes()==before if before is not None else not target.exists()))+'\n','utf8')
  finally:lease.close()
if __name__=='__main__':raise SystemExit(main())
