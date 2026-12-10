"""Bounded physical Mamizou hit/resource/child-lifetime acceptance, not a retail match."""
import argparse,bisect,json,struct
from pathlib import Path
from check_native_story_flow import ROOT,sha,write


def read(path):return json.loads(path.read_text('utf8'))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--branch',choices=['neutral','taiko','karasaka','upC_center','upC_high','forwardC'],default='neutral')
    parser.add_argument('--observer-control',type=Path,help='Required for forwardC: frozen GPU run with SetObject observer disabled.')
    for name in ['producer','gpu','output']:parser.add_argument('--'+name,type=Path,required=True)
    a=parser.parse_args();p=a.producer;g=a.gpu
    report=read(p/'report.json');gpu=read(g/'report.json');plan=read(p/'plan.json');gp=read(g/'plan.json')
    samples=read(p/'settings-samples.json');events=read(p/'raccoon-events.json');states=read(p/'states.json')
    natural,fixed=[s for s in samples if s['name']=='mamizou']
    assert natural['expected']==0 and fixed['expected']==1
    frames=[v['frame']for v in events]
    def at(frame):return events[bisect.bisect_right(frames,frame)-1]
    lo,hi=natural['trial_start'],natural['trial_end']
    drops=[];previous=at(lo)
    for v in events:
        if lo<v['frame']<=hi and 'stock'in v:
            if v['stock']<previous['stock']:drops.append(dict(frame=v['frame'],before=previous,after=v))
            previous=v
    empty=[v for v in events if lo<=v['frame']<=hi and v.get('stock')==0 and v.get('revive')==900]
    recoveries=[]
    for v in empty:
        start=v['frame'];end=start+900
        ok=end<=hi and all(at(start+i).get('stock')==0 and at(start+i).get('revive')==900-i for i in range(900))
        ok=ok and at(end).get('stock')==4 and at(end).get('revive')==0
        recoveries.append(dict(start=start,end=end,exact_900_updates=ok))
    zero_lo,zero_hi=fixed['trial_start'],fixed['trial_end']
    zero=[at(f)for f in range(zero_lo,zero_hi+1)]
    ids={s for d in drops for s in d['after']['children']if s not in d['before']['children']}
    children=[]
    for serial in sorted(ids):
        birth=next(v['frame']for v in events if serial in v['children'])
        retirement=next((v['frame']for v in events if v['frame']>birth and serial not in v['children']),None)
        children.append(dict(serial=serial,born=birth,retired=retirement,before_trial_exit=retirement is not None and retirement<hi))
    data=(p/'physical.bin').read_bytes();n,pads=struct.unpack_from('<II',data,8)
    assert data[:8]==b'TH155INP'and pads==0 and len(data)==16+n*256
    from check_native_table import decode,data_only
    code=data_only(decode(Path(plan['fixture'])/'system.dat'))[b'input'][b'key'][0][b'b2']
    pressed=sum(data[16+(f-1)*256+code]!=0 for f in range(zero_lo,zero_hi+1))
    checks=dict(
        producer_passed=report['passed'],gpu_passed=gpu['passed'],
        input_and_plan_bindings=sha(p/'physical.bin')==report['physical_sha256']==sha(g/'physical.bin') and sha(p/'plan.json')==report['plan_sha256'] and sha(g/'plan.json')==gpu['plan_sha256'],
        frozen_trajectory_exact=gpu['checks']['frozen_state_trajectory_exact'] and events==read(g/'raccoon-events.json'),
        master_is_mamizou=all(s['reset']['teams'][0]['master']=='mamizou'for s in samples),
        CPU_is_public_difficulty3=natural['reset']['teams'][1]['actor']['cpuState'] and natural['reset']['teams'][1]['actor']['com_difficulty']==3,
        initial_four=at(lo).get('stock')==4,
        actual_attack_callback_consumes_one=len(drops)>=4 and all(d['before']['handler'] and d['before']['motion']==3010 and d['after']['damage'] and d['before']['stock']-d['after']['stock']==1 for d in drops),
        depletion_and_recovery_exact=bool(recoveries)and all(r['exact_900_updates']for r in recoveries),
        depleted_blocks_transform=all(v.get('motion')!=3010 and not v.get('handler',False)for v in events if v.get('stock')==0),
        fixed_zero_held_under_physical_C=pressed>=(120 if a.branch=='neutral'else 72) and all(v.get('stock')==0 and v.get('revive')==0 for v in zero),
        hit_children_created_and_retired=len(children)==len(drops)and all(c['before_trial_exit']for c in children),
        title_teardown=states[-1]['scene']=='title'and events[-1]['scene']=='title'and events[-1]['live_count']==0 and not events[-1]['children'],
        shared_bank_only=not plan['full_resource_copy']and not gp['full_resource_copy'],
        current_build_tuple=plan['driver_sha256']==sha(ROOT/'bin/th155-input.exe')and gp['driver_sha256']==sha(ROOT/'bin/th155-native.exe')and plan['manifest_sha256']==gp['manifest_sha256']==sha(ROOT/'build/prepared-resources/manifest.json'),
        immutable_script_tuple=all(sha(ROOT/'build/prepared-resources'/name)==digest for name,digest in {
            'actor-definition-169.bin':'32dff944f67175d8976d89670125b99ad2627c0a82a1b62f0a1268443111108e',
            'actor-definition-170.bin':'2d9458bea2876eef59d6662a0a611ca522e1340fc2a6b196fb205662f077fe85',
            'actor-definition-171.bin':'5754cbe71fcfdd3ebe64beba0337cbbcc4a7a8e8cb26b6e660f9565a65d484ad'}.items()))
    if a.branch=='taiko':
        del checks['actual_attack_callback_consumes_one'];del checks['depletion_and_recovery_exact']
        checks['actual_parent_damage_consumes_one']=bool(drops)and all(
            d['before']['damage'] and not d['before']['handler'] and not d['after']['handler'] and
            d['before']['stock']-d['after']['stock']==1 and d['after']['frame']==d['before']['frame']+1 and
            any(v['motion']==3079 and v['parent']==d['before']['master_id']for v in d['before']['proxies'])and
            not d['after']['proxies']for d in drops)
        checks['taiko_cast_and_parent_attached']=any(v.get('motion')==3070 and any(p['motion']==3079 and p['parent']==v['master_id']for p in v['proxies'])for v in events)
        checks['depleted_blocks_transform']=all(v.get('motion')!=3070 and not v.get('proxies')for v in events if v.get('stock')==0)
    if a.branch=='karasaka':
        del checks['actual_attack_callback_consumes_one'];del checks['depletion_and_recovery_exact']
        checks['actual_summon_damage_consumes_one']=bool(drops)and all(
            not d['before']['handler'] and not d['after']['handler'] and not d['after']['damage'] and
            d['before']['stock']-d['after']['stock']==1 and d['after']['frame']==d['before']['frame']+1 and
            d['before'].get('karasaka')is not None and d['before']['karasaka']['life']<=0 and
            d['after'].get('karasaka')is None and not d['after']['proxies']for d in drops)
        checks['summon_created_with_600_life']=any(v.get('karasaka')and v['karasaka']['motion']==6040 and v['karasaka']['life']==600 for v in events)
        checks['depleted_blocks_transform']=all(v.get('motion')!=3040 and not v.get('karasaka')for v in events if v.get('stock')==0)
    if a.branch in ['upC_center','upC_high']:
        del checks['depletion_and_recovery_exact']
        motion=3031 if a.branch=='upC_center'else 3030
        checks['actual_attack_callback_consumes_one']=bool(drops)and all(d['before']['handler']and d['before']['motion']==motion and d['after']['damage']and d['before']['stock']-d['after']['stock']==1 for d in drops)
        checks['depleted_blocks_transform']=all(v.get('motion')not in[3030,3031]and not v.get('handler',False)for v in events if v.get('stock')==0)
    if a.branch=='forwardC':
        del checks['actual_attack_callback_consumes_one'];del checks['depletion_and_recovery_exact']
        checks['actual_E2_damage_consumes_one']=bool(drops)and all(
            not d['before']['handler']and not d['after']['handler']and d['before']['stock']-d['after']['stock']==1 and
            d['after']['frame']==d['before']['frame']+1 and
            any(s['kind']=='SPShot_E2'and s['motion']==6050 and s['life']<=0 and s['id']not in[t['id']for t in d['after']['summons']]for s in d['before']['summons'])for d in drops)
        checks['E2_created_with_400_life']=any(s['kind']=='SPShot_E2'and s['life']==400 for v in events for s in v['summons'])
        checks['depleted_blocks_transform']=all(v.get('motion')!=3050 and not v.get('summons')for v in events if v.get('stock')==0)
        assert a.observer_control,'forwardC requires observer control'
        control=read(a.observer_control/'report.json');cp=read(a.observer_control/'plan.json')
        checks['observer_control_bound_and_passed']=control['passed']and not cp['object_trace_enabled']and sha(a.observer_control/'plan.json')==control['plan_sha256']and sha(a.observer_control/'physical.bin')==report['physical_sha256']and control['checks']['core_raccoon_unchanged_without_object_trace']
    sources={f'actor-definition-{i}.bin':sha(ROOT/f'build/prepared-resources/actor-definition-{i}.bin')for i in [169,170,171,174]}
    result=dict(passed=all(checks.values()),scope=__doc__,branch=a.branch,checks=checks,drops=drops,recoveries=recoveries,children=children,
        fixed_zero=dict(start=zero_lo,end=zero_hi,physical_C_pressed_updates=pressed),
        updates=report['frames'],producer=str(p),gpu=str(g),source_sha256=sources,
        source_contract={'171:1':'Lost_Raccoon(amount) subtracts and clamps at zero; empty sets revive=900; updates gauge',
            '171:2':'DamageLostRaccoon consumes 1 and spawns CommonSmoke_Core + FallRaccoon',
            '170:277':'SP_B_Init binds event_getAttack=DamageLostRaccoon and motion=3010',
            '170:286-303':'SP_D_Init selects motion3030 above center with centerStop squared>=4, otherwise3031; keyAction closures289/297 bind DamageLostRaccoon',
            '171:5':'Update_Normal decrements revive and restores stock=4 at zero, before MainLoopFirst',
            '171:6':'rsv_k2 special branch requires raccoon>0',
            '169:6':'practice fixed stock overrides only nonnegative practice resource; natural setting stays -1',
            '174:27-28':'FallRaccoon uses motion5996, random take and velocity; ReleaseActor when IsScreen(100)',
            '174:131-133':'SPShot_E starts with life=600; subState invokes func when life<=0; func calls ShotRaccoonKO then ReleaseActor',
            '174:137':'SPShot_E keyAction intentionally assigns life=1; this alone is not a damage witness',
            '174:142,146':'SPShot_E2 starts with life400 and motion6050; stateLabel calls ShotRaccoonKO then ReleaseActor at life<=0',
            '174:188-191':'SPShot_Taiko motion3079 parents to owner; on owner damage calls ShotRaccoonKO then func[0] to smoke and ReleaseActor'},
        production_game_code_changed=False,actor_or_damage_writes=False,original_complete_run_compared=False,
        same_original_Present=False,pixels=False,
        limits=[dict(neutral='P0 master Mamizou neutral C under public CPU3; other transformations, ShotRaccoonKO, slave/side2 remain separate.',
            taiko='P0 master Mamizou airborne back+C Taiko under public CPU3; one actual parent-damage witness. Other ShotRaccoonKO callers and roles remain separate; no Taiko-specific depletion/revival witness.',
            karasaka='P0 master Mamizou down+C summon under public CPU3; one actual summon-damage witness, no player damage at consumption. Other summon variants, roles and summon-specific depletion remain separate.',
            upC_center='P0 master Mamizou up+C motion3031 under public CPU3; actual callback hit witness, not every positional combination or a separate full depletion loop.',
            upC_high='P0 master Mamizou up+C motion3030 under public CPU3; actual callback hit witness, not every positional combination or a separate full depletion loop.',
            forwardC='P0 master Mamizou forward+C SPShot_E2 under public CPU3; two summon-damage witnesses and observer control. Other variants, roles and separate full depletion remain outside this run.')[a.branch],
            'Original compiled-script contract and two native backends; no whole retail execution/state or pixel pairing claimed.'],
        verifier_sha256=sha(Path(__file__)))
    write(a.output,result);print(json.dumps(dict(passed=result['passed'],checks=checks,drops=len(drops),children=len(children),recoveries=recoveries)))
    return 0 if result['passed']else 1


if __name__=='__main__':raise SystemExit(main())
