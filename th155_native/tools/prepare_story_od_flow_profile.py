"""Private unlock profile for the user's scaled OD ending-flow acceptance."""
import argparse
import copy
import json
from pathlib import Path
import shutil
import struct
import subprocess
from check_native_story_flow import ROOT,sha,write,fixture_route,story_prefix
from check_native_table import decode,data_only

ROUTES=['nitori','mamizou','futo','tenshi','yukari']


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['fixture','driver','assets','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();assert a.output.resolve().is_relative_to(ROOT/'artifacts')and not a.output.exists()
    a.output.mkdir();work=a.output/'prepare';work.mkdir();profile=a.output/'profile';profile.mkdir()
    before=data_only(decode(a.fixture/'score.dat'));expected=copy.deepcopy(before);changes=[]
    assert before[b'story'][b'jyoon'][b'ed']!=0,'OD difficulty must be exposed by the declared base profile'
    for route in ROUTES:
        row=before[b'story'][route.encode()];expected[b'story'][route.encode()][b'overdrive']=1
        if row[b'overdrive']!=1:changes.append(dict(path='story.'+route+'.overdrive',before=row[b'overdrive'],after=1))
    shutil.copyfile(a.fixture/'score.dat',work/'source.dat')
    source='local s={};assert(NativeTableHost.Load("source.dat",s,false));\n'+''.join('s.story.'+n+'.overdrive=1;\n'for n in ROUTES)+'assert(NativeTableHost.Save("score.dat",s));\n::AdvanceLocalBattle <- function(l,r,f){return "READY";};\n'
    (work/'battle_host.nut').write_text(source,encoding='ascii');(a.output/'input.bin').write_bytes(b'TH155INP'+struct.pack('<II',1,0)+bytes(256))
    run=subprocess.run([str(a.driver.resolve()),str(work.resolve()),str((a.output/'input.bin').resolve())],capture_output=True,timeout=30)
    assert run.returncode==0 and run.stdout.strip()==b'READY',run.stderr
    assert data_only(decode(work/'score.dat'))==expected
    shutil.copyfile(work/'score.dat',profile/'score.dat');shutil.copyfile(a.fixture/'system.dat',profile/'system.dat')
    proof=dict(passed=True,test_fixture=True,natural_unlock_accepted=False,fixture_sha256={n:sha(profile/n)for n in ['system.dat','score.dat']},
        changed_leaves=changes,source=str(a.fixture),source_sha256={n:sha(a.fixture/n)for n in ['system.dat','score.dat']},all_other_typed_score_data_equal=True,
        user_criterion='2026-12-10 damage-scaled route completion accepted',driver_sha256=sha(a.driver),preparer_sha256=sha(Path(__file__)))
    write(a.output/'proof.json',proof)
    for route in ROUTES:
        _,index,_=fixture_route(a.assets,profile,route,4);_,rows=story_prefix(index)
        (a.output/(route+'.bin')).write_bytes(b'TH155INP'+struct.pack('<II',3290,0)+b''.join(rows))
    print(json.dumps(dict(passed=True,profile=str(profile),changed_leaves=changes)))


if __name__=='__main__':raise SystemExit(main())
