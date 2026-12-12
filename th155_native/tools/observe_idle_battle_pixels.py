"""Navigate an owned neutral replay and capture one unchanged battle Present."""
import argparse,hashlib,json,struct,subprocess,time,os
from pathlib import Path
from idle_observer import Battle,TABLE,ARRAY,INTEGER,BOOL

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);p.add_argument('--game-root',type=Path,default=Path('/game'));p.add_argument('--observe-return',action='store_true');p.add_argument('--flow-counts',nargs='+',type=int,help='Multiple ascending pre-update counts in a real battle');p.add_argument('--case',choices=['idle','round1'],default='idle');p.add_argument('--target-count',type=int,default=1200);a=p.parse_args();a.output.mkdir();g=None;actions=[]
 def wait(test,seconds=90):
  end=time.monotonic()+seconds;last=None
  while time.monotonic()<end:
   try:
    value=test()
    if value:return value
   except (OSError,ValueError,KeyError,AssertionError) as e:last=repr(e)
   time.sleep(.01)
  raise TimeoutError(last)
 def root():
  nonlocal g
  if g is None:g=Battle()
  vm=g.pair(0x8dace4)[0];tag,obj=g.pair(vm+0x30);assert tag==TABLE;return g.fields(obj)
 def fields(name):
  r=root();return g.fields(r[name][1])
 def scene():
  loop=fields(b'loop');ptr,n=g.pair(loop[b'env_stack'][1]+0x18);top=g.pair(ptr+8*(n-1))if n else None
  return next((k.decode()for k,v in fields(b'menu').items()if v[:2]==top),'vs'if root().get(b'vs',())[:2]==top else'other')
 def cursor():
  t=g.fields(fields(b'menu')[b'title'][1]);return g.integer(g.instance_fields(*t[b'cursor'][:2])[b'val'])
 def title_ready():
  t=g.fields(fields(b'menu')[b'title'][1])
  return g.pair(t[b'Update'][2])==g.pair(t[b'UpdateMain'][2]) and g.integer(fields(b'loop')[b'pause_count'][2])==0
 def press(key,test):
  subprocess.run(['xdotool','windowfocus','--sync',window],check=True);subprocess.run(['xdotool','keydown',key],check=True)
  try:wait(test,5)
  finally:subprocess.run(['xdotool','keyup',key],check=True)
  actions.append(key);time.sleep(.15)
 wait(lambda:scene()=='title')
 window=wait(lambda:subprocess.check_output(['xdotool','search','--onlyvisible','--name','Antinomy of Common Flowers'],text=True).splitlines())[0]
 wait(title_ready)
 for _ in range(12):
  old=cursor()
  if old==5:break
  press('Down'if old<5 else'Up',lambda:cursor()!=old)
 assert cursor()==5
 press('z',lambda:scene()!='title');wait(lambda:scene()=='replay_select'and g.integer(fields(b'loop')[b'pause_count'][2])==0);time.sleep(.5)
 press('z',lambda:scene()!='replay_select'or g.integer(fields(b'loop')[b'pause_count'][2])>0);wait(lambda:scene()=='vs'and b'team'in fields(b'battle'))
 target=a.flow_counts[0] if a.flow_counts else a.target_count
 battle=fields(b'battle');count=g.integer(battle[b'count'][2]);assert count<target,count
 addresses=[]
 def word(label,address,tag,path,type_address=None):addresses.append(dict(label=label,address=address,tag=tag,path=path,type_address=type_address))
 def numeric(members,prefix,path,names):
  for name in names:
   node=members.get(name.encode())
   if node and node[0]in [INTEGER,BOOL,0x05000004]:word(prefix+'/'+name,node[2]+4,node[0],path+[name],node[2])
 assert g.read(0x40ea20,6)==bytes.fromhex('a1f8ac8d00c3'),'Original GetFPS getter differs'
 word('engine/FPS',0x8dacf8,INTEGER,['@fps'])
 numeric(battle,'battle',['battle'],['count','time','state','round','winner'])
 ptr,n=g.pair(battle[b'team'][1]+0x18);assert n==2
 for i in range(2):
  team=g.instance_fields(*g.pair(ptr+8*i));numeric({k:g.pair(v)+(v,)for k,v in team.items()},'team/%d'%i,['battle','team',i],['life','regain_life','life_max','mp','mp_max','op','sp','sp_max','slave_ban','combo_count','combo_stun']+(['combo_damage','spell_active'] if a.flow_counts else []))
  if a.flow_counts:
   # Tag changes rebind current. Compare its identity against the live master;
   # never follow the old active actor across a KO or a tag.
   for name in ('current','master'):
    word('team/%d/@%s'%(i,name),team[name.encode()]+4,INTEGER,['@role',i,name])
   continue
  tag,obj=g.pair(team[b'current']);actor=g.instance_fields(tag,obj);native=g.pair(obj+0x1c)[1];ctrl=g.pair(native+0x3c)[0]
  for name,off in [('x',0xc),('y',0x10),('vx',0x2c),('vy',0x30),('direction',0x38)]:word('actor/%d/%s'%(i,name),native+off,0x05000004,['battle','team',i,'current',name])
  for name,off in [('motion',0x1c),('take',0x20),('key',0x24),('frame_raw',0x134)]:word('actor/%d/%s'%(i,name),ctrl+off,INTEGER,['battle','team',i,'current',name])
  numeric({k:g.pair(v)+(v,)for k,v in actor.items()},'actor/%d'%i,['battle','team',i,'current'],['hitStopTime','damageStopTime'])
 if b'camera'in root():numeric(fields(b'camera'),'camera',['camera'],['width','height','center_x','center_y','target_x','target_y','target_zoom','zoom','left','top','right','bottom','offset_x','offset_y'])
 if b'stage'in root():
  stage=fields(b'stage')
  if b'background'in stage:
   bg=g.fields(stage[b'background'][1]);numeric(bg,'background',['stage','background'],[k.decode('ascii')for k,v in bg.items()if v[0]in [INTEGER,BOOL,0x05000004]])
 assert len({v['label']for v in addresses})==len(addresses)
 (a.game_root/'draw-capture-addresses.txt').write_text(''.join('%s %x\n'%(v['label'],v['address'])+('%s/@type %x\n'%(v['label'],v['type_address'])if v['type_address']else'')for v in addresses),'ascii')
 for target in a.flow_counts or [target]:
  out=a.output/(str(target) if a.flow_counts else a.case);out.mkdir();draw=out/'draw';draw.mkdir()
  meta=dict(case='flow' if a.flow_counts else a.case,fields=addresses,actions=actions,discovery_count=count,replay_sha256=hashlib.sha256((a.game_root/'replay/phase1.rep').read_bytes()).hexdigest(),VM_writes=0,clock_overrides=False,gate_before_battle_count=target,original_shader_replaced=False,extra_diagnostic_draws=os.environ.get('TH155_UV_DIAGNOSTIC')=='1',diagnostic_target_and_bindings_restored=True)
  if os.environ.get('TH155_STAGE_SWITCH')=='1':
   meta.update(VM_writes=2,controlled_stage_switch=1000,case_scope='bg46 controlled callback exchange only, not natural storyline')
  (out/'metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
  capture_path=str(draw.resolve())if os.name=='nt'else'Z:'+str(draw).replace('/','\\')
  request=a.game_root/'draw-capture.request'
  pending=request.with_suffix('.pending')
  pending.write_text(capture_path+'\n%x %d\n'%(battle[b'count'][2]+4,target),'ascii')
  pending.replace(request)
  # A neutral round runs for more than 9,000 presents. Software rendering
  # can take longer than the short checkpoint timeout. Track forward motion
  # while retaining the external worker deadline and the exact count gate.
  last_count=g.integer(battle[b'count'][2])
  def ready():
   nonlocal last_count
   if (draw/'complete.txt').exists():return True
   current=g.integer(battle[b'count'][2])
   if current-last_count>=1000:
    last_count=current
    print('battle count',current,'target',target,flush=True)
   if current>target+5:raise RuntimeError('Missed capture count '+str(target))
   return False
  wait(ready,780 if a.flow_counts and target-count>4000 else 240)
  states={n:dict((k,int(v,16))for k,v in (line.split()for line in(draw/('state-'+n+'.txt')).read_text().splitlines()))for n in ['before','after']}
  assert states['before']['battle/count']==target and states['after']['battle/count']==target+1,states
  if 'controlled_stage_switch'in meta:
   assert (draw/'stage-switch.txt').read_text()=='1000'
   assert states['after']['background/id']==46 and states['after']['background/count']==target-1000
  if not a.flow_counts and a.case=='idle':
   assert states['after']['battle/state']==8,states['after']
   assert all(states['after']['actor/%d/motion'%i]==0 for i in [0,1]),'Both fighters must actually idle'
  elif not a.flow_counts:assert states['after']['battle/state']==4 and states['after']['battle/round']==1,states['after']
  if states['before']['engine/FPS']!=states['after']['engine/FPS']:
   if not a.flow_counts:raise AssertionError('Choose a Present with stable FPS input')
   meta.update(capture_complete=False,rejected='FPS changed during Present')
   (out/'metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
   continue
  meta['fps_source']=dict(address=0x8dacf8,getter=0x40ea20,getter_code='a1f8ac8d00c3',before=states['before']['engine/FPS'],after=states['after']['engine/FPS'],VM_called=False)
  meta['framebuffer_sha256']=hashlib.sha256((draw/'framebuffer.bin').read_bytes()).hexdigest();meta['capture_complete']=True;meta['battle_counts']=[target,target+1]
  (out/'metadata.json').write_text(json.dumps(meta,indent=2)+'\n');print(json.dumps(dict(capture_complete=True,fields=len(addresses),discovery_count=count)))
  if a.case=='round1':wait(lambda:g.integer(fields(b'battle')[b'count'][2])>501,30)
 if a.observe_return:
  assert a.flow_counts
  def browser_ready():
   return scene()=='replay_select' and g.integer(fields(b'loop')[b'pause_count'][2])==0
  wait(browser_ready,150)
  press('x',lambda:scene()!='replay_select')
  wait(lambda:scene()=='title' and title_ready(),30)
  (a.output/'return.json').write_text(json.dumps(dict(replay_browser=True,title=True,actions=actions,VM_writes=0),indent=2)+'\n')
if __name__=='__main__':main()
