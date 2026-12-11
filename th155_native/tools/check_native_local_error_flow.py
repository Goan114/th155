"""Cold native empty-profile boot, invalid replay filtering and screenshot recovery.

Actual stock GPU program/OS dialog. Fixed clock and two filesystem fault gates;
no restored battle or numeric/actor overrides. Shared worker files restored.
"""
import argparse,ctypes,hashlib,json,re,shutil,struct,subprocess,sys,threading,time
from pathlib import Path
from native_replay_workspace import Lease,PRIVATE
from replay_info import read_tracks
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):p.write_bytes((json.dumps(v,indent=2)+'\n').encode())

PREFIX=r'''
local faultGateSleep=NativeWindowHost.SleepMS,faultLoad=NativeTableHost.Load;
NativeTableHost.Load=function(path,destination,option){
 local ok=faultLoad(path,destination,option);
 if(path=="system.dat" || path=="score.dat")print("LOCAL_BAD_LOAD "+path+" "+ok.tostring()+"\n");
 return ok;
};
'''
GATES=r'''
local faultStep=AdvanceLocalBattle,faultFrame=0;
::AdvanceLocalBattle=function(l,r,f){
 local packet=faultStep(l,r,f);++faultFrame;
 if(faultFrame==350 || faultFrame==425){
  local gate=file("local-error-gate","wb");gate.writen(faultFrame,'i');gate.close();
  for(local i=0;i<2500;++i){try{local ack=file("local-error-ack","rb");local done=ack.readn('i')==faultFrame;ack.close();if(done)break;}catch(e){}faultGateSleep.call(NativeWindowHost,10);}
 }
 if(faultFrame==706)foreach(e in menu.replay_select.all)print("LOCAL_REPLAY_ENTRY "+e.name+" "+(("header"in e && e.header!=null)?"true":"false")+"\n");
 return packet;
};
'''

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 out=a.output.resolve();assert out.is_relative_to(ROOT/'artifacts');out.mkdir();n=out/'native'
 assets=ROOT/'build/prepared-resources';workspace=ROOT/'sandbox/replay-worker';bank=workspace/'assets'
 invalid=ROOT/'artifacts/replay-malformed-closeout';bad= json.loads((invalid/'report.json').read_text())['fixtures']
 replay=ROOT/'artifacts/savedata-merge-final-natural/assets/replay/phase1.rep';_,tracks=read_tracks(replay.read_bytes())
 names=[*PRIVATE,'replay/phase1.rep','local-error-gate','local-error-ack']+['replay/'+name for name in bad]
 before={name:(bank/name).read_bytes()if(bank/name).exists()else None for name in names}
 assert all(before['replay/'+name]is None for name in bad)
 folder=bank/'ss';backup=bank/'ss.owned-error-backup';assert not backup.exists()
 ss_existed=folder.exists();ss_before={x.name:sha(x)for x in folder.iterdir()if x.is_file()}if ss_existed else{}
 lease=None;process=None;timer=None;query=None;dialog=None;gates=[]
 try:
  command=[sys.executable,str(ROOT/'tools/check_native_production_replay.py'),'--assets',str(assets),'--driver',str(ROOT/'bin/th155-native.exe'),'--fixture',str(ROOT/'profiles/default'),'--replay',str(replay),'--output',str(n),'--gpu','--prepare-only']
  prepared=subprocess.run(command,capture_output=True,timeout=20);assert prepared.returncode==0,prepared.stderr.decode('cp932','replace')
  plan=json.loads((n/'preparation.json').read_text());lease=Lease(workspace,assets)
  for name in ['system.dat','score.dat']:(bank/name).write_bytes(b'')
  for name,pin in bad.items():assert sha(invalid/name)==pin;(bank/'replay'/name).write_bytes((invalid/name).read_bytes())
  entry=PREFIX.encode()+(n/'entry.nut').read_bytes().replace(b'::REPLAY_FINAL_FRAME <- 2653',b'::REPLAY_FINAL_FRAME <- 2716')+GATES.encode();(out/'fault-entry.nut').write_bytes(entry);(bank/'battle_host.nut').write_bytes(entry)
  physical=bytearray((n/'physical.bin').read_bytes());frames,pads=struct.unpack_from('<II',physical,8);assert pads==0
  extra=bytearray(63*256)
  for row in [0,21,42]:extra[row*256+0xd0]=128
  physical[16+706*256:16+706*256]=extra;frames+=63;struct.pack_into('<I',physical,8,frames)
  for frame in [400,450]:physical[16+(frame-1)*256+0xb7]=128
  rawinput=out/'fault-physical.bin';rawinput.write_bytes(physical);command=plan['command'];command[command.index('--physical-inputs')+1]=str(rawinput);command[command.index('--frames')+1]=str(frames)
  with(out/'stderr.txt').open('wb')as log,(out/'stdout.json').open('wb')as stdout_file:
   process=subprocess.Popen(command,stdout=stdout_file,stderr=log)
   timer=threading.Timer(45,process.kill);timer.start()
   while process.poll()is None:
    gate=bank/'local-error-gate'
    if gate.exists()and gate.stat().st_size==4:
     frame=struct.unpack('<i',gate.read_bytes())[0]
     if frame not in gates:
      gates.append(frame)
      if frame==350:
       assert folder.is_dir()and not backup.exists()and backup.resolve().is_relative_to(bank.resolve());folder.rename(backup)
       query=subprocess.Popen([str(ROOT/'build/native/dialog-query.exe'),'20000',str(process.pid)],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
      else:
       assert frame==425 and not folder.exists()and backup.is_dir();backup.rename(folder)
      (bank/'local-error-ack').write_bytes(struct.pack('<i',frame))
    time.sleep(.005)
   code=process.wait(timeout=5);timer.cancel();timer=None
  stdout=(out/'stdout.json').read_bytes()
  if query:
   qout,qerr=query.communicate(timeout=22);(out/'dialog-stdout.json').write_bytes(qout);(out/'dialog-stderr.txt').write_bytes(qerr);dialog=json.loads(qout)
  (out/'stdout.json').write_bytes(stdout);graphics=json.loads(stdout)if code==0 else None
  new=[x for x in folder.iterdir()if x.is_file()and x.name not in ss_before]
  shot=None
  if len(new)==1:
   png=new[0];raw=png.read_bytes();shot=dict(name=png.name,dimensions=list(struct.unpack('>II',raw[16:24])),sha256=sha(png));shutil.copyfile(png,out/'recovered.png')
   assert png.parent==folder and png.name not in ss_before;png.unlink()
  ss_restored=all(sha(folder/name)==pin for name,pin in ss_before.items())and{p.name for p in folder.iterdir()if p.is_file()}==set(ss_before)
 finally:
  if timer:timer.cancel()
  if query and query.poll()is None:query.kill();query.wait(timeout=5)
  if process and process.poll()is None:process.kill();process.wait(timeout=5)
  if lease is None:lease=Lease(workspace,assets)
  if backup.exists():assert not folder.exists();backup.rename(folder)
  for name,raw in before.items():
   target=bank/name;assert target.resolve().is_relative_to(bank.resolve())
   if raw is None:
    if target.exists():target.unlink()
   else:
    temp=target.with_name(target.name+'.local-error.tmp');assert not temp.exists();temp.write_bytes(raw);temp.replace(target)
  if not ss_existed and folder.exists():folder.rmdir()
  restored=all(((bank/name).read_bytes()if(bank/name).exists()else None)==raw for name,raw in before.items());lease.close()
 text=(out/'stderr.txt').read_text('cp932','replace');samples={key:[row.split()for row in re.findall('^REPLAY_'+key+' (.*)$',text,re.M)]for key in ['BROWSER','TRACK','RETURN']}
 loads=re.findall(r'^LOCAL_BAD_LOAD (\S+) (true|false)$',text,re.M)
 raw_title=bytes.fromhex('83478389815b');raw_message=bytes.fromhex('89e6919c95db91b690e683668342838c834e8367838a82aa91b68ddd82b582dc82b982f18142')
 def converted(raw):
  fn=ctypes.windll.kernel32.MultiByteToWideChar;count=fn(dialog['ansi_code_page'],0,raw,len(raw),None,0);target=ctypes.create_unicode_buffer(count);fn(dialog['ansi_code_page'],0,raw,len(raw),target,count);return list(map(ord,target[:]))
 expected_title=converted(raw_title);expected_message=converted(raw_message)
 children=dialog.get('children',[])if dialog else[]
 checks=dict(exit_zero=code==0,no_VM_error='AN ERROR HAS OCCUR'not in text,all_updates=bool(graphics and graphics['updates']==frames),
  bad_profiles_loaded=all((name,'true')in loads for name in ['system.dat','score.dat']),
  browser_lists_bad_files=samples['BROWSER']==[['true','4']],
  invalid_headers_rejected=sorted(re.findall(r'^LOCAL_REPLAY_ENTRY (\S+) (true|false)$',text,re.M))==sorted([(name,'false')for name in bad]+[('phase1.rep','true')]),
  valid_tracks_completed=all(max((int(r[2])for r in samples['TRACK']if int(r[1])==side),default=-1)==len(t)for side,t in enumerate(tracks)),
  returned=any(row[1]=='true'or row[2]=='true'for row in samples['RETURN']),
  actual_error_dialog=bool(dialog and dialog['title_utf16']==expected_title and any(c['text_utf16']==expected_message for c in children)),
  both_fault_gates=gates==[350,425],recovered_screenshot=bool(shot and shot['dimensions']==[1280,720]),ss_files_preserved=ss_restored,private_files_restored=restored)
 report=dict(passed=all(checks.values()),scope=__doc__,checks=checks,command=command,graphics=graphics,dialog=dialog,shot=shot,profile_loads=loads,frames=frames,
  replay_sha256=sha(replay),invalid_files=bad,driver_sha256=sha(ROOT/'bin/th155-native.exe'),manifest_sha256=sha(assets/'manifest.json'),verifier_sha256=sha(Path(__file__)),
  savedata_source_sha256=sha(ROOT/'src/native_replay_vm.cpp'),screenshot_source_sha256=sha(ROOT/'src/native_screenshot.h'),dialog_query_sha256=sha(ROOT/'build/native/dialog-query.exe'),
  fault_entry_sha256=sha(out/'fault-entry.nut'),physical_sha256=sha(rawinput),original_process_compared=False,pixels_compared=False)
 write(out/'report.json',report);print(json.dumps(dict(passed=report['passed'],checks=checks,shot=shot)));return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
