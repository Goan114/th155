"""Qualify selected rose spawning/updates and owner-hurt group removal against retail."""
import argparse, hashlib, json
from pathlib import Path
from actor_sprites import GameResources
from closure import Closure
from compare_script_state_array import read_array
from compare_script_state_values import read_values
from compare_script_state_watch import number


def read(p):return json.loads(p.read_text('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['game','assets','native','original','output']:p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--baseline',type=Path)
    p.add_argument('--auto-bloom',action='store_true')
    for n in ['producer','recording','live-gpu']:p.add_argument('--'+n,type=Path)
    a=p.parse_args()
    if a.auto_bloom:
        if not all([a.producer,a.recording,a.live_gpu]):p.error('--auto-bloom requires --producer, --recording and --live-gpu')
    elif not a.baseline:p.error('Owner-hurt qualification requires --baseline')
    q=read(a.original/'qualification.json');array=read(a.original/'full-array.json');values=read(a.original/'full-values.json');baseline=None if a.auto_bloom else read(a.baseline)
    for report in[q,array,values]+([baseline]if baseline else[]):
        for f,h in report.get('references',report.get('input_sha256',{})).items():assert sha(Path(f))==h,f
    raw=read_array(a.native/'audit.txt',False);parents={k[0]:v for k,v in raw['arrays'].items()if k[1:]==(1,0)}
    start=next(k for k,v in parents.items()if any(v[1]));ids=parents[start][1];last=max(parents)
    child=lambda k,i:raw['children'][(k,1,0,i)]
    removed=next(k for k in sorted(parents)if k>=start and all(not child(k,i)[0]for i in ids))
    core=lambda path:'\n'.join(l for l in path.read_text('ascii').splitlines()if l.startswith(('AUDIT ','AUDIT_SCHEMA ','AUDIT_VALUES ')))
    resources=GameResources(a.game);manifest=read(a.assets/'manifest.json');sources={}
    for name in['data/actor/koishi.nut','data/actor/koishi_shot.nut','data/actor/koishi_base.nut']:
        code=resources.read(name);digest=hashlib.sha256(code).hexdigest();prepared=[n for n,h in manifest.items()if h==digest]
        assert prepared and all((a.assets/n).read_bytes()==code for n in prepared);sources[name]=dict(sha256=digest,prepared=prepared)
    actor=Closure(resources.read('data/actor/koishi.nut'));shot=Closure(resources.read('data/actor/koishi_shot.nut'))
    assert actor.functions[493][0]==b'SP_F_Init'and actor.functions[493][2][118]==(360,2,6,0,0)and actor.functions[493][2][174:177]==[(15,2,6,0,0),(6,17,5,5,0),(-59,28,0,0,0)]
    assert shot.functions[176][0]==b'SPShot_F'and shot.functions[176][2][2:4]==[(6050,2,4,0,0),(0,2,5,0,0)]
    assert shot.functions[188][1][:4]==[b'owner',b'IsDamage',b'func',b'call']and shot.functions[179][1][0]==b'callbackGroup'and shot.functions[180][1][-1]==b'ReleaseActor'
    bindings={str(f):sha(f)for f in[a.native/'audit.txt',a.original/'retail-replay-state.tsv']}
    checks=dict(complete_pair=q['passed']and array['passed']and values['passed'],
        child_array_bound=all(array['input_sha256'].get(f)==h for f,h in bindings.items()),value_arrays_bound=all(values['input_sha256'].get(f)==h for f,h in bindings.items()),
        exact_child_fields=array['member']=='roseF'and array['child_fields']==['group_attached','motion','take','key','x_binary32','y_binary32','count','flag2','cancelCount'],
        same_resources=q['resource_manifest_sha256']==sha(a.assets/'manifest.json'),
        full_parent_child_keys=len(parents)==q['track_frames'][0]and array['child_rows']==len(ids)*(last-start+1),
        no_truncated_or_ambiguous_data=not raw['errors']and not raw['ambiguous'])
    attached=lambda value:value[0]==1 and value[1:3]==(6050,0)and value[6][0]==0x05000002 and value[7:]==((0x05000002,0),(0x05000002,3))
    detached=lambda k,i:child(k,i)==(0,0,0,0,0,0,(0x01000001,0),(0x01000001,0),(0x01000001,0))
    refs=[a.original/'qualification.json',a.original/'full-array.json',a.original/'full-values.json']
    if a.auto_bloom:
        v,_,_=read_values(a.native/'audit.txt');slot=lambda k,n:number(v[(k,1,0,n)][1][2])
        queue=next(k for k in sorted(parents)if slot(k,'attackType')==150)
        owner={int(r[1]):r for line in(a.native/'behavior.txt').read_text('ascii').splitlines()if(r:=line.split())[4:6]==['1','0']}
        bloom=next(k for k in sorted(owner)if int(owner[k][12])==3052)
        cleared=next(k for k in sorted(parents)if k>start and not parents[k][1])
        live,record,gpu=[read(d/'report.json')for d in[a.producer,a.recording,a.live_gpu]];plan=read(a.recording/'plan.json')
        states=read(a.producer/'states.json');first=next(s for s in states if s['scene']=='battle');offset=first['frame']-first['count'];physical=(a.producer/'physical.bin').read_bytes()
        assert actor.functions[503][0]==b'SP_F_AutoBloom_Init'and actor.functions[503][2][8]==(3052,2,4,0,0)
        assert actor.functions[504][1][2:]==[b'roseF',b'func',b'call']and actor.functions[504][2][18]==(2,2,6,0,0)
        assert shot.functions[181][2][7:9]==[(6052,2,3,0,0),(1,2,4,0,0)]
        checks.update(actual_recorded_inputs=all(r['passed']for r in[live,record,gpu])and record['recording']['sha256']==q['replay_sha256']==sha(a.recording/'recorded.rep'),
            frozen_live_observations=all((a.producer/f).read_bytes()==(d/f).read_bytes()for d in[a.recording,a.live_gpu]for f in['physical.bin','states.json','events.json']),
            no_state_writes=not plan['actor_device_or_outcome_writes'],no_repeated_skill_command=all(not any(physical[16+(offset+k-1)*320+256:16+(offset+k)*320])for k in range(queue+10,last+1)))
        conditions=dict(natural_timeout_auto_bloom_and_release=len(ids)==24 and ids==tuple(range(1,25))and slot(queue,'autoCount')==300 and slot(queue,'preAutoCount')==0 and slot(queue,'autoCancelLevel')==60 and
            slot(bloom-1,'autoCount')==1 and slot(bloom,'attackType')==0 and slot(bloom,'autoAttackTimes')==1 and all(int(r[6])==9999 and int(r[12])!=3051 for r in owner.values())and
            start<queue<bloom<cleared<removed and all(parents[k][1]==ids and all(attached(child(k,i))for i in ids)for k in range(start,cleared))and
            all(not parents[k][1]for k in range(cleared,last+1))and all(child(k,i)[0]==1 and child(k,i)[1]==6052 for k in range(cleared,removed)for i in ids)and
            all(child(cleared,i)[2]==1 and {child(k,i)[2]for k in range(cleared,removed)}=={1,2,3}for i in ids)and
            all(detached(k,i)for k in range(removed,last+1)for i in ids)and last-removed>=60)
        details=dict(first_spawn=start,objects=len(ids),queue_armed=queue,auto_bloom=bloom,parent_array_cleared=cleared,group_removal=removed,live_after_array_clear=removed-cleared,observed_after_removal=last-removed)
        scope='Qualify natural type150 queue timeout, automatic bloom and tracked rose group removal against retail.'
        refs.extend([a.producer/'report.json',a.recording/'report.json',a.recording/'recorded.rep',a.live_gpu/'report.json'])
        prefix='koishi-bloom*';limits=['Selected natural auto-bloom with an unhurt owner; explicit manual bloom, other skill types and partner cases remain separate.']
    else:
        old_native=Path(next(f for f in baseline['references']if f.endswith('qualification.json'))).parent;oldq=read(old_native/'qualification.json')
        old_input=Path(next(f for f in read(old_native/'full-values.json')['input_sha256']if f.endswith('audit.txt')))
        checks.update(same_recording=baseline['passed']and q['replay_sha256']==oldq['replay_sha256'],observer_transparency=core(a.native/'audit.txt')==core(old_input))
        conditions=dict(spawn_and_continuous_updates=len(ids)==24 and ids==tuple(range(1,25))and start==baseline['mana_cost_count']and
            all(parents[k][1]==ids and all(attached(child(k,i))for i in ids)for k in range(start,removed))and all(child(start,i)[6]==(0x05000002,0)and child(baseline['owner_hit'],i)[6][1]>100 for i in ids),
            owner_hurt_reference_and_group_removal=removed==baseline['owner_hit']+2 and removed==baseline['skill_clear']-1 and
            all(parents[k][1]==(0,)*24 and all(detached(k,i)for i in ids)for k in range(removed,last+1))and last-removed>=180)
        details=dict(first_spawn=start,objects=len(ids),owner_hit=baseline['owner_hit'],group_and_weakref_removal=removed,skill_queue_clear=baseline['skill_clear'],observed_after_removal=last-removed)
        scope=__doc__;refs.extend([a.baseline,old_native/'qualification.json']);prefix='koishi-rose*'
        limits=['Selected owner-hurt removal of the initial rose objects; natural/explicit bloom are separate paths.']
    valid=all(checks.values());items=[dict(id=n,passed=valid and value)for n,value in conditions.items()]
    files={f for d in a.native.parent.glob(prefix)if d.is_dir()for f in d.rglob('*')if f.is_file()}
    result=dict(scope=scope,passed=valid and all(conditions.values()),completed=sum(x['passed']for x in items),total=len(items),percentage=100*sum(x['passed']for x in items)/len(items),checks=checks,items=items,**details,
        compared_child_rows=array['child_rows'],attached_child_rows=array['attached_child_rows'],sources=sources,references={str(f):sha(f)for f in refs},verifier_sha256=sha(Path(__file__)),game_fix_candidates=0,
        inventory=dict(files=len(files),bytes=sum(f.stat().st_size for f in files),full_resource_copies=0,frame_images=0),pixels=False,whole_character_complete=False,
        limits=limits+['Local ordered reference ordinals identify tracked objects within each capture, not native addresses across processes.',
                'Group removal or parent reference removal does not prove native/Squirrel destructor or garbage-collection timing.',
                'Attached motion/take/key, coordinates and selected count/flag2/cancelCount are paired; alpha, rotation, scale and other emitted objects remain separate.',
                'Detached poses/fields are observer zero/null sentinels; no claim that released actors were assigned zero coordinates.'])
    a.output.write_text(json.dumps(result,indent=2)+'\n','utf8');print(json.dumps({k:result[k]for k in['passed','completed','total','first_spawn','objects','inventory']}));return 0 if result['passed']else 1


if __name__=='__main__':raise SystemExit(main())
