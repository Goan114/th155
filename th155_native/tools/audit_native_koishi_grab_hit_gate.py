"""Audit whether a fresh child-object hit can satisfy Koishi SP_D2's player grab gate."""
import argparse,hashlib,json
from pathlib import Path
from actor_sprites import GameResources
from closure import Closure
from check_native_story_flow import ROOT


def sha(raw):return hashlib.sha256(raw).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['game','assets','output']:p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();r=GameResources(a.game);manifest=json.loads((a.assets/'manifest.json').read_text('utf8'));sources={}
    for path in ['data/actor/koishi.nut','data/script/battle/battle_on_hit.nut']:
        raw=r.read(path);digest=sha(raw);prepared=[n for n,h in manifest.items()if h==digest];assert prepared and(a.assets/prepared[0]).read_bytes()==raw
        sources[path]=dict(sha256=digest,prepared=prepared)
    c=Closure(r.read('data/actor/koishi.nut'));assert c.functions[475][0]==b'SP_D2_Init';_,lit,ops=c.functions[476]
    assert lit[:3]==[b'flag5',b'arm',b'hitResult']and lit[6]==b'DamageGrab_Common'
    assert ops[4]==(1,2,2,0,0)and ops[5]==(2,22,1,1,0)and ops[6]==(31,30,1,0,0)
    hit=Closure(r.read('data/script/battle/battle_on_hit.nut'));assert hit.functions[10][0]==b'HitActor'
    h=hit.functions[10][2];assert hit.functions[10][1][15]==b'hitResult'
    assert h[54]==(15,9,8,8,0)and h[55]==(2,2,9,0,0)and h[56]==(9,22,8,8,2)and h[57]==(6,13,255,7,8)
    pins=json.loads((ROOT/'evidence/version.json').read_text('utf8'))['files'];assert sha((a.game/'th155.exe').read_bytes())==pins['th155.exe']['sha256']
    result=dict(passed=True,scope=__doc__,sources=sources,player_hit_mask=1,HitActor_OR_mask=2,zero_then_child_hit_result=2,fresh_child_hit_satisfies_grab=False,
        grab_gate_words=ops[:7],child_hit_words=h[52:58],game_code_changed=False,SpellA_callback_firing_accepted=False,SpellA_callback_unreachable_proved=False,
        conclusion='A fresh nonplayer-only contact adds bit2, so it cannot satisfy SP_D2 arm.hitResult &1. Do not schedule a child-only arm-hit trial as a player-capture witness.',
        limits=['Prior or mixed player-hit flags, other grabs and forced-damage routes remain unexcluded.','This is a source gate audit, not dynamic execution or full Koishi completion.'],verifier_sha256=sha(Path(__file__).read_bytes()))
    a.output.write_bytes((json.dumps(result,indent=2)+'\n').encode());print(json.dumps({k:result[k]for k in ['passed','player_hit_mask','HitActor_OR_mask','fresh_child_hit_satisfies_grab']}))


if __name__=='__main__':main()
