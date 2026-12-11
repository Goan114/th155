"""Pair actual owner damage during Kasen occult return, not outbound release."""
import argparse,csv,hashlib,json,struct
from pathlib import Path
from actor_sprites import GameResources
from closure import Closure

def read(p):return json.loads(p.read_text('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def f32(a,b):return struct.pack('<f',float(a))==struct.pack('<f',float(b))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['game','assets','native','gpu','control','original','replay','output']:
        p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();n=read(a.native/'report.json');g=read(a.gpu/'report.json');u=read(a.control/'report.json');o=read(a.original/'report.json')
    root=Path(__file__).resolve().parents[1];version=read(root/'evidence/version.json')['files']
    assert all(r['passed']for r in [n,g,u,o])and o['returned_browser_or_title']
    assert all(o['initial_files'][name]==version[name]['sha256']for name in ['th155.exe','th155.pak','th155b.pak'])
    assert o['VM_calls']==o['process_writes']==0 and not o['injection']and o['replay_file_unchanged']
    assert n['base_manifest_sha256']==g['base_manifest_sha256']==u['base_manifest_sha256']==sha(a.assets/'manifest.json')
    assert n['driver_sha256']==u['driver_sha256']
    assert n['replay_sha256']==g['replay_sha256']==u['replay_sha256']==o['initial_files']['replay/phase1.rep']==sha(a.replay)
    assert o['observer_sha256']==sha(a.original.parent/'frozen-tools/observe_retail_spellA_replay.py')
    assert o['maxcount']==o['expected_replay_updates']==n['track_frames'][0]
    for f in ['behavior.txt','teams.txt','kasen.tsv']:assert(a.native/f).read_bytes()==(a.gpu/f).read_bytes(),f
    for f in ['behavior.txt','teams.txt']:assert(a.native/f).read_bytes()==(a.control/f).read_bytes(),f
    for folder in [a.native,a.gpu,a.control]:
        profile=read(folder/'workspace.json')['private_profile_sha256']
        assert all(profile[name]==o['initial_files'][name]for name in ['system.dat','score.dat'])
    for folder,r in [(a.native,n),(a.gpu,g)]:assert r['kasen_helper_sha256']==sha(folder/'kasen-helper.py')
    actors={}
    for line in(a.native/'behavior.txt').read_text('ascii').splitlines():
        r=line.split();key=tuple(map(int,[r[1],r[4],r[5]]));assert key not in actors
        actors[key]=dict(life=int(r[6]),x=float(r[7]),y=float(r[8]),motion=int(r[12]),take=int(r[13]))
    shots={int(r['count']):r for r in csv.DictReader((a.native/'kasen.tsv').open(),delimiter='\t')}
    samples=[json.loads(line)for line in(a.original/'samples.jsonl').read_text('utf8').splitlines()]
    expected=set(range(o['sample_count_phase'],o['maxcount']+1,6));missing=sorted(expected-{r['count']for r in samples})
    differences=[];actor_pairs=shot_pairs=presence_pairs=0;original_hit=None;original_release=None;original_return=[]
    for r in samples:
        count=r['count']
        for side,t in enumerate(r['teams']):
            v=actors[(count,side,0 if t['role']=='master'else 1)];actor_pairs+=1
            for key,val in v.items():
                same=f32(t[key],val)if key in ['x','y']else t[key]==val
                if not same:differences.append(dict(count=count,side=side,field=key,original=t[key],native=val))
        v=shots[count];objects=[obj for obj in r.get('objects',[])if obj['motion']==2509 and 'hitResult'in obj and 'cancelCount'in obj]
        present=v['present']=='1';presence_pairs+=1
        if len(objects)!=int(present):differences.append(dict(count=count,field='qualified_live_shots',original=len(objects),native=int(present)))
        if not present or len(objects)!=1:
            if original_hit and count>original_hit['count']and original_release is None:original_release=count
            continue
        shot=objects[0];shot_pairs+=1
        for key,column in [('motion','motion'),('take','take'),('count','age'),('hitResult','hit'),('cancelCount','cancel'),('life','life')]:
            if shot[key]!=int(v[column]):differences.append(dict(count=count,field='shot_'+key,original=shot[key],native=int(v[column])))
        for key in ['x','y']:
            if not f32(shot[key],v[key]):differences.append(dict(count=count,field='shot_'+key,original=shot[key],native=v[key]))
        if shot['flag3_nonnull']!=(v['captured']=='1'):differences.append(dict(count=count,field='captured_reference'))
        if shot['take']in [2,3]:original_return.append(count)
        if 200<=r['teams'][1]['motion']<300 and r['teams'][1]['life']<9999:
            if original_hit is None:original_hit=dict(count=count,take=shot['take'],captured=shot['flag3_nonnull'],life=r['teams'][1]['life'])
    native_hit=next((r for r in shots.values()if r['present']=='1'and r['owner_damage']=='1'),None)
    native_end=next((int(r['count'])for r in shots.values()if native_hit and int(r['count'])>int(native_hit['count'])and r['present']=='0'),None)
    # Polling can skip an unrelated intro update. Acceptance requires every
    # update of the actual shot lifetime and release boundary, not a claim
    # that asynchronous polling observed the whole match at every phase.
    first_native_shot=min(int(r['count'])for r in shots.values()if r['present']=='1')
    actual_counts={r['count']for r in samples}
    critical_missing=sorted(set(range(first_native_shot,native_end+1))-actual_counts)if native_end else [first_native_shot]
    resource=GameResources(a.game);raw=resource.read('data/actor/kasen_shot.nut');source=a.assets/'actor-definition-198.bin';assert source.read_bytes()==raw
    c=Closure(raw)
    assert c.functions[110][1]==[b'keyTake',b'SetMotion',b'subState',b'stateLabel']
    assert c.functions[113][1][:4]==[b'owner',b'IsDamage',b'func',b'call']
    # Return function113 tests owner.IsDamage and calls func[0] before checking
    # owner.motion. func[0] releases any captured target, then ReleaseActor.
    assert c.functions[113][2][1:4]==[(0,9,1,0,0),(1,8,1,1,2),(1,6,1,2,1)]
    assert c.functions[105][1][-1]==b'ReleaseActor'
    checks=dict(full_original_flow=True,native_GPU_equal=True,unobserved_control_equal=True,
        substantial_actor_pairs=actor_pairs>=340,actual_return_object_pairs=shot_pairs>=20,
        actual_owner_hit_during_return=bool(original_hit)and original_hit['take']in [2,3]and not original_hit['captured'],
        return_observed_before_hit=bool(original_hit)and any(count<original_hit['count']for count in original_return),
        next_update_release=bool(original_hit)and original_release==original_hit['count']+1,
        same_native_hit_release=bool(native_hit)and original_hit is not None and int(native_hit['count'])==original_hit['count']and native_end==original_release,
        complete_shot_lifetime_and_release=not critical_missing,no_differences=not differences)
    result=dict(scope=__doc__,passed=all(checks.values()),checks=checks,actor_pairs=actor_pairs,shot_pairs=shot_pairs,presence_pairs=presence_pairs,
        original_hit=original_hit,original_release_count=original_release,return_counts=original_return,differences=differences,
        missing_periodic_counts=missing,original_polling_errors=o['polling_errors'],replay_sha256=sha(a.replay),
        critical_sample_interval=[first_native_shot,native_end],missing_critical_counts=critical_missing,
        original_report_sha256=sha(a.original/'report.json'),original_samples_sha256=sha(a.original/'samples.jsonl'),
        source=dict(original='data/actor/kasen_shot.nut',prepared=str(source),sha256=sha(source)),verifier_sha256=sha(Path(__file__)),
        same_Present=False,pixels=False,whole_character_complete=False,
        limits=['Only uncaptured return interrupted by actual owner damage; captured-target interruption remains unexecuted.',
                'Original states are polled, with full object-presence windows requested; no all-field or every-update equivalence claim.'])
    with a.output.open('x',encoding='utf8')as f:f.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items()if k not in ['differences','return_counts']}));return 0 if result['passed']else 1

if __name__=='__main__':raise SystemExit(main())
