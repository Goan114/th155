"""Cold replay to one original battle count, then compare every RGBA pixel.

No battle-state or captured-particle restoration. Explicit initial preferences,
owned neutral replay, physical key tape and native startup clock are fixtures.
"""
import argparse,hashlib,json,re,struct,subprocess,sys
from pathlib import Path
import numpy as np
from PIL import Image
from native_replay_workspace import Lease,PRIVATE
from talk_resources import expression
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from check_native_table import decode,data_only

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def stage_clock_tape(reference,state):
 # Only the inherited concert script consumes real time in this stage set.
 # The stage initialization stores the first reading in begin. The rest
 # come from one Update closure, exactly once per advancing Present.
 path=reference/'draw/script-clock.bin'
 if state.get('background/id')not in (43,46)or not path.exists():return [],None
 data=path.read_bytes()
 magic,count,stride,overflow,installed=struct.unpack_from('<8s4I',data)
 assert (magic,stride,overflow,installed)==(b'TH155CLK',24,0,1)
 rows=list(struct.iter_unpack('<6I',data[24:]));assert len(rows)==count
 begin=state['background/begin'];updates=state['background/count']
 reads=rows[-updates-1:]
 assert len(reads)==updates+1 and reads[0][1]==begin and all(r[2]==0 for r in reads)
 if updates:
  assert len({r[3]for r in reads[1:]})==1 and reads[0][3]!=reads[1][3]
  assert all(b[0]==a[0]+1 for a,b in zip(reads[1:],reads[2:]))
  assert reads[-1][0]<2048
 if state['background/id']==46 and updates:
  assert (reference/'draw/stage-switch.txt').read_text()=='1000' and updates==200
  initial=rows[-updates-2]
  assert initial[2]==0 and initial[0]<reads[0][0] and initial[3]!=reads[0][3]
  reads.insert(0,initial)
 return [r[1] for r in reads],dict(source_sha256=sha(path),reads=len(reads),first=reads[0][1],begin=begin,last=reads[-1][1],updates=updates)

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['reference','replay','output']:p.add_argument('--'+n,type=lambda v:Path(v).resolve(),required=True)
 p.add_argument('--hash-only-on-pass',action='store_true',help='Keep hashes instead of duplicate native readbacks for exact paired backgrounds. Retain failures and original references.')
 p.add_argument('--compact',action='store_true');p.add_argument('--wine',action='store_true');p.add_argument('--warp',action='store_true');p.add_argument('--monitor-only',action='store_true');p.add_argument('--pair-fps-source',action='store_true');p.add_argument('--large-address-diagnostic',action='store_true');p.add_argument('--layers',action='store_true');p.add_argument('--settle',type=int,default=0);a=p.parse_args();out=a.output;assert out.is_relative_to(ROOT/'artifacts');out.mkdir()
 meta=json.loads((a.reference/'metadata.json').read_text('utf8'));assert meta['capture_complete']and meta['battle_counts'][1]==meta['battle_counts'][0]+1 and sha(a.replay)==meta['replay_sha256']
 expected=dict((k,int(v,16))for k,v in(line.split()for line in(a.reference/'draw/state-after.txt').read_text().splitlines()));target=expected['battle/count']
 fps_input=-1
 if a.pair_fps_source:
  assert meta['fps_source']['before']==meta['fps_source']['after']==expected['engine/FPS'];fps_input=expected['engine/FPS'];assert 0<=fps_input<=99
 keys=next(k for k in data_only(decode(ROOT/'profiles/default/system.dat'))[b'input'][b'key']if all(0<=k[n]<256 for n in [b'b0',b'down']))
 rows=[bytes(256)]*150
 def press(key,n):
  b=bytearray(256);b[key]=128;rows.append(bytes(b));rows.extend([bytes(256)]*n)
 press(keys[b'b0'],299)
 for _ in range(5):press(keys[b'down'],20)
 press(keys[b'b0'],150);press(keys[b'b0'],1800)
 def physical(path,tape):path.write_bytes(b'TH155INP'+struct.pack('<II',len(tape),0)+b''.join(tape))
 observer=('\nlocal idleNext=AdvanceLocalBattle,idleStep=0,idleSeen=false;local idleFields='+expression(meta['fields'])+';\n').encode('ascii')+br'''
::AdvanceLocalBattle=function(l,r,f){if(IDLE_FPS_INPUT>=0)f=IDLE_FPS_INPUT;Now+=16;++idleStep;local packet=idleNext(l,r,f);
 if(!idleSeen && "count"in battle && "team"in battle && battle.team.len()==2 && battle.count==IDLE_TARGET){
  idleSeen=true;print(format("IDLE_CAPTURE_STEP %d\n",idleStep));
  if("gauge"in battle && "fps"in battle.gauge){local q=battle.gauge.fps;
   foreach(name in ["kind","value","width","height","digits","filter","x","y","priority","renderSlot","renderSlotOrder","visible"])
    print("IDLE_FPS "+name+" "+q[name]+"\n");}
  foreach(row in idleFields){local value;
   if(row.path[0]=="@fps")value=GetFPS();else{value=getroottable();foreach(key in row.path){
    if(key=="take")key="keyTake";else if(key=="key")key="keyFrame";
    if(key=="frame_raw")value=value.frame*100;else value=value[key];
   }}print(format("IDLE_FIELD %s %.17g\n",row.label,typeof value=="bool"?(value?1:0):value));}
  if(IDLE_MONITOR)return packet;
 }
 return IDLE_MONITOR?"null":packet;
};
'''
 observer=observer.replace(b'IDLE_TARGET',str(target).encode()).replace(b'IDLE_FPS_INPUT',str(fps_input).encode())
 clock,clock_info=stage_clock_tape(a.reference,expected)
 if clock:
  # Feed only clock inputs. No assignments to stage state, transforms or draw data.
  observer=(b'local stageClockValues='+json.dumps(clock).encode('ascii')+br''';
local stageClockIndex=0,clockActive=true,normalTime=::manbow.timeGetTime;
::manbow.timeGetTime=function(){
 if(clockActive && "stage" in getroottable() && "background" in ::stage && typeof ::stage.background=="table" &&
    "actor14" in ::stage.background && "actor4" in ::stage.background)
  return stageClockValues[stageClockIndex++];
 return normalTime();
};
'''+observer.replace(b'idleSeen=true;',b'if(stageClockIndex!=stageClockValues.len())throw "stage clock consumption mismatch";clockActive=false;idleSeen=true;'))
 controlled=meta.get('controlled_stage_switch')
 if controlled is not None:
  assert controlled==1000 and meta['VM_writes']==2 and expected['background/id']==46 and clock_info['updates']==200
  observer=observer.replace(b'local packet=idleNext(l,r,f);',br'''
 if(!idleSeen && "count"in battle && battle.count==1000 && stage.background.id==46){
  local bg=stage.background,old=bg.Update;bg.Update=bg.Switch;bg.Switch=old;
  print("CONTROLLED_STAGE_SWITCH 1000\n");
 }
 local packet=idleNext(l,r,f);''')
 else:assert meta['VM_writes']==0
 if meta.get('case')=='round1':
  observer+=br'''
local roundNext=AdvanceLocalBattle;
::AdvanceLocalBattle=function(l,r,f){local packet=roundNext(l,r,f);
 if("count"in battle && "team"in battle && battle.team.len()==2 && battle.count<=500){
  local signature="";
  foreach(a in NativeActorHost.LiveActors())if(a.render_connected && (a.motion==1000 || a.motion==1001))
   signature+=format(" %d/%d/%d/%d",a.motion,a.take,a.key,a.frame_raw);
  print(format("ROUND %d%s\n",battle.count,signature));
 }
 return packet;
};
'''
 base=b'::Now<-1000;NativeWindowHost.TimeMS<-function(){return Now;};NativeWindowHost.SleepMS<-function(ms){Now+=ms;};\n'+(ROOT/'build/prepared-resources/battle_host.nut').read_bytes()
 work=ROOT/'sandbox/replay-worker';bank=work/'assets';names=PRIVATE|{'replay/phase1.rep'};saved={n:(bank/n).read_bytes()if(bank/n).exists()else None for n in names}
 lease=Lease(work,ROOT/'build/prepared-resources')
 try:
  for n in ['system.dat','score.dat']:(bank/n).write_bytes((ROOT/'profiles/default'/n).read_bytes())
  (bank/'replay/phase1.rep').write_bytes(a.replay.read_bytes());entry=base+b'\n::IDLE_MONITOR<-true;\n'+observer;(out/'entry-monitor.nut').write_bytes(entry);(bank/'battle_host.nut').write_bytes(entry)
  tape=out/'physical.bin';physical(tape,rows)
  run=subprocess.run([str(ROOT/'bin/th155-input.exe'),str(bank),str(tape)],capture_output=True,timeout=90);(out/'monitor-stderr.txt').write_bytes(run.stderr);(out/'monitor-stdout.txt').write_bytes(run.stdout);run.check_returncode()
  text=run.stderr.decode('cp932',errors='replace');found=re.findall(r'IDLE_CAPTURE_STEP (\d+)',text);assert len(found)==1,text[-3000:];step=int(found[0]);physical(tape,rows[:step])
  values=dict(re.findall(r'IDLE_FIELD (\S+) (\S+)',text));assert len(values)==len(meta['fields']);diff=[]
  for f in meta['fields']:
   tag=expected.get(f['label']+'/@type',f['tag']);value=float(values[f['label']]);actual=struct.unpack('<I',struct.pack('<f',value))[0]if tag==0x05000004 else int(value)&0xffffffff
   if actual!=expected[f['label']]:diff.append(dict(field=f['label'],original_word=expected[f['label']],native_word=actual,native_value=value))
  (out/'state-comparison.json').write_text(json.dumps(dict(compared=len(values),differences=diff,physical_steps=step,actor_fractional_phase_available=False),indent=2)+'\n')
  if a.monitor_only:print('State-only observation; no pixel acceptance.\n'+text[text.find('IDLE_CAPTURE_STEP'):]);return 0
  entry=base+b'\n::IDLE_MONITOR<-false;\n'+observer;(out/'entry-render.nut').write_bytes(entry);(bank/'battle_host.nut').write_bytes(entry)
  command=[str(ROOT/'bin/th155-native.exe'),str(bank),'--offscreen','--physical-inputs',str(tape),'--frames',str(step),'--capture',str(out/'frame.rgba')]
  if a.large_address_diagnostic:
   code=bytearray((ROOT/'bin/th155-native.exe').read_bytes());pe=struct.unpack_from('<I',code,0x3c)[0];flags=struct.unpack_from('<H',code,pe+22)[0];assert not flags&0x20;struct.pack_into('<H',code,pe+22,flags|0x20)
   diagnostic=out/'large-address-diagnostic.exe';diagnostic.write_bytes(code);command[0]=str(diagnostic)
  if a.settle:command+=['--settle',str(a.settle)]
  if a.warp:command+=['--warp']
  if a.layers:
   for layer in ['stage','background','bloom','constants']:command+=['--capture-'+layer,str(out/(layer+('.bin'if layer=='constants'else'.rgba')))]
  if a.wine:
   from check_native_frame import render_in_wine
   if a.compact:
    import tempfile
    with tempfile.TemporaryDirectory(prefix='wine-',dir=out)as scratch:
     run=render_in_wine(command,Path(scratch),bank)
     for log in ['wineboot.log','xvfb.log']:
      if (Path(scratch)/log).exists():(out/log).write_bytes((Path(scratch)/log).read_bytes())
   else:
    temporary=out/'wine';temporary.mkdir();run=render_in_wine(command,temporary,bank)
  else:run=subprocess.run(command,capture_output=True,timeout=120)
  (out/'render-stderr.txt').write_bytes(run.stderr);(out/'render-stdout.txt').write_bytes(run.stdout);run.check_returncode();graphics=json.loads(run.stdout)
  rendered_text=run.stderr.decode('cp932',errors='replace');rendered_values=dict(re.findall(r'IDLE_FIELD (\S+) (\S+)',rendered_text))
  assert rendered_values==values and re.findall(r'IDLE_CAPTURE_STEP (\d+)',rendered_text)==[str(step)],'Rendered process state diverged from monitor'
 finally:
  for n,b in saved.items():
   if b is None:(bank/n).unlink(missing_ok=True)
   else:(bank/n).write_bytes(b)
  restored=all(((bank/n).read_bytes()if(bank/n).exists()else None)==b for n,b in saved.items());lease.close();assert restored
  (out/'private-restored.json').write_text(json.dumps(dict(private_files_restored=restored)))
 raw=(a.reference/'draw/framebuffer.bin').read_bytes();desc=struct.unpack_from('<11I',raw);assert desc[:5]==(1280,720,1,1,87)
 original=np.frombuffer(raw,np.uint8,offset=44).reshape(720,1280,4)[:,:,[2,1,0,3]];native=np.frombuffer((out/'frame.rgba').read_bytes(),np.uint8).reshape(original.shape);delta=np.abs(original.astype('i2')-native.astype('i2'))
 def metrics(d):return dict(pixels=int(d.shape[0]*d.shape[1]),rgb_different_pixels=int(d[:,:,:3].any(2).sum()),rgba_different_pixels=int(d.any(2).sum()),max_rgb=int(d[:,:,:3].max()),alpha_different_pixels=int(np.count_nonzero(d[:,:,3])),max_alpha=int(d[:,:,3].max()))
 regions={'full':metrics(delta),'HUD_top':metrics(delta[:180]),'HUD_bottom':metrics(delta[610:]),'FPS_corner':metrics(delta[:20,1248:]),'background_center_visible':metrics(delta[180:590,550:730]),'left_actor_area':metrics(delta[180:610,300:550]),'right_actor_area':metrics(delta[180:610,730:980])}
 if not a.compact or delta.any():
  for name,img in [('original',original),('native',native),('difference-x8',np.minimum(delta[:,:,:3]*8,255).astype('u1'))]:Image.fromarray(img).save(out/(name+'.png'))
  Image.fromarray(np.concatenate([original[:,:,:3],native[:,:,:3]],axis=1)).resize((1280,360)).save(out/'comparison.png')
 report=dict(scope=__doc__,passed=not diff and not delta.any()and graphics['last_missing_visual_channels']==0,regions=regions,state_fields=len(values),state_differences=diff,graphics=graphics,backend='Wine/Mesa reference backend'if a.wine else'Windows D3D11',original_framebuffer_sha256=sha(a.reference/'draw/framebuffer.bin'),native_rgba_sha256=sha(out/'frame.rgba'),renderer_sha256=sha(ROOT/'bin/th155-native.exe'),driver_sha256=sha(ROOT/'bin/th155-input.exe'),manifest_sha256=sha(ROOT/'build/prepared-resources/manifest.json'),replay_sha256=sha(a.replay),physical_tape_sha256=sha(tape),physical_steps=step,private_files_restored=restored,no_mid_battle_state_or_particle_restoration=True,initial_native_clock_controlled=True,original_full_flow_unmodified=True,all_pixels_including_FPS_and_alpha_compared=True,actor_fractional_animation_phase_compared=False,whole_game_acceptance=False)
 if clock_info:report['paired_stage_clock']=clock_info
 report['frozen_additional_presents']=a.settle;report['natural_final_present']=a.settle==0
 if controlled is not None:
  assert all(t.count('CONTROLLED_STAGE_SWITCH 1000')==1 for t in [text,rendered_text])
  report.update(scope='Controlled bg46 Switch on the next update after count 1000 in both cold replay processes. No STORY trigger acceptance.',controlled_stage_switch=1000,original_full_flow_unmodified=False,natural_final_present=False)
 if a.layers and (a.reference/'draw/background.bin').is_file():
  bgraw=(a.reference/'draw/background.bin').read_bytes();bgdesc=struct.unpack_from('<11I',bgraw);assert bgdesc[:5]==(1280,720,1,1,87)
  bg_original=np.frombuffer(bgraw,np.uint8,offset=44).reshape(720,1280,4)[:,:,[2,1,0,3]]
  bg_native=np.frombuffer((out/'background.rgba').read_bytes(),np.uint8).reshape(bg_original.shape)
  report['background_layer']=metrics(np.abs(bg_original.astype('i2')-bg_native.astype('i2')))
  report['background_layer']['native_readback']='Re-present unchanged current stage/bloom targets; no update or temporal bloom advance. Natural full-frame comparison reported separately.'
  report['background_layer']['original_readback']='Actual composed 1280x720 BGRA target after original 45f430 draw, before fighters/HUD.'
  draws=(a.reference/'draw/draws.txt').read_text().splitlines()
  direct=[i for i,line in enumerate(draws)if 'background_before_actor=1'in line]
  if direct:
   assert len(direct)==1 and direct[0]>0
   assert all('caller=0055EF0F'in line or 'caller=0055F515'in line for line in draws[:direct[0]])
   assert 'caller=0043704E'in draws[direct[0]] and not any('background_readback=1'in line for line in draws)
   report['background_layer']['original_readback']='Direct 1280x720 BGRA target after %d stage meshes before first fighter draw.'%direct[0]
  if report['background_layer']['rgba_different_pixels']:report['passed']=False
 report['FPS_source_input_controlled']=a.pair_fps_source;report['FPS_source_input_value']=fps_input if a.pair_fps_source else None;report['displayed_number_object_or_packet_replaced']=False
 if a.warp:report['backend']='Windows D3D11 WARP'
 report['large_address_diagnostic_only']=a.large_address_diagnostic;report['actual_rendered_executable_sha256']=sha(Path(command[0]));report['production_executable_unchanged']=True
 # Only the freshly created output is eligible. Never touch a reference or an older run.
 transient=[]
 if a.hash_only_on_pass and report['passed'] and report.get('background_layer',{}).get('rgba_different_pixels')==0:
  transient=[out/n for n in ('frame.rgba','background.rgba','stage.rgba','bloom.rgba')]
  report['native_readback_sha256']={f.name:sha(f)for f in transient}
  report['original_background_sha256']=sha(a.reference/'draw/background.bin')
  assert report['native_readback_sha256']['frame.rgba']==hashlib.sha256(original.tobytes()).hexdigest()
  assert report['native_readback_sha256']['background.rgba']==hashlib.sha256(bg_original.tobytes()).hexdigest()
 (out/'report.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
 for f in transient:f.unlink()
 print(json.dumps(report));return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
