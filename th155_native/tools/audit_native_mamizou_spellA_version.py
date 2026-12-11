"""Pin retail card/version and tag-reset sources; no universal reachability claim."""
import argparse, hashlib, io, json, struct, zlib
from pathlib import Path
from actor_sprites import GameResources
from closure import Closure

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['game','assets','output']:
        p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args(); resources=GameResources(a.game)
    manifest_raw=(a.assets/'manifest.json').read_bytes()
    manifest=json.loads(manifest_raw); sources={}
    def source(path,prepared=True):
        raw=resources.read(path); digest=sha(raw)
        matches=[name for name,value in manifest.items()if value==digest]
        if prepared:
            assert matches and all((a.assets/name).read_bytes()==raw for name in matches)
        sources[path]=dict(sha256=digest,prepared=matches,prepared_byte_equality_checked=prepared)
        return raw
    raw=source('data/spell/mamizou.csv',prepared=False)
    assert raw[:5]==b'TFCS\0'
    packed,size=struct.unpack_from('<II',raw,5)
    assert len(raw)==13+packed
    decoded=zlib.decompress(raw[13:]); assert len(decoded)==size
    stream=io.BytesIO(decoded)
    def u32():
        return struct.unpack('<I',stream.read(4))[0]
    rows=[[stream.read(u32()).decode('cp932')for _ in range(u32())]for _ in range(u32())]
    assert not stream.read(1)
    card=next(row for row in rows if 'Spell_A_Init'in row)
    assert card==['0','1000','変化「分福熱湯風呂」','Spell_A_Init','','1000']
    c=Closure(source('data/actor/mamizou_init.nut'))
    assert c.functions[1][1][25]==b'change_reset'
    assert c.functions[1][2][97:100]==[(25,1,1,0,0),(3,48,2,0,0),(0,13,255,1,2)]
    start,end=c.function_ranges[1]
    descendants=[i for i,(x,y)in enumerate(c.function_ranges)if start<x and y<end]
    direct=[i for i in descendants if not any(c.function_ranges[j][0]<c.function_ranges[i][0]<c.function_ranges[j][1]for j in descendants if j!=i)]
    assert direct[3]==5 and c.functions[5][1]==[b'event_getAttack']
    assert c.functions[5][2][1:4]==[(0,1,1,0,0),(1,24,2,0,0),(0,13,255,1,2)]
    c=Closure(source('data/actor/player_team_move.nut'))
    name,literals,ops=c.functions[4]
    assert name==b'Team_Change_Common'and literals[33]==b'change_reset'
    assert ops[164:166]==[(33,8,1,0,2),(1,6,255,2,1)]
    history=(a.game/'history.txt').read_bytes(); text=history.decode('cp932')
    section=text.split('ver1.21 230721',1)[1].split('ver1.20',1)[0]
    item=section.split('・分福熱湯風呂',1)[1].split('\n\n',1)[0]
    assert '暗転後から攻撃発生までを5F加速'in item
    assert '暗転後から攻撃発生までを無敵化'in item
    assert '被弾で手下カウントを失う状態で出すと、この状態が解除されずに残ってしまう不具合を修正'in section
    result=dict(passed=True,scope=__doc__,sources=sources,manifest_sha256=sha(manifest_raw),
        card=card,history_sha256=sha(history),patch='ver1.21 230721',
        findings=['Spell_A is Bunbuku Hot Soup Bathtub, selected index0, SP1000.',
          '1.21 adds invulnerability after darkening until attack and accelerates this interval by5F.',
          'The same patch fixes minion-loss-on-hit state persisting through offensive possession.',
          'Mamizou initializer binds change_reset to direct child3/function5, which clears event_getAttack.',
          'Team_Change_Common calls change_reset at PC164/165.'],
        original_modified=False,game_fix_candidates=0,callback_branch_accepted=False,
        limits=['Static version/source audit; does not prove the handler unreachable through every route.',
          'Startup invulnerability alone says nothing conclusive about every later spell phase.'],
        verifier_sha256=sha(Path(__file__).read_bytes()))
    with a.output.open('x',encoding='utf8')as f:
        f.write(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(dict(passed=True,callback_branch_accepted=False)))

if __name__=='__main__':
    main()
