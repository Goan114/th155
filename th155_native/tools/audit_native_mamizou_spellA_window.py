"""Original PAK script/PAT audit plus a cold, independent-device protected-window witness."""
import argparse,hashlib,json,subprocess
from pathlib import Path
from actor_sprites import GameResources
from pat_timing import Reader
from closure import Closure
from check_native_story_flow import ROOT,sha,write
from check_native_actor_pattern import summary
from native_ui_replay_fixture import fresh_output
from prepare_resources import get_plan


def read(p):return json.loads(p.read_text('utf8'))


def direct_children(c,parent):
    start,end=c.function_ranges[parent];result=[]
    for i,(lo,hi)in enumerate(c.function_ranges):
        if start<lo and hi<end:
            parents=[j for j,(a,b)in enumerate(c.function_ranges)if a<lo and hi<b]
            if max(parents,key=lambda j:c.function_ranges[j][0])==parent:result.append(i)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['game','assets','producer','gpu','output']:p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--reader',type=Path,default=ROOT/'build/native/actor-pattern-test.exe');p.add_argument('--evidence',type=Path)
    a=p.parse_args();out=fresh_output(a.output);out.mkdir();resources=GameResources(a.game)
    raw=resources.read('data/actor/mamizou/mamizou.pat');script=resources.read('data/actor/mamizou.nut')
    pattern=a.assets/'actor-pattern-11.bin';source=a.assets/'actor-definition-170.bin'
    assert raw==pattern.read_bytes()and script==source.read_bytes()
    common=a.assets/'actor-definition-22.bin';common_name=next(n for n,h in get_plan()['raw'].items()if h==sha(common))
    common_raw=resources.read(common_name);assert common_raw==common.read_bytes()
    hit_code=Closure(common_raw).functions[6]
    assert hit_code[0]==b'CalcContactTestHit'
    assert [hit_code[2][i][0]for i in[81,98,115]]==[65536,32768,8192]
    pins=read(ROOT/'evidence/version.json')['files'];assert sha(a.game/'th155.exe')==pins['th155.exe']['sha256']
    words=bytearray();expected=summary(raw,words)
    proc=subprocess.run([str(a.reader.resolve()),'--words-dir',str(out.resolve()),str(pattern.resolve())],capture_output=True,timeout=30)
    (out/'reader-stdout.txt').write_bytes(proc.stdout);(out/'reader-stderr.txt').write_bytes(proc.stderr)
    assert proc.returncode==0
    parser_exact=json.loads(proc.stdout)==expected and (out/'0.words').read_bytes()==words
    takes=Reader(raw).parse()[4000];c=Closure(script);children=direct_children(c,332);registers={};actions=[]
    for arg,op,dst,rhs,flags in c.functions[332][2][44:63]:
        if op==0x30:registers[dst]=children[arg] # CLOSURE
        elif op==0x18:registers[dst]=None # LOADNULLS
        elif op==0x22:actions.append(registers[arg]) # APPENDARRAY
    # Assert concrete bytecode so a later effective script cannot silently reuse this contract.
    _,l,ops=c.functions[337]
    clear=next(i for i,(arg,op,dst,rhs,flags)in enumerate(ops)if op==1 and l[arg]==b'event_getAttack'and ops[i+1][1]==0x18)
    change=next(i for i,(arg,op,dst,rhs,flags)in enumerate(ops)if op==8 and l[arg]==b'SetMotion')
    clear_before_take6=clear<change and ops[change+1][0]==4000 and ops[change+2][0]==6
    r=read(a.producer/'report.json');g=read(a.gpu/'report.json');events=read(a.producer/'events.json');states=read(a.producer/'states.json')
    plan=read(a.producer/'plan.json');gp=read(a.gpu/'plan.json')
    armed=[e for e in events if e.get('motion')==4000 and e.get('handler')]
    episodes=[];previous=None
    for e in events:
        if e.get('motion')==4000 and (previous is None or previous.get('motion')!=4000):episodes.append(e['frame'])
        previous=e
    flags_mask=0x18000|0x2000
    rows=[dict(take=i,loop=t.loop,keys=[dict(duration=k.duration,flagState=hex(k.flags[0]),body=len(k.boxes[0]),hurt=len(k.boxes[1]),attack=len(k.boxes[2]))for k in t.keys])for i,t in enumerate(takes)]
    checks=dict(original_PAK_bytes_equal_prepared=True,original_common_catch_masks_verified=True,native_reader_all_metadata_words_exact=parser_exact,
        original_keyAction_binding=actions[2]==334,
        take2_boundary_rejects_normal_object_and_grab=all(k.flags[0]&flags_mask==flags_mask for k in takes[2].keys),
        takes3_to5_have_no_hurt_shapes=all(not k.boxes[1]for t in takes[3:6]for k in t.keys),
        handler_cleared_before_take6_restores_hurt=clear_before_take6 and any(k.boxes[1]for k in takes[6].keys),
        two_cold_natural_spell_casts=len(episodes)>=2 and all(e['stock']==4 for e in armed),
        armed_runtime_window_matches_original=bool(armed)and all(e['take']in[3,4,5]and e['hurt']==0 for e in armed),
        positive_normal_damage_control=any(e.get('damage',0)and e.get('motion')!=4000 for e in events),
        real_charged_shot_during_window=any(s['scene']=='battle'and s['handler']and s['teams'][0]['motion']==4000 and s['teams'][1]['motion']==2020 for s in states),
        cold_flow_and_GPU=r['passed']and g['passed']and g['checks']['frozen_states_exact']and g['checks']['frozen_events_exact'],
        inputs_and_plans_bound=sha(a.producer/'physical.bin')==r['physical_sha256']==sha(a.gpu/'physical.bin')and sha(a.producer/'plan.json')==r['plan_sha256']and sha(a.gpu/'plan.json')==g['plan_sha256'],
        current_build=plan['driver_sha256']==sha(ROOT/'bin/th155-input.exe')and gp['driver_sha256']==sha(ROOT/'bin/th155-native.exe'),
        no_actor_or_outcome_writes=not plan['actor_device_or_outcome_writes']and not plan['full_resource_copy'],
        title_teardown=events[-1]['scene']=='title'and events[-1]['live_count']==0)
    result=dict(passed=all(checks.values()),scope=__doc__,checks=checks,original_EXE_sha256=sha(a.game/'th155.exe'),
        original_pattern_sha256=hashlib.sha256(raw).hexdigest(),original_script_sha256=hashlib.sha256(script).hexdigest(),
        original_catch_source=dict(path=common_name,sha256=sha(common)),
        manifest_sha256=sha(a.assets/'manifest.json'),native_reader_sha256=sha(a.reader),parsed_metadata_words=len(words)//4,
        word_stream_sha256=sha(out/'0.words'),keyAction_functions=actions,clear_PC=clear,set_take6_PC=change,takes=rows,
        spell_episode_starts=episodes,armed_runtime_events=armed,frames=r['frames'],producer=str(a.producer),gpu=str(a.gpu),
        catch_state_contract='actor-definition-22:CalcContactTestHit rejects object/normal/grab hit masks when flagState has0x10000/0x8000/0x2000 respectively; takes3-5 lack hurt descriptors independently.',
        conclusion='For unchanged1.21b normal collision attacks, the binding window has original take2 invincibility flags and takes3-5 lack hurt shapes; it clears before take6. This does NOT close the callback branch: direct scripted grabs bypass hurt geometry and remain a required witness.',
        callback_branch_closed=False,outstanding_grab_witness=True,native_actual_hit_witness=False,original_complete_process_compared=False,same_original_Present=False,pixels=False,production_game_code_changed=False,
        limits=['Normal collision geometry audit only; no direct grab acceptance and no all-attack invulnerability claim.','The original PAK bytes were read directly; the original full game process was not paired.'],verifier_sha256=sha(Path(__file__)))
    write(out/'report.json',result)
    if a.evidence:write(a.evidence,result)
    print(json.dumps(dict(passed=result['passed'],checks=checks,spell_episodes=len(episodes),words=len(words)//4)))
    return 0 if result['passed']else 1


if __name__=='__main__':raise SystemExit(main())
