"""Qualify one complete actor/team replay comparison plus an every-update GPU run."""
import argparse,hashlib,json
from pathlib import Path
from check_native_story_flow import ROOT


def read(p):return json.loads(p.read_text('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['native','gpu','reference','selection','output']:p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();n,g,r=a.native,a.gpu,a.reference;selection=read(a.selection);selected=selection.get('selected',selection.get('selection'))
    native=read(n/'report.json');gpu=read(g/'report.json');original=read(r/'reference/report.json');comparison=read(r/'comparison.json');actors=read(r/'comparison.actors.json');plan=read(r/'plan.json')
    current=ROOT/'build/prepared-resources/manifest.json'
    checks=dict(native_full_playback=native['passed'],GPU_every_update=gpu['passed']and gpu['window']['updates']==gpu['window']['rendered_frames']and gpu['window']['frames_with_missing_visuals']==0,
        native_GPU_identical=all((n/f).read_bytes()==(g/f).read_bytes()for f in ['behavior.txt','teams.txt','physical.bin']),
        original_natural_return=original['passed']and original['last_ui']['replay']==original['last_ui']['fade']==original['last_ui']['pause']==0 and(original['last_ui']['browser']or original['last_ui']['title']),
        all_actor_words_match=actors['passed']and actors['mismatch_rows']==actors['missing_rows']==actors['extra_rows']==actors['ambiguous_count']==0,
        all_typed_team_words_match=comparison['passed']and comparison['mismatch_rows']==0,
        immutable_replay=native['replay_sha256']==gpu['replay_sha256']==selected['sha256']==plan['replay_sha256']==original['initial_files']['replay/phase1.rep'],
        current_resources=native['base_manifest_sha256']==gpu['base_manifest_sha256']==sha(current),
        original_tuple=all(original['initial_files'][f]==pin['sha256']for f,pin in plan['original_tuple'].items()),
        frozen_source_bound=sha(r/'state-source.cpp')==plan['DLL_source_sha256'],
        native_drivers_bound=all(sha(Path(report['command'][0]))==report['driver_sha256']for report in [native,gpu]),
        comparison_traces_bound=sha(r/'retail-replay-state.tsv')==comparison['original_stream_sha256']==actors['original_stream_sha256']and sha(n/'teams.txt')==comparison['native_team_trace_sha256']and sha(n/'behavior.txt')==actors['native_trace_sha256'],
        comparison_reports_bound=sha(r/'comparison.actors.json')==comparison['actor_comparison_sha256']and sha(n/'report.json')==comparison['native_report_sha256']==actors['native_report_sha256'],
        original_VM_values_unchanged=original['VM_calls']==original['VM_field_writes']==0 and not original['clocks_random_or_actor_state_replaced'],
        shared_private_worker=plan['private_worker_reused']and all(pin['mount_read_only']for pin in plan['original_tuple'].values()))
    fields=comparison['team_fields'];values=[{k:set()for k in fields}for _ in range(2)]
    for line in(n/'teams.txt').read_text('ascii').splitlines():
        cols=line.split()
        for key,value in zip(fields,cols[5:]):values[int(cols[4])][key].add(value)
    motions={}
    for line in(n/'behavior.txt').read_text('ascii').splitlines():
        cols=line.split();motions.setdefault((int(cols[4]),int(cols[5])),set()).add(int(cols[12]))
    metadata=native['metadata'];motion_rows=[dict(side=side,role='slave'if role else'master',character=metadata['slave_name'if role else'master_name'][side],motions=sorted(ids))for(side,role),ids in sorted(motions.items())]
    refs=[n/'report.json',g/'report.json',r/'comparison.json',r/'comparison.actors.json',r/'reference/report.json',r/'plan.json',a.selection]
    files=[f for directory in [n,g,r,a.selection.parent]for f in directory.rglob('*')if f.is_file()]
    passed=all(checks.values());result=dict(scope=__doc__,passed=passed,completed=int(passed),total=1,percentage=100*int(passed),checks=checks,
        masters=metadata['master_name'],slaves=metadata['slave_name'],track_frames=native['track_frames'],replay_sha256=native['replay_sha256'],actor_rows=actors['compared_rows'],actor_fields=actors['fields'],
        team_rows=comparison['compared_team_rows'],typed_team_values=comparison['typed_resource_values'],team_fields=fields,
        team_fields_with_temporal_variation=[k for k in fields if any(len(v[k])>1 for v in values)],team_constants_by_side=[{k:next(iter(v[k]))for k in fields if len(v[k])==1}for v in values],actor_motion_summary=motion_rows,
        resource_manifest_sha256=native['base_manifest_sha256'],driver_sha256=dict(input=native['driver_sha256'],GPU=gpu['driver_sha256']),
        original_observer=dict(DLL_sha256=plan['DLL_sha256'],source_sha256=plan['DLL_source_sha256'],instrumentation='Present dispatch interception for read-only sampling in isolated process; no VM calls or actor/input/clock/random replacement.'),
        references={f.as_posix():sha(f)for f in refs},verifier_sha256=sha(Path(__file__)),inventory=dict(files=len(files),bytes=sum(f.stat().st_size for f in files),full_resource_copies=0),
        pixels=False,whole_character_or_game_complete=False,limits=['Only listed actor fields and typed team slots; character-internal counters, children and other branches are separate requirements.','Recorded partner metadata or constant state does not prove active partner behavior.','Present state sampling is not framebuffer or pixel equality.'])
    a.output.write_bytes((json.dumps(result,indent=2)+'\n').encode());print(json.dumps({k:result[k]for k in ['passed','completed','total','actor_rows','team_rows','typed_team_values']}));return 0 if passed else 1


if __name__=='__main__':raise SystemExit(main())
