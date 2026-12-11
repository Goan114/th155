"""Pair an explicitly derived B3 tap with read-only original owner/child samples."""
import argparse,csv,hashlib,json,struct
from pathlib import Path

def read(p):return json.loads(p.read_text('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def f32(a,b):return struct.pack('<f',float(a))==struct.pack('<f',float(b))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['native','gpu','control','original','replay','output']:p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();n=read(a.native/'report.json');g=read(a.gpu/'report.json');u=read(a.control/'report.json');o=read(a.original/'report.json')
    root=Path(__file__).resolve().parents[1];version=read(root/'evidence/version.json')['files']
    assert n['passed']and g['passed']and u['passed']and o['passed']and o['returned_browser_or_title']
    assert all(o['initial_files'][name]==version[name]['sha256']for name in ['th155.exe','th155.pak','th155b.pak'])
    assert o['VM_calls']==o['process_writes']==0 and not o['injection']and o['replay_file_unchanged']
    assert n['base_manifest_sha256']==g['base_manifest_sha256']
    assert n['base_manifest_sha256']==u['base_manifest_sha256']and n['driver_sha256']==u['driver_sha256']
    assert n['replay_sha256']==g['replay_sha256']==o['initial_files']['replay/phase1.rep']==sha(a.replay)
    assert o['observer_sha256']==sha(a.original.parent/'frozen-tools/observe_retail_spellA_replay.py')
    assert o['maxcount']==o['expected_replay_updates']==n['track_frames'][0]
    for f in ['behavior.txt','teams.txt','jyoon.tsv']:assert(a.native/f).read_bytes()==(a.gpu/f).read_bytes(),f
    for f in ['behavior.txt','teams.txt']:assert(a.native/f).read_bytes()==(a.control/f).read_bytes(),f
    assert u['replay_sha256']==n['replay_sha256']
    for folder in [a.native,a.gpu,a.control]:
        profile=read(folder/'workspace.json')['private_profile_sha256']
        assert all(profile[name]==o['initial_files'][name]for name in ['system.dat','score.dat'])
    for folder,r in [(a.native,n),(a.gpu,g)]:assert r['jyoon_helper_sha256']==sha(folder/'jyoon-helper.py')
    actors={}
    for line in(a.native/'behavior.txt').read_text('ascii').splitlines():
        r=line.split();key=tuple(map(int,[r[1],r[4],r[5]]));assert key not in actors
        actors[key]=dict(life=int(r[6]),x=float(r[7]),y=float(r[8]),motion=int(r[12]),take=int(r[13]))
    owners={}
    for r in csv.DictReader((a.native/'jyoon.tsv').open(),delimiter='\t'):
        key=(int(r['count']),int(r['side']));assert key not in owners;owners[key]=r
    differences=[];actor_pairs=owner_pairs=child_pairs=0;before=after=late=False
    samples=[json.loads(line)for line in(a.original/'samples.jsonl').read_text('utf8').splitlines()]
    expected_counts=set(range(o['sample_count_phase'],o['maxcount']+1,6))
    sampled_counts={r['count']for r in samples}
    missing_samples=sorted(expected_counts-sampled_counts)
    for r in samples:
        count=r['count']
        for side,t in enumerate(r['teams']):
            role=0 if t['role']=='master'else 1;v=actors[(count,side,role)];actor_pairs+=1
            for key,val in v.items():
                same=f32(t[key],val)if key in ['x','y']else t[key]==val
                if not same:differences.append(dict(count=count,side=side,field=key,original=t[key],native=val))
            if 'jyoon'not in t:continue
            q=t['jyoon'];v=owners[(count,side)];owner_pairs+=1
            expected=dict(active=bool(int(v['active'])),banned=bool(int(v['banned'])),owner_motion=int(v['owner_motion']),
                owner_take=int(v['owner_take']),current_role='master'if v['current_role']=='0'else'slave')
            for key,val in expected.items():
                if q[key]!=val:differences.append(dict(count=count,field=key,original=q[key],native=val))
            present=v['child_present']=='1'
            if(q['child']is not None)!=present:differences.append(dict(count=count,field='child_present'))
            elif present:
                child_pairs+=1
                for key in ['motion','take','x','y','life','count']:
                    val=v['child_'+key];actual=q['child'][key]
                    same=f32(actual,val)if key in ['x','y']else actual==int(val)
                    if not same:differences.append(dict(count=count,field='child_'+key,original=actual,native=val))
            before|=774<=count<=818 and q['active']and role==0
            after|=821<=count<=850 and role==1 and q['owner_motion']==3910 and q['child']is not None and q['child']['motion']==5009
            late|=count>=1100 and role==1
    checks=dict(full_original_flow=o['passed'],native_GPU_equal=True,unobserved_control_equal=True,substantial_actor_pairs=actor_pairs>=400,
        owner_child_paired=owner_pairs>=200 and child_pairs>=200,active_before_tap=before,ordinary_change_after_tap=after,
        extended_bench_observation=late,no_differences=not differences)
    checks['no_periodic_sample_gaps']=not missing_samples
    result=dict(scope=__doc__,passed=all(checks.values()),checks=checks,actor_pairs=actor_pairs,owner_pairs=owner_pairs,child_pairs=child_pairs,
        differences=differences,replay_sha256=sha(a.replay),original_report_sha256=sha(a.original/'report.json'),
        original_samples_sha256=sha(a.original/'samples.jsonl'),verifier_sha256=sha(Path(__file__)),
        completed=int(all(checks.values())),total=1,same_Present=False,pixels=False,
        original_polling_errors=o['polling_errors'],missing_periodic_counts=missing_samples,
        limits=['Original states are polled; current capture pairs sampled transitions, not every original update.',
            'One B3 tap replaces the first word of an existing A+B hold; subsequent source inputs remain unchanged.',
            'Only selected actor fields and the referenced Shion child are compared; other emitted objects and full character equivalence are unproven.'])
    with a.output.open('x',encoding='utf8')as f:f.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items()if k!='differences'}));return 0 if result['passed']else 1

if __name__=='__main__':raise SystemExit(main())
