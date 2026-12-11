"""Exercise owned bad-directory fixtures and read actual OS startup dialogs."""
import argparse,hashlib,json,os,subprocess,time
from pathlib import Path

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def winpath(p):return 'Z:'+str(p.resolve()).replace('/','\\')

def diagnostics(case):
 for filename,command in [('windows.txt',['xdotool','search','--all','--name','']),('processes.txt',['ps','-eo','pid,ppid,comm,args'])]:
  r=subprocess.run(command,capture_output=True,timeout=5)
  (case/filename).write_bytes(r.stdout+r.stderr)
 paths=[]
 for p in Path('/proc').glob('[0-9]*'):
  try:
   if (p/'comm').read_text().strip()=='th155.exe':
    paths.append(dict(pid=int(p.name),cwd=os.readlink(p/'cwd'),command=(p/'cmdline').read_bytes().decode('utf8','replace')))
  except(FileNotFoundError,PermissionError):pass
 (case/'game-process-paths.json').write_text(json.dumps(paths,indent=2)+'\n','utf8')

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--program',type=Path,required=True);p.add_argument('--query',type=Path,required=True)
 p.add_argument('--output',type=Path,required=True);p.add_argument('--original-work',type=Path)
 p.add_argument('--before',action='store_true');a=p.parse_args();a.output.mkdir();rows=[]
 cases=['ss']if a.before else['ss','replay','macro']
 for name in cases:
  case=a.output/name;case.mkdir();work=a.original_work.resolve()if a.original_work else case/'work'
  if not a.original_work:
   work.mkdir()
   for directory in ['ss','replay','macro']:(work/directory).mkdir()
  target=work/name;backup=work/(name+'.owned-bootstrap-backup')
  assert work==Path('/game')or work.is_relative_to(a.output.resolve())
  assert target.resolve().is_relative_to(work)and backup.resolve().is_relative_to(work)
  assert target.is_dir()and not backup.exists()
  target.rename(backup);marker=b'owned bootstrap failure fixture\n';target.write_bytes(marker)
  command=['wine',str(a.program),winpath(work)]if not a.original_work else['wine',str(a.program)]
  if not a.original_work:command+=['--offscreen','--frames','1']
  process=None
  try:
   with(case/'game.stdout').open('wb')as out,(case/'game.stderr').open('wb')as err:
    process=subprocess.Popen(command,cwd=work,stdout=out,stderr=err)
    with(case/'dialog.stdout').open('wb')as query_out,(case/'dialog.stderr').open('wb')as query_err:
     query=subprocess.run(['wine',str(a.query),'5000'if a.before else'40000'],cwd=work,stdout=query_out,stderr=query_err,timeout=70)
    dialog=json.loads((case/'dialog.stdout').read_text());diagnostics(case)
    exit_code=process.wait(timeout=20)
   row=dict(case=name,command=command,program_sha256=sha(a.program),query_sha256=sha(a.query),
    query_exit=query.returncode,exit_code=exit_code,dialog=dialog,fixture_unmodified=target.read_bytes()==marker)
   rows.append(row);(a.output/'progress.json').write_text(json.dumps(rows,indent=2)+'\n','utf8');print(json.dumps(row),flush=True)
  finally:
   if process is not None and process.poll()is None:process.kill();process.wait(timeout=10)
   assert target.read_bytes()==marker;target.unlink();backup.rename(target)
   (case/'restored.json').write_text(json.dumps(dict(restored_directory=True))+'\n','utf8')
 result=dict(scope=__doc__,rows=rows,game_VM_calls=0,game_memory_writes=0,injection=False,
  UI_acknowledgements='PostMessage WM_COMMAND/IDOK on the single isolated OS dialog',whole_resource_copies=0)
 (a.output/'report.json').write_text(json.dumps(result,indent=2)+'\n','utf8')

if __name__=='__main__':main()
