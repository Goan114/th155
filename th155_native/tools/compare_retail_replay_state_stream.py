"""Compare actual retail Present-thread actor words against native browser replay."""
import argparse,collections,json,struct
from pathlib import Path
from check_native_story_flow import sha,write


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['reference','stream','native','output']:parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--partial',action='store_true',help='Diagnostic only;never accept incomplete original playback.')
    parser.add_argument('--reference-report',type=Path,help='Explicit independently audited original completion report; preserve a missed observer result.')
    args=parser.parse_args();plan=json.loads((args.reference/'plan.json').read_text('utf8'))
    native=json.loads((args.native/'report.json').read_text('utf8'));assert native['replay_sha256']==plan['replay_sha256']
    original_path=args.reference_report or args.reference/'reference/report.json'
    original=json.loads(original_path.read_text('utf8'))if original_path.exists()else None
    if not args.partial:assert original and original['passed']
    fields=['battle_count','state','round','side','master_or_slave','life','x','y','vx','vy','direction','motion','take','key']
    expected={};native_duplicates=[]
    for line in (args.native/'behavior.txt').read_text('ascii').splitlines():
        row=line.split();key=(int(row[1]),int(row[4]),int(row[5]));value=[int(v)for v in row[1:7]]
        value += [struct.unpack('<I',struct.pack('<f',float(v)))[0]for v in row[7:12]]+[int(v)for v in row[12:15]]
        if key in expected:native_duplicates.append(key)
        expected[key]=value
    original_rows={};ambiguous=[];present_rows=0;flows=[]
    text=args.stream.read_text('ascii');lines=text.splitlines()
    if args.partial and not text.endswith('\n'):lines=lines[:-1]
    for line in lines:
        row=line.split()
        if row[:1]==['FLOW']:flows.append(list(map(int,row[1:])));continue
        if row[:1]!=['STATE']:continue
        assert len(row)==16;present_rows+=1;key=(int(row[2]),int(row[5]),int(row[6]))
        if key[0]<=0:continue
        value=list(map(int,row[2:8]))+[int(v,16)for v in row[8:13]]+list(map(int,row[13:16]))
        if key in original_rows and original_rows[key]!=value:ambiguous.append(dict(key=key,first=original_rows[key],later=value,present=int(row[1])))
        original_rows[key]=value
    keys=sorted(original_rows.keys()&expected.keys());mismatches=[];counts=collections.Counter();equal_rows=0
    for key in keys:
        left,right=original_rows[key],expected[key];difference={name:dict(original=l,native=r)for name,l,r in zip(fields,left,right)if l!=r}
        if difference:
            counts.update(difference.keys())
            if len(mismatches)<12:mismatches.append(dict(key=key,differences=difference))
        else:equal_rows+=1
    missing=sorted(expected.keys()-original_rows.keys());extra=sorted(original_rows.keys()-expected.keys())
    checks=dict(original_natural_return=bool(original and original['passed']),native_browser_complete=native['passed'],
        unchanged_replay=bool(original and original['initial_files']['replay/phase1.rep']==native['replay_sha256']),
        paired_private_profile=native.get('fixture_sha256')==plan['fixture_sha256']and native.get('fixture_unchanged',False),
        original_tuple_matches_plan=bool(original and all(original['initial_files'][n]==pin['sha256']for n,pin in plan['original_tuple'].items())),
        native_driver_bound=sha(Path(native['command'][0]))==native['driver_sha256'],
        native_keys_unique=not native_duplicates,original_same_count_samples_stable=not ambiguous,all_native_sample_keys_captured=not missing,
        no_extra_original_counts=not extra,all_compared_fields_equal=bool(keys)and equal_rows==len(keys))
    report=dict(passed=not args.partial and all(checks.values()),scope=__doc__,checks=checks,partial=args.partial,
        original_backend='Unmodified fixed EXE/PAKs inisolated rootlessWine,Present-dispatch observation only',
        key_policy='Actual battle.count/side/master-or-slave;original input cursor isnot inferred from polling orclaimed observed.',fields=fields,
        native_rows=len(expected),original_rows=len(original_rows),original_Present_rows=present_rows,compared_rows=len(keys),exact_rows=equal_rows,
        mismatch_rows=len(keys)-equal_rows,differences_by_field=dict(counts),first_mismatches=mismatches,
        first_missing=missing[:8],missing_rows=len(missing),first_extra=extra[:8],extra_rows=len(extra),ambiguous_samples=ambiguous[:8],ambiguous_count=len(ambiguous),
        replay_state_transitions=flows,reference_plan_sha256=sha(args.reference/'plan.json'),reference_report_sha256=sha(original_path)if original else None,
        native_report_sha256=sha(args.native/'report.json'),native_trace_sha256=sha(args.native/'behavior.txt'),original_stream_sha256=sha(args.stream),
        paired_fixture_sha256=plan['fixture_sha256'],native_fixture_sha256=native.get('fixture_sha256'),
        verifier_sha256=sha(Path(__file__)),paired_framebuffers=False,pixels_compared=False,complete_original_game_state_compared=False)
    write(args.output,report);print(json.dumps({k:report[k]for k in ['passed','checks','original_rows','native_rows','compared_rows','exact_rows','mismatch_rows','differences_by_field','first_mismatches']}));return 0 if report['passed']or args.partial else 1


if __name__=='__main__':raise SystemExit(main())
