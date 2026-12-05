"""Three limited delivery loops on the actual packaged C++ window executable."""
import argparse,hashlib,json,msvcrt,re,shutil,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--only',nargs='+',choices=['vs','replay','ending']);a=p.parse_args()
 bank=ROOT/'runtime/assets';driver=ROOT/'bin/th155-native.exe';cases=json.loads((ROOT/'validation/cases.json').read_text('utf8'))
 results=[];started=time.monotonic();output=ROOT/'verification';output.mkdir(exist_ok=True)
 if a.only and(output/'report.json').exists():
  previous=json.loads((output/'report.json').read_text('utf8'))
  for r in previous['cases']:
   if r['passed'] and r['name']not in a.only:
    source=ROOT/'validation'/r['name'];assert r['driver_sha256']==sha(driver) and r['input_sha256']==sha(source/'physical.bin') and r['entry_sha256']==sha(source/'entry.nut');results.append(r)
 def empty_replay_directories():
  for path in sorted((bank/'replay').rglob('*'),key=lambda p:len(p.parts),reverse=True):
   if path.is_dir()and not any(path.iterdir()):path.rmdir()
 with(bank/'delivery-test.lock').open('a+b')as lock:
  lock.seek(0);lock.write(b'0');lock.flush();lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
  backup={n:(bank/n).read_bytes()for n in ['battle_host.nut','system.dat','score.dat']}
  try:
   for case in cases:
    name=case['name'];source=ROOT/'validation'/name
    if a.only and name not in a.only:continue
    assert all(sha(source/n)==h for n,h in case['files'].items())
    assert not list((bank/'replay').rglob('*.rep'))if(bank/'replay').exists()else True,'Run verification on a fresh delivery, before saving user replays.'
    if(bank/'replay').exists():empty_replay_directories()
    for n in ['system.dat','score.dat']:shutil.copyfile(source/n,bank/n)
    shutil.copyfile(source/'entry.nut',bank/'battle_host.nut')
    (bank/'replay').mkdir(exist_ok=True)
    if name=='replay':shutil.copyfile(source/'phase1.rep',bank/'replay/phase1.rep')
    command=[str(driver),str(bank),'--offscreen','--physical-inputs',str(source/'physical.bin'),'--frames',str(case['frames']),'--render-every',str(case['render_every'])]
    with(output/(name+'-stdout.txt')).open('wb')as out,(output/(name+'-stderr.txt')).open('wb')as err:run=subprocess.run(command,stdout=out,stderr=err,timeout=300)
    text=(output/(name+'-stderr.txt')).read_text('cp932',errors='replace');errors=re.findall(r'AN ERROR HAS OCCUR(?:E|RE)D \[([^\r\n]*)\]',text)
    window=json.loads((output/(name+'-stdout.txt')).read_text('ascii'))if run.returncode==0 else None
    checks=dict(exit_zero=run.returncode==0,no_VM_errors=not errors,all_updates=bool(window and window['updates']==case['frames']),no_missing_visual_channels=bool(window and window['frames_with_missing_visuals']==0))
    if name=='vs':
     flow=[json.loads(l[11:])for l in text.splitlines()if l.startswith('MATCH_FLOW ')]
     checks.update(title_and_selection=any(r['scene']=='title'for r in flow)and any(r['scene']=='select'for r in flow),full_match=bool(re.search(r'^MATCH_RESULT ',text,re.M)),saved_recording=bool(list((bank/'replay').rglob('*.rep'))),returned_title=bool(flow and flow[-1]['scene']=='title'))
    elif name=='replay':checks.update(browser_opened='REPLAY_BROWSER true'in text,both_tracks=bool(re.search(r'REPLAY_RUN \d+ \d+ \d+ \d+ true true',text)),finished_and_returned=bool(re.search(r'^REPLAY_RETURN \d+ (?:true (?:false|true)|false true) ',text,re.M)))
    else:
     states=[json.loads(l[11:])for l in text.splitlines()if l.startswith('STORY_FLOW ')];calls=[json.loads(l[11:])for l in text.splitlines()if l.startswith('STORY_CALL ')]
     endings=[r for r in states if r['scene_ending']];checks.update(damage100=bool(re.search(r'^ENDPOINT_TEST_INSTALL \d+ 100$',text,re.M)),KO=bool(re.search(r'^ENDPOINT_TEST_DAMAGE [^\n]+ \d+ 0 0$',text,re.M)),original_ending_call=any(r['method']=='BeginEnding'for r in calls),ending_scene=bool(endings),returned_title=bool(endings)and any(r['scene_title']and r['frame']>endings[0]['frame']for r in states))
    result=dict(name=name,passed=all(checks.values()),checks=checks,errors=errors,window=window,driver_sha256=sha(driver),input_sha256=sha(source/'physical.bin'),entry_sha256=sha(source/'entry.nut'));results.append(result)
    print(json.dumps(result),flush=True)
    # Only replay files created/copied in this previously-empty test-owned tree.
    for p in (bank/'replay').rglob('*.rep'):p.unlink()
    empty_replay_directories()
    if not result['passed']:break
  finally:
   for n,body in backup.items():(bank/n).write_bytes(body)
   lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)
 result=dict(passed=len(results)==3 and all(r['passed']for r in results),completed=sum(r['passed']for r in results),total=3,cases=results,seconds=time.monotonic()-started,scope='Packaged cold title/VS/result/save/title, browser replay/return, and final-STG damage100 ending/title only; no expanded testing.')
 (output/'report.json').write_text(json.dumps(result,indent=2)+'\n');return 0 if result['passed']else 1
if __name__=='__main__':raise SystemExit(main())
