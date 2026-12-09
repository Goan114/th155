"""Diagnose the retained hidden tutorial procedure without suppressing battle.Update.

Direct procedure invocation is explicitly diagnostic, not public-menu acceptance.
"""
import argparse
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
from check_native_story_flow import ROOT,sha,write
from closure import Closure
from native_practice_support import JSON_SERIALIZER
from native_replay_workspace import Lease,prepare

PROBE=r'''
local advance=AdvanceLocalBattle,frame=0;
::FontRenderPacket=function(){return "[]";};
::AdvanceLocalBattle=function(l,r,f){++frame;Now+=16;advance(l,r,f);
 if(frame==480){
  print("TUTORIAL_TITLE "+json({frame=frame,items=menu.title.item,depth=loop.env_stack.len(),
   on_title=loop.GetCurrentScene()==menu.title,hidden_proc="tutorial"in menu.title.proc})+"\n");
  print("TUTORIAL_DIRECT_ENTER\n");menu.title.proc.tutorial.call(menu.title);
 }
 if(frame>=480 && frame%10==0){local s={frame=frame,depth=loop.env_stack.len(),on_tutorial=loop.GetCurrentScene()==tutorial};
  if("battleUpdate"in battle)s.update_type <- typeof battle.battleUpdate;
  if("team"in battle && battle.team!=null)s.teams <- battle.team.len();
  print("TUTORIAL_STATE "+json(s)+"\n");}
 return format("TUTORIAL_STEP %d",frame);
};
'''


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['assets','driver','fixture','output']:p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--workspace',type=Path,default=ROOT/'sandbox/replay-worker')
    a=p.parse_args();assert a.output.resolve().is_relative_to(ROOT/'artifacts')and not a.output.exists()
    a.output.mkdir();pins={n:sha(a.fixture/n)for n in ['system.dat','score.dat']}
    c=Closure((a.assets/'tutorial-context-battle.bin').read_bytes());begin=next((n,l,o)for n,l,o in c.functions if n==b'Begin')
    empty=not begin[1]and all(op in [0,0x17]for _,op,_,_,_ in begin[2])
    rows=[bytes(256)for _ in range(900)];keys=bytearray(256);keys[44]=128;rows[150]=bytes(keys)
    physical=a.output/'physical.bin';physical.write_bytes(b'TH155INP'+struct.pack('<II',len(rows),0)+b''.join(rows))
    entry=(b'::Now <- 1000;NativeWindowHost.TimeMS <- function(){return Now;};NativeWindowHost.SleepMS <- function(ms){Now+=ms;};\n'
        +(a.assets/'battle_host.nut').read_bytes()+JSON_SERIALIZER.encode()+PROBE.encode())
    (a.output/'entry.nut').write_bytes(entry);(a.output/'verifier.py').write_bytes(Path(__file__).read_bytes())
    if not a.workspace.exists():prepare(a.assets,a.workspace)
    lease=Lease(a.workspace,a.assets)
    try:
        for n in pins:shutil.copyfile(a.fixture/n,lease.bank/n)
        (lease.bank/'battle_host.nut').write_bytes(entry)
        with(a.output/'stdout.txt').open('wb')as out,(a.output/'stderr.txt').open('wb')as err:
            run=subprocess.run([str(a.driver.resolve()),str(lease.bank.resolve()),str(physical.resolve())],stdout=out,stderr=err,timeout=60)
    finally:lease.close()
    text=(a.output/'stderr.txt').read_text('cp932',errors='replace');lines=text.splitlines()
    title=[json.loads(l[len('TUTORIAL_TITLE '):])for l in lines if l.startswith('TUTORIAL_TITLE ')]
    states=[json.loads(l[len('TUTORIAL_STATE '):])for l in lines if l.startswith('TUTORIAL_STATE ')]
    errors=re.findall(r'AN ERROR HAS OCCUR(?:E|RE)D \[([^\r\n]*)\]',text)
    source_names=['tutorial-context-scene.bin','tutorial-context-battle.bin','tutorial_context_host.nut','c13a334d.bin']
    manifest=json.loads((a.assets/'manifest.json').read_text())
    report=dict(scope=__doc__,source_audit_completed=empty and all(sha(a.assets/n)==manifest[n]for n in source_names),
        tutorial_begin_empty=empty,begin_instructions=begin[2],source_sha256={n:sha(a.assets/n)for n in source_names},
        title=title,states=states,exit_code=run.returncode,errors=errors,actual_updates=len((a.output/'stdout.txt').read_bytes().splitlines()),
        tutorial_simulation_passed=False,public_title_entry_accepted=False,original_dynamic_compared=False,
        original_full_tutorial_absence_proven=False,game_implementation_changed=False,battle_Update_guarded=False,
        direct_hidden_procedure_called=True,fixture_unchanged=all(sha(a.fixture/n)==h for n,h in pins.items()),
        driver_sha256=sha(a.driver),manifest_sha256=sha(a.assets/'manifest.json'),entry_sha256=sha(a.output/'entry.nut'),
        physical_sha256=sha(physical),verifier_sha256=sha(a.output/'verifier.py'),full_resource_copy=False)
    write(a.output/'report.json',report);print(json.dumps({k:report[k]for k in ['source_audit_completed','tutorial_begin_empty','title','exit_code','errors','actual_updates']}))
    return 0 if report['source_audit_completed']else 1


if __name__=='__main__':raise SystemExit(main())
