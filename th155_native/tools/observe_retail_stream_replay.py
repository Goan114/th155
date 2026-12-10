"""Drive an isolated retail replay using read-only Present UI acknowledgements."""
import argparse,errno,hashlib,json,subprocess,time
from pathlib import Path

def read_ui(path):
 # The Windows/WSL shared mount can transiently return ENODATA while the
 # Present thread appends. An unreadable sample is not an acknowledgement.
 try:
  if not path.exists():return None
  with path.open('rb')as f:
   f.seek(0,2);size=f.tell();f.seek(max(0,size-8192));raw=f.read()
 except OSError as error:
  if error.errno in (errno.EAGAIN,errno.EINTR,getattr(errno,'ENODATA',61)):return None
  raise
 for line in reversed(raw.decode('ascii').split('\n')[:-1]):
  if line.startswith('UI '):
   v=line.split()
   if len(v)==11:return dict(zip(['present','depth','pause','cursor','active','title','browser','vs','fade','replay'],map(int,v[1:])))
 return None

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);p.add_argument('--playback-timeout',type=int,default=150);p.add_argument('--repeat',type=int,default=1);a=p.parse_args();assert a.repeat>0;a.output.mkdir()
 sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 report=dict(passed=False,scope=__doc__,actions=[],playbacks=[],requested_playbacks=a.repeat,VM_calls=0,VM_field_writes=0,clocks_random_or_actor_state_replaced=False,pixels_captured=False,initial_files={n:sha(Path('/game')/n)for n in ['th155.exe','th155.pak','th155b.pak','system.dat','score.dat','config.ini','replay/phase1.rep']})
 def save():(a.output/'progress.json').write_text(json.dumps(report,indent=2)+'\n')
 def ui():
  # UI records occur every Present; bounded tail reads avoid repeatedly
  # reparsing the entire growing actor trace during software rendering.
  return read_ui(Path('/game/retail-replay-state.tsv'))
 def wait(predicate,seconds):
  end=time.monotonic()+seconds
  while time.monotonic()<end:
   s=ui()
   if s and predicate(s):return s
   time.sleep(.03)
  report['last_ui']=ui();save();raise TimeoutError('Retail stream acknowledgement not reached')
 def ready(s):return s['pause']==0 and s['fade']==0
 window=None
 def press(key):
  before=wait(ready,20);subprocess.run(['xdotool','windowfocus','--sync',window],check=True);subprocess.run(['xdotool','keydown',key],check=True)
  try:after=wait(lambda s:s['cursor']!=before['cursor']or s['depth']!=before['depth']or s['pause']>before['pause']or s['active']!=before['active'],3)
  finally:subprocess.run(['xdotool','keyup',key],check=True)
  report['actions'].append(dict(key=key,before=before,ack=after));save();time.sleep(.08)
 try:
  save();Path('/game/draw-capture.timeline').touch();Path('/game/draw-capture.inject').touch()
  wait(lambda s:ready(s)and s['title']and s['active'],120)
  windows=subprocess.check_output(['xdotool','search','--onlyvisible','--name','Antinomy of Common Flowers'],text=True).splitlines();assert len(windows)==1;window=windows[0]
  for index in range(a.repeat):
   s=wait(ready,20)
   if s['title']:
    for _ in range(12):
     s=wait(ready,20)
     if s['cursor']==5:break
     press('Down'if s['cursor']<5 else'Up')
    else:raise ValueError('Replay menu cursor not reached')
    press('z')
   wait(lambda s:ready(s)and s['browser'],60);time.sleep(.3);press('z');started=wait(lambda s:s['vs']and s['replay']==2,60)
   report['playback_started']=True;save();returned=wait(lambda s:ready(s)and s['replay']==0 and(s['browser']or s['title']),a.playback_timeout)
   report['playbacks'].append(dict(index=index+1,started=started,returned=returned));save()
  report['replay_file_unchanged']=sha(Path('/game/replay/phase1.rep'))==report['initial_files']['replay/phase1.rep'];report['passed']=report['replay_file_unchanged']and len(report['playbacks'])==a.repeat;report['last_ui']=ui();save();(a.output/'report.json').write_text(json.dumps(report,indent=2)+'\n')
 except Exception as e:report['error']=repr(e);save();raise

if __name__=='__main__':main()
