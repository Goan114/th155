"""Audit the ordinary hurt-box gate during Kasen's captured-target action2501."""
import argparse,hashlib,json
from pathlib import Path
from actor_sprites import GameResources
from pat_timing import Reader
from closure import Closure
from check_native_story_flow import ROOT,sha


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['game','assets','original','trial','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();r=GameResources(a.game);raw=r.read('data/actor/kasen/kasen.pat');digest=hashlib.sha256(raw).hexdigest()
    manifest=json.loads((a.assets/'manifest.json').read_text());prepared=next(n for n,h in manifest.items()if h==digest);assert(a.assets/prepared).read_bytes()==raw
    motions=Reader(raw).parse();takes=motions[2501];keys=[dict(take=i,key=j,duration=k.duration,hurt=len(k.boxes[1]),flags=list(k.flags))for i,t in enumerate(takes)for j,k in enumerate(t.keys)]
    samples=[json.loads(l)for l in(a.original/'samples.jsonl').read_text().splitlines()];capture=[s for s in samples if s['teams'][1]['motion']==2501]
    original_report=json.loads((a.original/'report.json').read_text());trial=json.loads((a.trial/'report.json').read_text())
    c=Closure(r.read('data/actor/kasen.nut'));assert c.functions[230][0]==b'Okult_Catch_Init'
    shot=Closure(r.read('data/actor/kasen_shot.nut'));assert shot.functions[109][1][:2]==[b'owner',b'IsDamage']and shot.functions[113][1][:2]==[b'owner',b'IsDamage']
    checks=dict(prepared_original_PAT_identical=True,all_capture_keys_without_hurt=len(takes)==7 and len(keys)==13 and all(k['hurt']==0 for k in keys),
        outbound_has_hurt=any(k.boxes[1]for t in motions[2500]for k in t.keys),
        original_actual_capture_without_hurt=bool(capture)and all(s['teams'][1]['hurt']==0 for s in capture),
        original_playback_complete=original_report['passed']and original_report['returned_browser_or_title'],
        original_EXE_pinned=original_report['initial_files']['th155.exe']==json.loads((ROOT/'evidence/version.json').read_text())['files']['th155.exe']['sha256'],
        failed_trial_not_accepted=not trial['passed']and not trial['checks']['target_captured_before_owner_hit'])
    result=dict(passed=all(checks.values()),scope=__doc__,checks=checks,keys=keys,original_capture_samples=len(capture),
        pattern=dict(original='data/actor/kasen/kasen.pat',prepared=prepared,sha256=digest),
        original_report_sha256=sha(a.original/'report.json'),original_samples_sha256=sha(a.original/'samples.jsonl'),trial_report_sha256=sha(a.trial/'report.json'),verifier_sha256=sha(Path(__file__)),
        ordinary_projectile_owner_hit_case_required=False,owner_damage_callback_firing_accepted=False,captured_target_release_complete=False,
        game_implementation_changed=False,same_Present=False,pixels=False,
        conclusion='Every original2501 key has zero hurt shapes, consistent with actual original capture samples. Do not continue ordinary projectile timing trials as though they can hit this action.',
        limits=['Does not exclude scripted forced-damage, dynamic hurt additions or transitions outside2501.','The defensive release callback exists and remains unexecuted; this audit is not branch completion.'])
    a.output.write_bytes((json.dumps(result,indent=2)+'\n').encode('utf8'));print(json.dumps(dict(passed=result['passed'],takes=len(takes),keys=len(keys),original_samples=len(capture))));return 0 if result['passed']else 1


if __name__=='__main__':raise SystemExit(main())
