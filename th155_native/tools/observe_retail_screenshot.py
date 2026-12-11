"""Press the original global Print Screen key; observe files and its hold counter."""
import hashlib,json,os,subprocess,time
from pathlib import Path
from idle_observer import Battle,TABLE

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
 out=Path('/results/reference');out.mkdir();g=None;rows=[]
 report=dict(passed=False,VM_calls=0,process_writes=0,injection=False,actions=rows)
 def save():(out/'progress.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
 def wait(test,seconds=90):
  end=time.monotonic()+seconds;last=None
  while time.monotonic()<end:
   try:
    if test():return
   except(OSError,KeyError,ValueError,AssertionError)as e:last=repr(e)
   time.sleep(.01)
  raise TimeoutError(str(last))
 def ready():
  nonlocal g
  if g is None:g=Battle()
  vm=g.pair(0x8dace4)[0];kind,obj=g.pair(vm+0x30);assert kind==TABLE;r=g.fields(obj)
  loop=g.fields(r[b'loop'][1]);begin,n=g.pair(loop[b'env_stack'][1]+0x18);menu=g.fields(r[b'menu'][1]);t=g.fields(menu[b'title'][1]);c=g.instance_fields(*t[b'cursor'][:2])
  f=g.fields(r[b'graphics'][1])[b'fade_rect'][1]
  return n==1 and g.pair(begin) ==menu[b'title'][:2]and g.integer(loop[b'pause_count'][2])==0 and t[b'Update'][:2]==t[b'UpdateMain'][:2]and g.pair(c[b'active'])[1]and g.read(g.pair(f+0x20)[0]+0x64,1)==b'\0'
 def counter():return int.from_bytes(g.read(0x8daca0,4),'little')
 try:
  report['initial_files']={n:sha(Path('/game',n))for n in ['th155.exe','th155.pak','th155b.pak','system.dat','score.dat']};save()
  wait(ready)
  windows=subprocess.check_output(['xdotool','search','--onlyvisible','--name','Antinomy of Common Flowers'],text=True).splitlines();assert len(windows)==1
  subprocess.run(['xdotool','windowfocus','--sync',windows[0]],check=True)
  for name in ['00002.png','00004.png']:
   target=Path('/game/ss')/name;assert not target.exists()
   subprocess.run(['xdotool','keydown','Print'],check=True)
   try:wait(lambda:target.exists(),5);time.sleep(.5);held=counter()
   finally:subprocess.run(['xdotool','keyup','Print'],check=True)
   wait(lambda:counter()==0,3);time.sleep(.1)
   rows.append(dict(key='Print',target=name,held_counter=held,files=sorted(p.name for p in Path('/game/ss').iterdir())))
   (out/name).write_bytes(target.read_bytes());save()
  report['seed_files_preserved']=all(Path('/game/ss',name).read_bytes()==b'owned snapshot filename placeholder\n'for name in ['00001.png','00003.png'])
  report['passed']=all(r['held_counter']>1 for r in rows)and rows[0]['files']==['00001.png','00002.png','00003.png']and rows[1]['files']==['00001.png','00002.png','00003.png','00004.png']and report['seed_files_preserved']
 except Exception as e:
  report['error']=repr(e)
  if g:report['last_counter']=counter()
 finally:
  report['observer_sha256']=sha(Path(__file__));save();(out/'report.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
  if g:os.close(g.mem)
 print(json.dumps(report));return 0 if report['passed']else 1

if __name__=='__main__':raise SystemExit(main())
