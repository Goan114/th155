"""Qualify selected front auto-attack queue arming, range trigger and expiry against retail."""
import argparse, collections, hashlib, json
from pathlib import Path
from actor_sprites import GameResources
from closure import Closure
from compare_script_state_values import read_values
from compare_script_state_watch import number


def read(p):return json.loads(p.read_text('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['game','assets','producer','recording','live-gpu','native','original','output']:p.add_argument('--'+n,type=Path,required=True)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument('--reinput',action='store_true',help='Qualify same-type cancellation and front-to-down queue replacement instead of trigger/expiry.')
    mode.add_argument('--skill-hit',action='store_true',help='Qualify selective slot2 skill clearing on actual light owner damage, with the slot0 queue retained.')
    a=p.parse_args();q=read(a.original/'qualification.json');arrays=read(a.original/'full-values.json')
    for report in[q,arrays]:
        for f,h in report.get('references',report.get('input_sha256',{})).items():assert sha(Path(f))==h,f
    v,ambiguous,_=read_values(a.native/'audit.txt');counts=sorted(k[0]for k in v if k[1:]==(1,0,'autoCount'))
    values=lambda k,name:[number(x)for x in v[(k,1,0,name)][1]]
    scalar=lambda k,name:values(k,name)[0]
    present=lambda k:[kind!=0x01000001 for kind,bits in v[(k,1,0,'autoAttack')][1]]
    entries=[k for k in counts if k>1 and present(k)[0]and not present(k-1)[0]]
    consumed=[k for k in counts if k>1 and scalar(k,'autoAttackTimes')>scalar(k-1,'autoAttackTimes')]
    if a.reinput:
        cancelled=next(k for k in counts if k>1 and scalar(k-1,'attackType')==6 and not present(k)[0])
        replaced=next(k for k in counts if k>1 and scalar(k-1,'attackType')==6 and scalar(k,'attackType')==2)
        consumed=[cancelled,replaced]
    elif a.skill_hit:
        assert len(entries)==1
        skill=next(k for k in counts if scalar(k,'attackType')==6 and values(k,'attackType')[2]==150)
        skill_reset=next(k for k in counts if k>skill and values(k-1,'attackType')[2]==150 and values(k,'attackType')[2]==0)
        front_expiry=next(k for k in counts if k>skill_reset and scalar(k-1,'attackType')==6 and scalar(k,'attackType')==0)
        entries=[entries[0],skill];consumed=[skill_reset,front_expiry]
    assert len(entries)==len(consumed)==2
    first,second=entries;trigger,expired=consumed;last=counts[-1]
    actors={}
    for line in(a.native/'behavior.txt').read_text('ascii').splitlines():
        r=line.split()
        if r[5]=='0':actors[(int(r[1]),int(r[4]))]=r
    owner=lambda k:actors[(k,1)]
    distance=lambda k:(float(actors[(k,0)][7])-float(owner(k)[7]))*int(owner(k)[11])
    pre_zero=[]if a.reinput or a.skill_hit else[next(k for k in range(start,end)if scalar(k,'preAutoCount')==0)for start,end in zip(entries,consumed)]
    pre_deltas=[dict(collections.Counter(scalar(k,'preAutoCount')-scalar(k-1,'preAutoCount')for k in range(start+1,zero+1)))for start,zero in zip(entries,pre_zero)]
    live,record,gpu=[read(d/'report.json')for d in[a.producer,a.recording,a.live_gpu]];plan=read(a.recording/'plan.json')
    states=read(a.producer/'states.json');first_state=next(s for s in states if s['scene']=='battle');offset=first_state['frame']-first_state['count']
    bridge=set();mismatches=[];pairs=0
    for e in read(a.producer/'events.json'):
        if 'koishi'not in e:continue
        k=e['frame']-offset
        if k not in counts:continue
        bridge.add(k);row=e['koishi']
        expected={name:values(k,field)for name,field in [('count','autoCount'),('pre','preAutoCount'),('kind','attackType'),('level','autoCancelLevel'),('times','autoAttackTimes')]}
        expected.update(present=present(k),motion=int(owner(k)[12]))
        for name,value in expected.items():
            pairs+=1
            if row[name]!=value:mismatches.append(dict(count=k,field=name))
    raw=(a.producer/'physical.bin').read_bytes()
    pad_neutral=lambda begin,end:all(not any(raw[16+(offset+k-1)*320+256:16+(offset+k)*320])for k in range(begin,end+1))
    resources=GameResources(a.game);manifest=read(a.assets/'manifest.json');sources={}
    for name in['data/actor/koishi.nut','data/actor/koishi_base.nut']:
        source=resources.read(name);digest=hashlib.sha256(source).hexdigest();prepared=[n for n,h in manifest.items()if h==digest]
        assert prepared and all((a.assets/n).read_bytes()==source for n in prepared);sources[name]=dict(sha256=digest,prepared=prepared)
    script=Closure(resources.read('data/actor/koishi.nut'));base=Closure(resources.read('data/actor/koishi_base.nut'))
    assert script.functions[255][0]==b'Atk_HighFront_SetB'and base.functions[9][0]==b'AutoAttackCheck'and base.functions[11][0]==b'CommonAutoAttackReset'
    literals,ops=script.functions[255][1:];assigned={literals[op[0]].decode():ops[i+1][0]for i,op in enumerate(ops[:-2])if op[1]==1 and ops[i+1][1]==2 and ops[i+2][1]==11}
    assert {n:assigned[n]for n in['autoCount','preAutoCount','attackType','autoCancelLevel']}==dict(autoCount=300,preAutoCount=120,attackType=6,autoCancelLevel=30)
    assert script.functions[257][1][1]==b'Atk_HighFrontAuto_Init'and any(op[1]==2 and op[0]==1230 for op in script.functions[265][2])
    checks=dict(complete_original_pair=q['passed']and arrays['passed'],correct_characters=q['masters']==['marisa','koishi'],
        exact_array_input=arrays['input_sha256'][str(a.native/'audit.txt')]==sha(a.native/'audit.txt')and arrays['input_sha256'][str(a.original/'retail-replay-state.tsv')]==sha(a.original/'retail-replay-state.tsv'),
        six_complete_triplets=set(arrays['names'])=={'autoCount','preAutoCount','attackType','autoCancelLevel','autoAttackTimes','autoAttack'}and all(len(v[(k,1,0,n)][1])==3 for k in counts for n in arrays['names']),
        actual_live_and_recording=live['passed']and record['passed']and gpu['passed']and record['recording']['sha256']==q['replay_sha256']==sha(a.recording/'recorded.rep'),
        frozen_observations=all((a.producer/f).read_bytes()==(d/f).read_bytes()for d in[a.recording,a.live_gpu]for f in['physical.bin','states.json','events.json']),
        no_game_state_writes=not plan['actor_device_or_outcome_writes'],same_resources=plan['manifest_sha256']==q['resource_manifest_sha256']==sha(a.assets/'manifest.json'),
        live_critical_pairs=not ambiguous and not mismatches and all(k in bridge for k in entries+consumed+pre_zero),
        unaffected_queue_slots=all(all(x==0 for x in(values(k,n)[1:2]if a.skill_hit else values(k,n)[1:]))for k in counts for n in arrays['names']if n!='autoAttack')and all(not present(k)[1]if a.skill_hit else present(k)[1:]==[False,False]for k in counts))
    cleared=lambda k:all(values(k,n)==[0,0,0]for n in['autoCount','preAutoCount','attackType','autoCancelLevel'])and present(k)==[False,False,False]
    if a.skill_hit:
        hit=next(k for k in counts if k>skill and int(owner(k)[6])<int(owner(k-1)[6]))
        recovered=next(k for k in counts if k>skill_reset and int(owner(k)[12])<100)
        fields=q['team_fields'];teams={}
        for line in(a.native/'teams.txt').read_text('ascii').splitlines():
            r=line.split()
            if r[4]=='1':teams[int(r[1])]={name:float(x[2:])if x.startswith('f:')else int(x[2:])for name,x in zip(fields,r[5:])}
        literals,ops=script.functions[493][1:];assert script.functions[493][0]==b'SP_F_Init'
        assigned={literals[op[0]].decode():ops[i+1][0]for i,op in enumerate(ops[:-2])if op[1]==1 and ops[i+1][1]==2 and ops[i+2][1]==11}
        assert {n:assigned[n]for n in['autoCount','preAutoCount','attackType','autoCancelLevel']}==dict(autoCount=300,preAutoCount=0,attackType=150,autoCancelLevel=60)
        assert base.functions[32][0]==b'Update_Normal'and base.functions[32][2][50]==(150,2,4,0,0)
        assert script.functions[493][2][59]==(-200,2,4,0,0)
        mana_cost=next(k for k in range(first+1,skill+1)if teams[k-1]['mp']-teams[k]['mp']==200)
        slot2_clear=lambda k:all(values(k,n)[2]==0 for n in['autoCount','preAutoCount','attackType','autoCancelLevel','autoAttackTimes'])and not present(k)[2]
        live_hit=next(e['koishi']for e in read(a.producer/'events.json')if e.get('frame')==hit+offset and 'koishi'in e)
        checks.update(no_skill_reinput=pad_neutral(skill+10,last),light_live_damage=live_hit['damage']==1 and live_hit['life']==int(owner(hit)[6]),critical_damage_bridge=all(k in bridge for k in[hit,recovered,skill_reset]))
        conditions=dict(skill_queue_cleared_on_light_owner_damage=values(skill,'autoCount')[2]==300 and values(skill,'preAutoCount')[2]==0 and values(skill,'autoCancelLevel')[2]==60 and present(skill)==[True,False,True]and first<mana_cost<=skill and
            hit<=skill_reset<hit+30 and values(skill_reset-1,'autoCount')[2]>1 and int(owner(hit)[12])==200 and all(teams[k]['combo_stun']<100 and int(owner(k)[6])>0 for k in range(hit,skill_reset+1))and
            all(slot2_clear(k)for k in range(skill_reset,last+1))and all(present(k)[0]and scalar(k,'attackType')==6 and scalar(k,'autoCancelLevel')==30 and scalar(k,'autoAttackTimes')==0 for k in range(skill,front_expiry))and
            scalar(front_expiry-1,'autoCount')==1 and scalar(front_expiry,'autoAttackTimes')==1 and last-recovered>=180)
        details=dict(front_entry=first,mana_cost_count=mana_cost,skill_entry=skill,owner_hit=hit,skill_clear=skill_reset,front_count_at_skill_clear=scalar(skill_reset,'autoCount'),front_expiry=front_expiry,recovery_count=recovered,observed_after_recovery=last-recovered)
        scope='Qualify type150 slot2 queue clearing after actual light owner damage while preserving front slot0.'
        limits=['Selected ground type150 skill under light damage only; other protected skill types, heavy damage, air and partner cases remain separate.',
            'Native feedback reports IsDamage1; retail motion/life, typed team values and all selected array words are directly paired. No retail VM getter is invoked.',
            'Rose projectile references, contents and release/destructor timing are not covered by the selected queue arrays.']
    elif a.reinput:
        from replay_info import read_tracks
        _,tracks=read_tracks((a.recording/'recorded.rep').read_bytes())
        assert script.functions[131][0]==b'Atk_HighUnder_SetB'and script.functions[131][2][46:50]==[(10,9,2,0,0),(0,2,3,0,0),(180,2,4,0,0),(2,13,255,3,4)]
        assert base.functions[10][1][0:2]==[b'attackType',b'CommonAutoAttackReset']and base.functions[10][2][3][1]==16 and base.functions[10][2][8][1]==15
        checks['actual_reinput_words']=tracks[1][cancelled-1]&31==16|(2 if int(owner(cancelled)[11])>0 else 1)and tracks[1][replaced-1]&31==24
        checks['no_owner_damage']=all(int(owner(k)[6])==9999 for k in counts)
        conditions=dict(same_type_cancel=scalar(cancelled-1,'preAutoCount')>0 and scalar(cancelled-1,'autoCount')==300 and present(cancelled-1)[0]and cleared(cancelled)and scalar(cancelled,'autoAttackTimes')==scalar(cancelled-1,'autoAttackTimes')==0 and all(cleared(k)for k in range(cancelled,second)),
            different_type_replace=present(replaced-1)[0]and scalar(replaced-1,'preAutoCount')>0 and scalar(replaced,'attackType')==2 and scalar(replaced,'autoCount')==300 and scalar(replaced,'preAutoCount')==120 and scalar(replaced,'autoCancelLevel')==30 and scalar(replaced,'autoAttackTimes')==180 and present(replaced)==[True,False,False]and last-replaced>=180 and all(scalar(k,'attackType')==2 and scalar(k,'autoAttackTimes')==180 and present(k)[0]for k in range(replaced,last+1)))
        details=dict(entries=entries,cancel_count=cancelled,replacement_count=replaced,replacement_seed=180,observed_after_replacement=last-replaced)
        scope='Qualify same-type queue cancellation and different-type replacement against retail.'
        limits=['Selected ground slot0 front6 reinput and front6-to-down2 replacement only; other directions, slots, air, damage and partner resets remain separate.',
            'autoAttackTimes[0] is set to180 by Atk_HighUnder_SetB; it is not a universal monotonic trigger counter.']
    else:
        scope=__doc__
        checks['neutral_automatic_inputs']=pad_neutral(first+10,trigger)and pad_neutral(second+10,expired)
        conditions=dict(front_queue_profile_and_predelay=all(scalar(k,'autoCount')==300 and scalar(k,'preAutoCount')==120 and scalar(k,'attackType')==6 and scalar(k,'autoCancelLevel')==30 and present(k)==[True,False,False]for k in entries)and
            all(scalar(k,'autoCount')==300 for start,zero in zip(entries,pre_zero)for k in range(start,zero+1))and all(sum(delta*times for delta,times in changes.items())==-120 for changes in pre_deltas),
            range_trigger_before_expiry=pre_zero[0]<trigger and scalar(trigger-1,'autoCount')>1 and 0<distance(trigger-1)<300 and abs(float(actors[(trigger-1,0)][8])-float(owner(trigger-1)[8]))<=20 and int(owner(trigger)[12])==1230 and cleared(trigger)and scalar(trigger,'autoAttackTimes')==1,
            distant_queue_expiry_and_reset=all(distance(k)>300 for k in range(second,expired+1))and scalar(expired-1,'preAutoCount')==0 and scalar(expired-1,'autoCount')==1 and int(owner(expired)[12])==0 and cleared(expired)and scalar(expired,'autoAttackTimes')==2 and last-expired>=180 and all(cleared(k)and scalar(k,'autoAttackTimes')==2 for k in range(expired,last+1)))
        details=dict(entries=entries,pre_zero=pre_zero,pre_step_distributions=pre_deltas,trigger_count=trigger,remaining_before_trigger=scalar(trigger-1,'autoCount'),expiry_count=expired,observed_after_expiry=last-expired)
        limits=['Selected ground front-type6 queue only; other directions, slots, shot/skill queues, damage and partner resets require separate evidence.',
            'Observed timer holds/double steps are preserved; this evidence does not assign every hold or double step to a particular internal callback.']
    limits.append('Opaque closure array entries prove only presence. Function identity, nested table contents and complete object lifecycle are not compared.')
    valid=all(checks.values());items=[dict(id=n,passed=valid and value)for n,value in conditions.items()]
    refs=[a.original/'qualification.json',a.original/'full-values.json',a.producer/'report.json',a.producer/'policy-steps.json',a.producer/'events.json',a.recording/'report.json',a.recording/'recorded.rep',a.live_gpu/'report.json']
    files={f for directory in a.producer.parent.glob('koishi-skill*'if a.skill_hit else'koishi-reinput*'if a.reinput else'koishi-auto*')if directory.is_dir()for f in directory.rglob('*')if f.is_file()}
    result=dict(scope=scope,passed=valid and all(conditions.values()),completed=sum(x['passed']for x in items),total=len(items),percentage=100*sum(x['passed']for x in items)/len(items),checks=checks,items=items,**details,
        paired_array_words=arrays['paired_words'],live_pairs=pairs,mismatches=mismatches[:8],sources=sources,references={str(f):sha(f)for f in refs},verifier_sha256=sha(Path(__file__)),game_fix_candidates=0,
        inventory=dict(files=len(files),bytes=sum(f.stat().st_size for f in files),full_resource_copies=0,frame_images=0),pixels=False,whole_character_complete=False,
        limits=limits)
    a.output.write_text(json.dumps(result,indent=2)+'\n','utf8');print(json.dumps({k:result[k]for k in['passed','completed','total','inventory']}));return 0 if result['passed']else 1


if __name__=='__main__':raise SystemExit(main())
