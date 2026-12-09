"""Compare typed original Present team slots and the existing fourteen actor fields."""
import argparse,collections,json,struct,subprocess,sys
from pathlib import Path
from check_native_story_flow import ROOT,sha,write
from native_team_resource_trace import FIELDS as BASE_FIELDS


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['reference','stream','native','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();actor_output=a.output.with_suffix('.actors.json')
    command=[sys.executable,str(ROOT/'tools/compare_retail_replay_state_stream.py'),'--reference',str(a.reference),
        '--stream',str(a.stream),'--native',str(a.native),'--output',str(actor_output)]
    run=subprocess.run(command,capture_output=True,cwd=ROOT)
    assert actor_output.exists(),run.stderr.decode('utf8',errors='replace')
    actors=json.loads(actor_output.read_text('utf8'));native_report=json.loads((a.native/'report.json').read_text('utf8'))
    FIELDS=native_report.get('team_trace',{}).get('fields',BASE_FIELDS)
    trace=a.native/'teams.txt';expected={};duplicates=[]
    for line in trace.read_text('ascii').splitlines():
        row=line.split();assert len(row)==5+len(FIELDS)
        key=(int(row[1]),int(row[4]));values=[]
        for token in row[5:]:
            kind,value=token.split(':');assert kind in ['i','f','b']
            values.append((0x05000002,int(value)&0xffffffff)if kind=='i'else
                          (0x01000008,int(value))if kind=='b'else
                          (0x05000004,struct.unpack('<I',struct.pack('<f',float(value)))[0]))
        if key in expected:duplicates.append(key)
        expected[key]=tuple(map(int,row[1:5]))+tuple(values)
    observed={};ambiguous=[];errors=[];header=False;present_rows=0
    for line in a.stream.read_text('ascii').splitlines():
        row=line.split()
        if row[:1]==['TH155_REPLAY_TEAM_V1']:
            original_fields=next(t[7:].split(',')for t in row if t.startswith('fields='))
            header=set(FIELDS).issubset(original_fields);continue
        if row[:1]==['TEAM_ERROR']:errors.append(line);continue
        if row[:1]!=['TEAM']:continue
        assert header and len(row)==6+len(original_fields);present_rows+=1
        key=(int(row[2]),int(row[5]))
        if key[0]<=0:continue
        values=tuple(map(int,row[2:6]))+tuple(tuple(int(v,16)for v in token.split(':'))for token in [row[6+original_fields.index(name)]for name in FIELDS])
        if key in observed and observed[key]!=values:ambiguous.append(key)
        observed[key]=values
    keys=sorted(expected.keys()&observed.keys());counts=collections.Counter();examples=[];exact=0
    for key in keys:
        diffs={name:dict(original=o,native=n)for name,o,n in zip(['count','state','round','side']+FIELDS,observed[key],expected[key])if o!=n}
        if diffs:
            counts.update(diffs.keys())
            if len(examples)<12:examples.append(dict(key=key,differences=diffs))
        else:exact+=1
    missing=sorted(expected.keys()-observed.keys());extra=sorted(observed.keys()-expected.keys())
    checks=dict(original_and_actor_comparison=run.returncode==0 and actors['passed'],
        original_team_schema=header,no_original_missing_or_nonnumeric_slot=not errors,
        native_team_trace_bound=native_report.get('team_trace',{}).get('sha256')==sha(trace),
        two_teams_per_actor_update=len(expected)*2==actors['native_rows'],
        native_unique=not duplicates,original_same_count_stable=not ambiguous,
        complete_key_set=not missing and not extra,all_typed_values_equal=bool(keys)and exact==len(keys))
    report=dict(scope=__doc__,passed=all(checks.values()),checks=checks,team_fields=FIELDS,
        compared_team_rows=len(keys),exact_team_rows=exact,typed_resource_values=len(keys)*len(FIELDS),
        original_Present_team_rows=present_rows,mismatch_rows=len(keys)-exact,differences_by_field=dict(counts),first_mismatches=examples,
        missing=missing[:8],extra=extra[:8],ambiguous=ambiguous[:8],slot_errors=errors[:8],
        actor_comparison=str(actor_output),actor_comparison_sha256=sha(actor_output),
        native_report_sha256=sha(a.native/'report.json'),native_team_trace_sha256=sha(trace),original_stream_sha256=sha(a.stream),
        verifier_sha256=sha(Path(__file__)),original_all_states_children_or_pixels=False)
    write(a.output,report);print(json.dumps({k:report[k]for k in ['passed','checks','compared_team_rows','typed_resource_values','mismatch_rows','differences_by_field','first_mismatches']}));return 0 if report['passed']else 1


if __name__=='__main__':raise SystemExit(main())
