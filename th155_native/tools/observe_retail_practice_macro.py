"""Naturally load a native-produced practice macro in retail; read-only polling."""
import argparse,hashlib,json,os,struct,subprocess,time
from pathlib import Path
from idle_observer import Battle,TABLE

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir()
 g=None;events=[];samples=[];report=dict(scope=__doc__,passed=False,actions=events,VM_calls=0,process_writes=0,injection=False,same_Present=False,pixels=False)
 def save():(a.output/'progress.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
 def root():
  vm=g.pair(0x8dace4)[0];kind,obj=g.pair(vm+0x30);assert kind==TABLE;return g.fields(obj)
 def fields(n):return g.fields(root()[n][1])
 def scene():
  r=root();loop=g.fields(r[b'loop'][1]);ptr,n=g.pair(loop[b'env_stack'][1]+0x18);top=g.pair(ptr+8*(n-1))if n else None
  name=next((k.decode()for k,v in g.fields(r[b'menu'][1]).items()if v[:2]==top),'vs'if r.get(b'vs',())[:2]==top else'other')
  return name,n,g.integer(loop[b'pause_count'][2])
 def title_value():
  t=g.fields(fields(b'menu')[b'title'][1]);return g.integer(g.instance_fields(*t[b'cursor'][:2])[b'val'])
 def fade_clear():
  f=fields(b'graphics')[b'fade_rect'][1];return g.read(g.pair(f+0x20)[0]+0x64,1)==b'\0'
 def wait(test,seconds=30):
  end=time.monotonic()+seconds;last=None
  while time.monotonic()<end:
   try:
    if test():return
   except(OSError,KeyError,ValueError,AssertionError)as e:last=repr(e)
   time.sleep(.01)
  raise TimeoutError(str(last))
 def pulse(key,test=None):
  before=scene();subprocess.run(['xdotool','windowfocus','--sync',report['window']],check=True)
  subprocess.run(['xdotool','keydown',key],check=True)
  try:
   if test:wait(test,3)
   else:time.sleep(.08)
  finally:subprocess.run(['xdotool','keyup',key],check=True)
  time.sleep(.18);events.append(dict(key=key,before=before,after=scene()));save()
 def practice_cursor(name):
  page=g.fields(fields(b'menu')[b'practice'][1]);return g.integer(g.instance_fields(*page[name][:2])[b'val'])
 def macro():
  b=fields(b'battle');state=g.integer(b[b'macro_state'][2]);r=dict(scene=scene()[0],count=g.integer(b[b'count'][2]),macro_state=state)
  if state==2:
   kind,instance=b[b'recorder'][:2];assert kind==0x0a008000
   recorder=g.pair(instance+0x20)[0];begin,end=g.pair(recorder+0x10);assert end-begin==8
   track=g.pair(begin)[0];length,cursor=g.pair(track);assert length==211 and 0<=cursor<=length
   r.update(length=length,cursor=cursor)
  return r
 try:
  report['inputs']={n:sha(Path('/game',n))for n in ['th155.exe','th155.pak','th155b.pak','system.dat','score.dat','macro/marisa_reimu_1.mcr']};save()
  def attach():
   nonlocal g
   if g is None:g=Battle()
   t=g.fields(fields(b'menu')[b'title'][1]);c=g.instance_fields(*t[b'cursor'][:2])
   return scene()==('title',1,0)and fade_clear()and g.pair(c[b'active'])[1]!=0 and t[b'Update'][:2]==t[b'UpdateMain'][:2]
  wait(attach,90)
  windows=subprocess.check_output(['xdotool','search','--onlyvisible','--name','Antinomy of Common Flowers'],text=True).splitlines();assert len(windows)==1;report['window']=windows[0]
  while title_value()!=4:
   before=title_value();pulse('Down'if before<4 else'Up',lambda:title_value()!=before)
  pulse('z',lambda:scene()[0]!='title'or scene()[2]>0);wait(lambda:scene()[2]==0 and scene()[0]!='title'and fade_clear())
  for key in ['Down','Down','Right']:pulse(key);time.sleep(.2)
  for _ in range(22):
   if scene()[0]=='vs':break
   pulse('z');time.sleep(.65)
  wait(lambda:scene()[0]=='vs'and scene()[2]==0 and g.integer(fields(b'battle')[b'state'][2])==8 and fade_clear())
  time.sleep(.5)
  report['natural_practice_entered']=True
  report['before_pause']=macro();save()
  begin,total=g.pair(fields(b'battle')[b'team'][1]+0x18);assert total==2
  names=[]
  for side in range(2):
   team=g.instance_fields(*g.pair(begin+side*8));entry={}
   for key in [b'master_name',b'slave_name']:
    kind,text=g.pair(team[key]);assert kind==0x08000010
    entry[key.decode()]=g.read(text+0x1c,g.pair(text+0x14)[0]).decode('cp932')
   names.append(entry)
  report['characters']=names;save()
  assert names[1]==dict(master_name='marisa',slave_name='reimu')
  pulse('Escape',lambda:scene()[0]=='practice');wait(lambda:scene()[0]=='practice'and scene()[2]==0 and fade_clear())
  for _ in range(4):
   before=practice_cursor(b'cursor_page')
   if before==3:break
   pulse('Right',lambda:practice_cursor(b'cursor_page')!=before)
  assert practice_cursor(b'cursor_page')==3
  for _ in range(8):
   before=practice_cursor(b'cursor_item')
   if before==3:break
   pulse('Down',lambda:practice_cursor(b'cursor_item')!=before)
  assert practice_cursor(b'cursor_item')==3
  pulse('z',lambda:macro()['macro_state']==2)
  wraps=0;previous=None;last_count=None;end=time.monotonic()+15;errors=[]
  while time.monotonic()<end and wraps<2:
   try:
    r=macro();assert r['macro_state']==2
    if r['count']!=last_count:
     last_count=r['count'];samples.append(r)
     if previous is not None and r['cursor']<previous:wraps+=1
     previous=r['cursor']
   except(OSError,KeyError,ValueError,AssertionError)as e:
    if len(errors)<10:errors.append(repr(e))
   time.sleep(.003)
  report.update(wraps=wraps,samples=len(samples),polling_errors=errors)
  pulse('Escape',lambda:scene()[0]=='practice'and macro()['macro_state']==0)
  report['stopped']=macro();report['file_unchanged']=sha(Path('/game/macro/marisa_reimu_1.mcr'))==report['inputs']['macro/marisa_reimu_1.mcr']
  report['passed']=wraps>=2 and report['stopped']['scene']=='practice'and report['stopped']['macro_state']==0 and report['file_unchanged']
 except Exception as e:
  report['error']=repr(e)
  try:report['last_scene']=scene();report['last_fade_clear']=fade_clear()
  except Exception:pass
 finally:
  (a.output/'samples.jsonl').write_text(''.join(json.dumps(r)+'\n'for r in samples),'utf8')
  report['observer_sha256']=sha(Path(__file__));save();(a.output/'report.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
  if g:os.close(g.mem)
 print(json.dumps(report));return 0 if report['passed']else 1

if __name__=='__main__':raise SystemExit(main())
