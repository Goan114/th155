"""Natural original UI navigation with bounded coupled draw captures.

Inputs are X11 keys. No VM calls or clock/state assignments. Present telemetry
records the initial effect seed and effective input for native cold replay.
"""
import argparse,hashlib,json,struct,subprocess,time,os,sys,signal
from pathlib import Path
from idle_observer import Battle,TABLE,ARRAY
from reaction_observer import scalar
import prepare_select_capture

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);a=p.parse_args();out=a.output;out.mkdir();g=None;actions=[];cases=[]
 route=os.environ.get('TH155_UI_ROUTE','standard')
 def wait(test,seconds=90):
  end=time.monotonic()+seconds;last=None
  while time.monotonic()<end:
   try:
    value=test()
    if value:return value
   except(OSError,KeyError,ValueError,AssertionError)as e:
    last=repr(e)
    if g:g.refresh_regions()
   time.sleep(.005)
  raise TimeoutError(last)
 def root():
  nonlocal g
  if g is None:g=Battle()
  vm=g.pair(0x8dace4)[0];kind,obj=g.pair(vm+0x30);assert kind==TABLE;return g.fields(obj)
 def fields(name):return g.fields(root()[name][1])
 def page(name):return g.fields(fields(b'menu')[name][1])
 def top():
  loop=fields(b'loop');ptr,n=g.pair(loop[b'env_stack'][1]+0x18)
  return g.pair(ptr+8*(n-1))if n else None
 def at(name):return top()==fields(b'menu')[name][:2]
 def cursor(name):
  node=page(name)[b'cursor_item'if name==b'config'else b'cursor'];return scalar(g,g.instance_fields(*node[:2])[b'val'])
 def clear():
  graphics=fields(b'graphics');native=g.pair(graphics[b'fade_rect'][1]+0x1c)[1];return g.read(native+0x64,1)==b'\0'
 def ready_title():
  t=page(b'title');return at(b'title')and t[b'Update'][:2]==t[b'UpdateMain'][:2]and clear()
 def publish():
  menu=fields(b'menu');c=g.fields(menu[b'cursor'][1]);items=[]
  for key in [b'rot',b'x',b'y',b'scale',b'target_x',b'target_y']:
   items.append(('cursor_'+key.decode(),c[key][2]+4))
  t=page(b'title');op=g.fields(t[b'op'][1])
  for key in [b'current',b'begin']:items.append(('op_'+key.decode(),op[key][2]+4))
  Path('/game/draw-capture-addresses.txt').write_text(''.join(f'{k} {addr:x}\n'for k,addr in items),'ascii')
 def capture(name,phase,particles=True):
  target=int(os.environ.get('TH155_UI_SELECT_COUNT','0'))if name=='select-master'else 0
  rot_word=int(os.environ.get('TH155_UI_SELECT_ROT_WORD','0'))if name=='select-master'else 0
  paused=int(g.maps_file.parent.name)if target or rot_word else None
  if paused:os.kill(paused,signal.SIGSTOP)
  try:
   d=out/name;d.mkdir();draw=d/'draw';draw.mkdir();publish()
   if name=='select-master'and os.environ.get('TH155_UI_SELECT_STATE')=='1':
    subprocess.run([sys.executable,str(Path(__file__).with_name('prepare_select_capture.py')),str(d/'metadata.json')],check=True)
   compact=Path('/game/draw-capture.compact');full=name in os.environ.get('TH155_UI_FULL_CASES','').split(',');was_compact=compact.exists()
   if full and was_compact:compact.unlink()
   # A particle snapshot closes the deferred RNG window. Keep it open
   # until the final draw when tracing the complete menu journey.
   full_rng=os.environ.get('TH155_UI_RNG_TITLE')=='1' and os.environ.get('TH155_UI_OP_ONLY')=='0'
   if particles and (not full_rng or name in ('title-return','practice-resume','story-live') or (name=='story-next' and route=='story')):Path('/game/draw-capture.particles').touch()
   gate=''
   if target or rot_word:
    label='script/data/6/rot'if rot_word else'selection/count';wanted=rot_word or target-1
    meta=json.loads((d/'metadata.json').read_text());address=next(r['address']for r in meta['fields']if r['label']==label);current=int.from_bytes(g.read(address,4),'little');assert current<=wanted,(label,current,wanted);gate=f'{address:x} {wanted}\n';meta.update(process_paused_for_address_discovery=True,target_after_count=target,target_gate=dict(label=label,word=wanted));(d/'metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
   if name=='select-master'and os.environ.get('TH155_UI_UV_COMPACT')=='1':Path('/game/draw-capture.ui-uv-active').touch()
   if name=='select-master'and os.environ.get('TH155_UI_MESA_SETUP')=='1':Path('/game/draw-capture.mesa-setup').touch()
   Path('/game/draw-capture.request').write_text('Z:'+str(draw).replace('/','\\')+'\n'+gate,'ascii')
  finally:
   if paused:os.kill(paused,signal.SIGCONT)
  wait(lambda:(draw/'complete.txt').exists(),40)
  if name=='select-master'and os.environ.get('TH155_UI_UV_COMPACT')=='1':Path('/game/draw-capture.ui-uv-active').unlink()
  if name=='select-master'and os.environ.get('TH155_UI_MESA_SETUP')=='1':Path('/game/draw-capture.mesa-setup').unlink()
  if full and was_compact:compact.touch()
  cases.append(dict(name=name,phase=phase,draw=str(draw),frame_sha256=hashlib.sha256((draw/'framebuffer.bin').read_bytes()).hexdigest()));(out/'progress.json').write_text(json.dumps(dict(cases=cases,actions=actions),indent=2)+'\n');return d
 def press(key,condition=None):
  subprocess.run(['xdotool','windowfocus','--sync',window],check=True);subprocess.run(['xdotool','keydown',key],check=True)
  try:
   if condition:wait(condition,3)
   else:time.sleep(.09)
  finally:subprocess.run(['xdotool','keyup',key],check=True)
  actions.append(key);time.sleep(.15)
 def move(name,target):
  for _ in range(15):
   old=cursor(name)
   if old==target:return
   press('Down'if old<target else'Up',lambda:cursor(name)!=old)
  raise ValueError('Cursor target not reached')
 # Request an early frame before waiting for the menu VM. The diagnostic
 # installs only after the real swapchain exists, after original module scan.
 early=out/'loading-early';early.mkdir();(early/'draw').mkdir();Path('/game/draw-capture.request').write_text('Z:'+str(early/'draw').replace('/','\\')+'\n','ascii')
 wait(lambda:(early/'draw/complete.txt').exists(),90)
 cases.append(dict(name='loading-early',phase='early natural Present; visible content must be inspected',frame_sha256=hashlib.sha256((early/'draw/framebuffer.bin').read_bytes()).hexdigest()))
 wait(root)
 def op_ready():
  t=page(b'title');op=g.fields(t[b'op'][1]);return scalar(g,op[b'current'][2])>=1800
 if os.environ.get('TH155_UI_OP_ONLY')=='1':
  def op_running():
   t=page(b'title');op=g.fields(t[b'op'][1]);value=scalar(g,op[b'current'][2]);return b'begin'in op and 500<=value<7000
  if os.environ.get('TH155_UI_RNG_TITLE')=='1':
   wait(ready_title);time.sleep(.6);capture('rng-title','cold RNG history through first title cursor movement',True)
  else:
   wait(op_running);capture('op-first-updates','natural initial OP callbacks and task layouts',False)
  # Join the Present layouts to live script owners without running VM code.
  def task_owners():
   ids={};loop=fields(b'loop')
   for name,entry in [(b'effect',root().get(b'effect')),(b'help',fields(b'menu').get(b'help')),
                      (b'cursor',fields(b'menu').get(b'cursor')),(b'op',page(b'title').get(b'op'))]:
    if entry:ids[entry[1]]=name.decode()
   result=[]
   for group in (b'task',b'task_async'):
    for key,(kind,value,_) in g.fields(loop[group][1]).items():
     names=sorted(k.decode('ascii','replace')for k in g.fields(value))if kind==TABLE else []
     result.append(dict(group=group.decode(),key=key.decode(),owner=ids.get(value),fields=names))
   return result
  (out/'task-owners.json').write_text(json.dumps(wait(task_owners,5),indent=2))
  seeds=[l.split()for l in Path('/results/ui-present.tsv').read_text().splitlines()if l.startswith('SEED ')]
  report=dict(capture_complete=True,scope='Bounded cold initial OP timing audit',cases=cases,actions=[],initial_effect_seed=int(seeds[0][1]),initial_pool_count=int(seeds[0][2]),process_paused_for_address_discovery=int(os.environ.get('TH155_UI_SELECT_COUNT','0'))>0 or int(os.environ.get('TH155_UI_SELECT_ROT_WORD','0'))>0,clock_state_or_RNG_overrides=Path('/game/draw-capture.serial-effects').exists(),VM_calls=0,Present_hook=True)
  (out/'capture.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report));return
 wait(op_ready)
 window=subprocess.check_output(['xdotool','search','--onlyvisible','--name','Antinomy of Common Flowers'],text=True).splitlines()[0]
 if os.environ.get('TH155_UI_SELECT_ONLY')=='1':
  wait(ready_title);move(b'title',2);press('z',lambda:not at(b'title'));wait(lambda:at(b'character_select')and clear());time.sleep(0 if (os.environ.get('TH155_UI_SELECT_COUNT','0')!='0' or os.environ.get('TH155_UI_SELECT_ROT_WORD','0')!='0')else 2);capture('select-master','VS PLAYER character selection with bounded draw prefixes')
  seeds=[l.split()for l in Path('/results/ui-present.tsv').read_text().splitlines()if l.startswith('SEED ')]
  report=dict(capture_complete=True,scope=__doc__,cases=cases,actions=actions,initial_effect_seed=int(seeds[0][1]),initial_pool_count=int(seeds[0][2]),process_paused_for_address_discovery=int(os.environ.get('TH155_UI_SELECT_COUNT','0'))>0 or int(os.environ.get('TH155_UI_SELECT_ROT_WORD','0'))>0,clock_state_or_RNG_overrides=Path('/game/draw-capture.serial-effects').exists(),VM_calls=0,Present_hook=True)
  (out/'capture.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report));return
 capture('loading-op','OP current >=1800; capture actual clock from Present',False)
 wait(ready_title);capture('title','settled title, default cursor')
 if route in ('story','story-fight'):
  def mode(name):
   sel=page(b'story_select')
   return at(b'story_select') and sel[b'state'][:2]==sel[name][:2] and clear()
  def talking():
   return top()==root()[b'story'][:2] and scalar(g,fields(b'talk')[b'is_active'][2]) and clear()
  move(b'title',0);press('z');time.sleep(.55)
  capture('story-difficulty','difficulty choice')
  press('z');wait(lambda:mode(b'SelectStory'));time.sleep(.5)
  capture('story-route','default story team')
  press('z');wait(lambda:mode(b'SelectStage'));time.sleep(.45)
  capture('story-stage','choose first stage')
  press('z');wait(lambda:mode(b'SelectSpell'));time.sleep(.45)
  capture('story-spell','choose first spell')
  press('z');wait(talking,60);time.sleep(2)
  capture('story-dialogue','opening conversation with portrait')
  press('z');time.sleep(1);capture('story-next','advance conversation')
  if route=='story-fight':
   # Advance the text using normal confirm pulses, stopping when dialogue closes.
   for _ in range(85):
    if not scalar(g,fields(b'talk')[b'is_active'][2]):break
    press('z')
   else:raise TimeoutError('Opening dialogue still active')
   def in_story():
    return top()==root()[b'story'][:2] and not scalar(g,fields(b'talk')[b'is_active'][2]) and clear()
   wait(in_story,15)
   capture('story-intro','opening dialogue closed')
   def live():
    return in_story() and scalar(g,fields(b'battle')[b'enable_contact_test'][2])
   wait(live,25)
   capture('story-contact','contact enabled')
   time.sleep(1.2);wait(live,10)
   capture('story-live','first active fight')
 elif route.startswith('practice'):
  move(b'title',4);press('z',lambda:not at(b'title'));wait(lambda:at(b'character_select')and clear())
  for key in ('Down','Down','Right'):press(key);time.sleep(.15)
  def versus():return top()==root().get(b'vs',())[:2]
  def stage_cursor():
   sel=page(b'character_select')
   return g.integer(g.instance_fields(*sel[b'cursor_stage'][:2])[b'val'])
  chosen=route=='practice-random'
  for _ in range(22):
   if versus():break
   sel=page(b'character_select')
   if not chosen and sel[b'Update'][:2]==sel[b'UpdateStageSelect'][:2]:
    # Navigate away from the random family via a real input.
    old=stage_cursor();press('Down',lambda:stage_cursor()!=old);time.sleep(.4)
    chosen=True
   press('z');time.sleep(.48)
  assert chosen
  wait(lambda:versus()and g.integer(fields(b'battle')[b'state'][2])==8 and clear())
  time.sleep(.45);press('Escape',lambda:at(b'practice'));wait(lambda:at(b'practice')and clear())
  time.sleep(.12);capture('practice-pause','pause practice with Escape')
  def tab():return g.integer(g.instance_fields(*page(b'practice')[b'cursor_page'][:2])[b'val'])
  old=tab();press('Right',lambda:tab()!=old);time.sleep(.45);capture('practice-page','next practice tab')
  press('x');wait(lambda:versus()and clear());time.sleep(.45);capture('practice-resume','return from practice menu to training')
 elif route=='browser':
  move(b'title',6);press('z',lambda:not at(b'title'));wait(lambda:at(b'music_room')and clear())
  time.sleep(.6);capture('music-enter','music room opens')
  old=cursor(b'music_room');press('Down',lambda:cursor(b'music_room')!=old);press('z')
  time.sleep(.6);capture('music-play','select and play next track')
  press('x');wait(ready_title);capture('music-return','title after music room')
  move(b'title',5);press('z',lambda:not at(b'title'));wait(lambda:at(b'replay_select')and clear())
  time.sleep(.6);capture('replay-list','private replay browser')
  press('c',lambda:not at(b'replay_select'));time.sleep(.45);capture('replay-confirm','confirmation open')
  press('x',lambda:at(b'replay_select'));time.sleep(.45);capture('replay-cancel','confirmation cancelled')
  press('x')
 else:
  animation=os.environ.get('TH155_UI_ROUTE')=='animation'
  if not animation:
   move(b'title',7);press('z',lambda:not at(b'title'));wait(lambda:at(b'config')and clear());time.sleep(2);capture('config','settings, first item')
   move(b'config',6);press('z',lambda:not at(b'config'));wait(lambda:at(b'key_config')and clear());time.sleep(1);capture('key-config','1P key configuration, first cell')
   press('x',lambda:at(b'config'));wait(lambda:at(b'config')and clear());press('x',lambda:at(b'title'));wait(ready_title)
  move(b'title',2);press('z',lambda:not at(b'title'));wait(lambda:at(b'character_select')and clear())
  if animation:
   capture('select-arrive','VS PLAYER after fade')
   time.sleep(.65);capture('select-animating','VS PLAYER while portraits move')
  time.sleep(1 if animation else 2);capture('select-master','VS PLAYER character selection')
  # Snapshot the transition without forcing any fade value.
  press('x');time.sleep(.1);capture('select-return-transition','natural selection return transition',True)
 if route not in ('story','story-fight','practice','practice-random'):wait(ready_title);capture('title-return','retained title after returning from menu')
 trace=Path('/results/ui-present.tsv').read_text();seeds=[l.split()for l in trace.splitlines()if l.startswith('SEED ')]
 report=dict(capture_complete=True,scope=__doc__,cases=cases,actions=actions,initial_effect_seed=int(seeds[0][1])if len(seeds)==1 else None,initial_pool_count=int(seeds[0][2])if len(seeds)==1 else None,clock_state_or_RNG_overrides=Path('/game/draw-capture.serial-effects').exists(),VM_calls=0,Present_hook=True)
 (out/'capture.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(dict(cases=[c['name']for c in cases],initial_effect_seed=report['initial_effect_seed'])))
if __name__=='__main__':main()
