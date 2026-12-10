"""Prove the original ordinary ShotCounter exclusion for Kasen occult motion2509."""
import argparse,hashlib,json
from pathlib import Path
from actor_sprites import GameResources
from closure import Closure
from pat_timing import Reader
from check_native_story_flow import ROOT,sha,write


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in['game','assets','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();pins=json.loads((ROOT/'evidence/version.json').read_text())['files']
    assert all(sha(a.game/n)==pins[n]['sha256']for n in['th155.exe','th155.pak','th155b.pak'])
    r=GameResources(a.game);member=r.read('data/actor/script/actor_member.nut');bind=Closure(member).functions[0]
    l,ops=bind[1:];pc=next(i for i,(arg,op,_,_,_)in enumerate(ops)if op==1 and l[arg]==b'attackLV')
    assert ops[pc-1][1]==8 and l[ops[pc-1][0]]==b'BindTakeVariable'and ops[pc+1][:2]==(0,2)
    on_hit=r.read('data/script/battle/battle_on_hit.nut');n,l,ops=Closure(on_hit).functions[11];assert n==b'ShotCounter'
    # The first disjunction returns when either attackLV equals zero. Concrete
    # original words pin this interpretation; it is not inferred from a test miss.
    assert l[:2]==[b'temp_atk_data',b'attackLV']
    assert ops[3]==(0,2,5,0,0)and ops[4]==(5,15,4,4,0)and ops[5][1]==44
    assert ops[8]==(0,2,6,0,0)and ops[9]==(6,15,5,5,0)and ops[11]==(1,30,4,0,0)and ops[12][1]==23
    raw=r.read('data/actor/kasen/kasen.pat');digest=hashlib.sha256(raw).hexdigest();manifest=json.loads((a.assets/'manifest.json').read_text())
    prepared=next(name for name,h in manifest.items()if h==digest);assert(a.assets/prepared).read_bytes()==raw
    takes=Reader(raw).parse()[2509];levels=[t.info&65535 for t in takes]
    checks=dict(attackLV_bound_to_take_variable0=True,original_either_level_zero_returns_before_counter=True,
        all_four_original_takes_zero=len(levels)==4 and levels==[0]*4,original_PAT_equal_prepared=True)
    result=dict(passed=all(checks.values()),scope=__doc__,checks=checks,attack_levels=levels,
        original_pattern=dict(path='data/actor/kasen/kasen.pat',sha256=digest,prepared=prepared),
        bind_source_sha256=hashlib.sha256(member).hexdigest(),counter_source_sha256=hashlib.sha256(on_hit).hexdigest(),
        counter_guard_instructions=ops[:13],verifier_sha256=sha(Path(__file__)),
        ordinary_shot_cancel_case_required=False,SpellA_callback_branch_closed=False,game_implementation_changed=False,
        conclusion='Ordinary ShotCounter cannot reduce this projectile cancelCount because its attackLV is0 in every take. Failed projectile-cancel input trials are not evidence of a native game defect.',
        limits=['Does not exclude owner-damage interruption, screen/lifetime return, or any other explicit scripted cancel path.',
                'Does not claim that the projectile overlaps each attempted counterattack.'])
    write(a.output,result);print(json.dumps(dict(passed=result['passed'],checks=checks,levels=levels)))
    return 0 if result['passed']else 1


if __name__=='__main__':raise SystemExit(main())
