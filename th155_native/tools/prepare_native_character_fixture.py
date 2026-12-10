"""Create a private character-select unlock fixture; not natural unlock evidence."""
import argparse,copy,json,re,shutil,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tests'))
from check_native_table import decode,data_only
from check_native_story_flow import ROOT,sha,write
from actor_sprites import GameResources
from closure import Closure


def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['fixture','driver','game','output']:p.add_argument('--'+name,type=Path,required=True)
 p.add_argument('--character',choices=['jyoon'],required=True);a=p.parse_args();out=a.output.resolve()
 assert out.is_relative_to(ROOT/'artifacts')and not out.exists()
 before=data_only(decode(a.fixture/'score.dat'));name=a.character.encode();assert name not in before[b'character']
 raw=GameResources(a.game).read('data/script/name.nut');c=Closure(raw)
 assert c.functions[1][0]==b'GetCharacterSelectMap'and c.functions[1][1][:3]==[b'jyoon',b'savedata',b'character']
 out.mkdir();work=out/'preparation';work.mkdir();profile=out/'profile';profile.mkdir()
 shutil.copyfile(a.fixture/'score.dat',work/'source-score.dat')
 entry='local score={};assert(NativeTableHost.Load("source-score.dat",score,false));score.character.'+a.character+' <- 1;assert(NativeTableHost.Save("score.dat",score));::AdvanceLocalBattle <- function(l,r,f){return "FIXTURE_READY";};\n'
 (work/'battle_host.nut').write_text(entry,'ascii');inp=out/'physical.bin';inp.write_bytes(b'TH155INP'+struct.pack('<II',1,0)+bytes(256))
 command=[str(a.driver.resolve()),str(work),str(inp)];run=subprocess.run(command,capture_output=True,timeout=30)
 (out/'stdout.txt').write_bytes(run.stdout);(out/'stderr.txt').write_bytes(run.stderr);assert run.returncode==0 and run.stdout.strip()==b'FIXTURE_READY'
 expected=copy.deepcopy(before);expected[b'character'][name]=1;assert data_only(decode(work/'score.dat'))==expected
 shutil.copyfile(work/'score.dat',profile/'score.dat');shutil.copyfile(a.fixture/'system.dat',profile/'system.dat')
 assert data_only(decode(a.fixture/'score.dat'))==before and sha(profile/'system.dat')==sha(a.fixture/'system.dat')
 report=dict(scope=__doc__,passed=True,test_fixture=True,natural_unlock_accepted=False,actor_scene_HP_motion_or_outcome_writes=False,
  changed_leaves=[dict(path='character.'+a.character,before='absent',after=1)],all_other_typed_score_data_equal=True,
  source_fixture_sha256={n:sha(a.fixture/n)for n in ['score.dat','system.dat']},fixture=str(profile),fixture_sha256={n:sha(profile/n)for n in ['score.dat','system.dat']},
  original_name_script_sha256=__import__('hashlib').sha256(raw).hexdigest(),driver_sha256=sha(a.driver),command=command,entry_sha256=sha(work/'battle_host.nut'),preparer_sha256=sha(Path(__file__)))
 write(out/'report.json',report);print(json.dumps(dict(passed=True,fixture=str(profile),changed=report['changed_leaves'])));return 0


if __name__=='__main__':raise SystemExit(main())
