"""Qualify selected replay boundary flows and the actual one-track retail run."""
import argparse,hashlib,json,struct
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['native','gpu','original','oracle','output']:
        p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--before',type=Path)
    a=p.parse_args();pins={};checks={}
    def read(path):
        raw=path.read_bytes();pins[str(path)]=hashlib.sha256(raw).hexdigest();return json.loads(raw)
    n=read(a.native/'report.json');g=read(a.gpu/'report.json');o=read(a.original/'report.json');oracle=read(a.oracle)
    nr={r['case']:r for r in n['cases']};gr={r['case']:r for r in g['cases']}
    assert set(nr)==set(gr)=={'valid','one_track','truncated_body','header_only'}
    for name,row in nr.items():
        checks[name+'_flow']=row['exit_code']==gr[name]['exit_code']==0 and not row['errors']and not gr[name]['errors']and row['events']==gr[name]['events']and 'replay_select 0'in row['events'][-1]
        checks[name+'_GPU_states_equal']=(a.native/name/'states.tsv').read_bytes()==(a.gpu/name/'states.tsv').read_bytes()
        checks[name+'_no_missing_visuals']=gr[name]['graphics']['frames_with_missing_visuals']==0
        result='null'if name in ['truncated_body','header_only']else'table'
        checks[name+'_load_result']=any(s.startswith('BOUNDARY_LOAD ')and s.endswith(' '+result)for s in row['events'])
    values={}
    for line in(a.native/'one_track/states.tsv').read_text('ascii').splitlines():
        r=line.split();values[int(r[1]),int(r[2])]=dict(life=int(r[3]),sp=int(r[4]),x=float(r[5]),y=float(r[6]),motion=int(r[7]),take=int(r[8]))
    differences=[];pairs=0;trace=a.original/'samples.jsonl'
    pins[str(trace)]=hashlib.sha256(trace.read_bytes()).hexdigest()
    for line in trace.read_text('utf8').splitlines():
        row=json.loads(line)
        for side,t in enumerate(row['teams']):
            expected=values.get((row['count'],side))
            if expected is None:continue
            pairs+=1
            for key,value in expected.items():
                equal=struct.pack('<f',t[key])==struct.pack('<f',value)if key in ['x','y']else t[key]==value
                if not equal:differences.append(dict(count=row['count'],side=side,field=key,original=t[key],native=value))
    version=json.loads((Path(__file__).resolve().parents[1]/'evidence/version.json').read_text('utf8'))['files']
    checks['pinned_original']=all(o['initial_files'][name]==version[name]['sha256']for name in ['th155.exe','th155.pak','th155b.pak'])
    checks['same_one_track_file']=nr['one_track']['replay_sha256']==o['initial_files']['replay/phase1.rep']and o['replay_file_unchanged']
    checks['original_complete']=o['passed']and o['returned_browser_or_title']and o['maxcount']==o['expected_replay_updates']
    checks['original_pair']=pairs>=300 and not differences
    checks['original_slot_guard']=oracle['passed']and oracle['cases']==9 and oracle['invalid_slots_no_op']
    if a.before:
        old=read(a.before/'report.json');case=next(r for r in old['cases']if r['case']=='one_track')
        checks['prior_failure_reproduced']=case['exit_code']!=0 and bool(case['errors'])and case['replay_sha256']==nr['one_track']['replay_sha256']
    result=dict(passed=all(checks.values()),checks=checks,original_actor_pairs=pairs,differences=differences,proofs=pins,scope=__doc__,
        float_comparison='binary32 recovery from nine-significant-digit native coordinates',same_Present=False,pixels=False,
        verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    with a.output.open('x',encoding='utf8')as f:f.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items()if k not in ['differences','proofs']}));return 0 if result['passed']else 1

if __name__=='__main__':
    raise SystemExit(main())
