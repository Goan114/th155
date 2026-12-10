"""Check selected fresh-child-contact candidates against original player-hit gates.

This rejects only hitResult=2 as a sufficient fresh trigger. Existing player hits,
captured-target continuations and other routes remain outside this audit.
"""
import argparse,hashlib,json
from pathlib import Path
from actor_sprites import GameResources
from closure import Closure

CASES=[
 ('data/actor/koishi.nut',476,4,5,6,'SP_D2_Init'),
 ('data/actor/miko.nut',306,5,6,8,'Spell_Climax_Init'),
 ('data/actor/nitori_shot.nut',202,2,3,19,'SpellShot_B'),
 ('data/actor/hijiri.nut',389,6,7,15,'Spell_A_Lock'),
]

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['game','assets','output']:p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();resources=GameResources(a.game);manifest=json.loads((a.assets/'manifest.json').read_text('utf8'));rows=[];sources={}
 for path,index,load,bit,branch,root in CASES:
  raw=resources.read(path);h=hashlib.sha256(raw).hexdigest();prepared=[n for n,v in manifest.items()if v==h];assert prepared and(a.assets/prepared[0]).read_bytes()==raw
  c=Closure(raw);name,literals,ops=c.functions[index];assert b'hitResult'in literals
  assert ops[load][1]==2 and ops[load][0]==1
  assert ops[bit][1]==22 and ops[bit][4]==0 and ops[branch][1]==30
  start,end=c.function_ranges[index];parents=[j for j,(x,y)in enumerate(c.function_ranges)if x<=start and end<=y and c.functions[j][0]==root.encode()];assert parents
  # HitResult is read before the mask, not merely mentioned in dead literals.
  literal=literals.index(b'hitResult');assert any(op[1]==9 and op[0]==literal for op in ops[:load])
  sources[path]=dict(sha256=h,prepared=prepared)
  rows.append(dict(source=path,function=index,enclosing=root,mask=1,gate_words=ops[max(0,load-3):branch+1],fresh_child_bits=2,passes_player_gate=bool(2&1)))
 hit=resources.read('data/script/battle/battle_on_hit.nut');c=Closure(hit);assert c.functions[10][0]==b'HitActor';ops=c.functions[10][2]
 assert ops[55]==(2,2,9,0,0)and ops[56]==(9,22,8,8,2)
 sources['data/script/battle/battle_on_hit.nut']=dict(sha256=hashlib.sha256(hit).hexdigest())
 raw=resources.read('data/actor/sinmyoumaru_shot.nut');c=Closure(raw);root=c.functions[149];update=c.functions[153]
 assert root[0]==b'Climax_Koduchi'and root[1][7]==b'flag2'and root[2][22:25]==[(7,1,2,0,0),(0,26,3,0,0),(0,13,255,2,3)]
 assert update[2][43:50]==[(1,2,2,0,0),(2,22,1,1,0),(9,30,1,0,0),(1102,0,0,0,0),(3,1,1,0,0),(1,26,2,0,0),(0,13,255,1,2)]
 assert update[1][3]==b'flag2'and update[1][26]==b'DamageGrab_Common'and update[2][156:158]==[(3,9,1,0,0),(9,30,1,0,0)]and update[2][161]==(26,8,1,1,2)
 sources['data/actor/sinmyoumaru_shot.nut']=dict(sha256=hashlib.sha256(raw).hexdigest())
 deferred=dict(source='data/actor/sinmyoumaru_shot.nut',root_function=149,update_function=153,initial_flag2=False,player_hit_latches_flag2=True,late_grab_checks_latched_flag2=True,conclusion='Prior-player-hit continuation remains a candidate. The live hit bit is not rechecked at the late DamageGrab_Common call. Recovery, timing and target changes require actual physical witnesses.',closed=False)
 result=dict(passed=True,completed=len(rows),total=len(CASES),scope=__doc__,cases=rows,sources=sources,deferred_candidate=deferred,original_child_contact_OR=2,source_manifest_sha256=hashlib.sha256((a.assets/'manifest.json').read_bytes()).hexdigest(),verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),game_fix_candidates=0,original_modified=False,SpellA_callback_closed=False,limits=['Only these four immediate player-bit gates; no universal unreachability proof.','No new physical hit witness; do not count this as the pending SpellA callback firing.'])
 a.output.write_bytes((json.dumps(result,indent=2)+'\n').encode());print(json.dumps({k:result[k]for k in ['passed','completed','total','SpellA_callback_closed']}))

if __name__=='__main__':main()
