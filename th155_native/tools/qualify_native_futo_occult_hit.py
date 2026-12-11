"""Pair one actual Futo nine-plate occult hit; not full-character acceptance."""
import argparse,csv,hashlib,json,struct
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['native','gpu','control','original','replay','output']:
        p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();sha=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
    read=lambda path:json.loads(path.read_text('utf8'))
    n=read(a.native/'report.json');g=read(a.gpu/'report.json');u=read(a.control/'report.json');o=read(a.original/'report.json')
    assert n['passed']and g['passed']and u['passed']and o['passed']and o['returned_browser_or_title']
    root=Path(__file__).resolve().parents[1];version=read(root/'evidence/version.json')['files']
    assert all(o['initial_files'][name]==version[name]['sha256']for name in ['th155.exe','th155.pak','th155b.pak'])
    assert o['replay_file_unchanged']and o['VM_calls']==o['process_writes']==0 and not o['injection']
    assert o['observer_sha256']==sha(a.original.parent/'frozen-tools/observe_retail_spellA_replay.py')
    assert n['base_manifest_sha256']==g['base_manifest_sha256']==u['base_manifest_sha256']
    for folder,report in [(a.native,n),(a.gpu,g)]:
        assert report['futo_helper_sha256']==sha(folder/'futo-helper.py')
    assert n['replay_sha256']==g['replay_sha256']==u['replay_sha256']==o['initial_files']['replay/phase1.rep']==sha(a.replay)
    assert (a.native/'behavior.txt').read_bytes()==(a.gpu/'behavior.txt').read_bytes()==(a.control/'behavior.txt').read_bytes()
    assert (a.native/'futo.tsv').read_bytes()==(a.gpu/'futo.tsv').read_bytes()
    actors={}
    for line in (a.native/'behavior.txt').read_text('ascii').splitlines():
        row=line.split()
        if row[5]=='0':actors[int(row[1]),int(row[4])]=dict(life=int(row[6]),x=float(row[7]),y=float(row[8]),motion=int(row[12]),take=int(row[13]))
    balls={int(row['count']):row for row in csv.DictReader((a.native/'futo.tsv').open(),delimiter='\t')}
    samefloat=lambda x,y:struct.pack('<f',float(x))==struct.pack('<f',float(y))
    differences=[];actor_pairs=ball_pairs=special_pairs=0
    for line in (a.original/'samples.jsonl').read_text('utf8').splitlines():
        row=json.loads(line);count=row['count']
        for side,t in enumerate(row['teams']):
            expected=actors.get((count,side))
            if expected is None:continue
            actor_pairs+=1
            for key,value in expected.items():
                same=samefloat(t[key],value)if key in ['x','y']else t[key]==value
                if not same:differences.append(dict(count=count,side=side,field=key,original=t[key],native=value))
        if count not in balls:continue
        expected=balls[count]
        # The frozen retail command observes these two attack motions. The
        # later2507 fade is outside that capture, not a missing retail actor.
        if int(expected['motion'])not in [2508,2509]:continue
        # Free smoke can use the same PAT motion; actual shots carry the
        # shot hit/cancel fields. Match only that qualified object.
        candidates=[v for v in row.get('objects',[])if 'hitResult'in v and 'cancelCount'in v and 'flag1'in v and v['motion']==int(expected['motion'])]
        if len(candidates)!=1:
            differences.append(dict(count=count,field='qualified_ball_count',original=len(candidates),native=1));continue
        ball=candidates[0];ball_pairs+=1
        flag={'true':True,'null':None,'0':0}[expected['armed']]
        fields=dict(motion=int(expected['motion']),take=int(expected['take']),count=int(expected['age']),hitResult=int(expected['hit']),hitStopTime=int(expected['stop']),flag1=flag)
        for key,value in fields.items():
            if ball.get(key)!=value:differences.append(dict(count=count,field=key,original=ball.get(key),native=value))
        for key in ['x','y']:
            if not samefloat(ball[key],expected[key]):differences.append(dict(count=count,field='ball_'+key,original=ball[key],native=expected[key]))
        if not samefloat(row['camera_shake'],expected['shake']):differences.append(dict(count=count,field='shake',original=row['camera_shake'],native=expected['shake']))
        if int(expected['stop'])>0 and int(expected['hit'])&1:special_pairs+=1
    checks=dict(full_original_flow=o['passed'],native_GPU_exact=True,observer_actor_traces_unchanged=True,
        substantial_actor_pairs=actor_pairs>=1000,actual_ball_pairs=ball_pairs>=100,special_hit_stop_paired=special_pairs>=5,no_differences=not differences)
    result=dict(passed=all(checks.values()),scope=__doc__,checks=checks,actor_pairs=actor_pairs,ball_pairs=ball_pairs,special_pairs=special_pairs,differences=differences,
        float_comparison='binary32 recovery from nine-significant-digit native telemetry',observed_ball_motions=[2508,2509],fade_motion2507_compared=False,same_Present=False,pixels=False,
        original_report_sha256=sha(a.original/'report.json'),original_trace_sha256=sha(a.original/'samples.jsonl'),replay_sha256=sha(a.replay),
        verifier_sha256=sha(Path(__file__)))
    with a.output.open('x',encoding='utf8')as f:f.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items()if k!='differences'}));return 0 if result['passed']else 1

if __name__=='__main__':
    raise SystemExit(main())
