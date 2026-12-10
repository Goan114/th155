"""Qualify one complete actor/team replay comparison plus an every-update GPU run."""
import argparse,hashlib,json
from pathlib import Path
from check_native_story_flow import ROOT
from observe_retail_stream_replay import read_ui


def read(p):return json.loads(p.read_text('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['native','gpu','reference','selection','output']:p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--scalar-audit',type=Path,help='Complete scalar comparison report, alongside the public actor/team comparison.')
    p.add_argument('--instrumentation',type=Path,help='Frozen diagnostic build report, headers and binaries for --scalar-audit.')
    p.add_argument('--retail-instrumentation',type=Path,help='Reuse an earlier original capture with the identical audit headers and watch configuration.')
    p.add_argument('--stock-driver',type=Path,help='Archived stock GPU executable when its original bin path has since been rebuilt.')
    a=p.parse_args();n,g,r=a.native,a.gpu,a.reference;selection=read(a.selection);selected=selection.get('selected',selection.get('selection'))
    if bool(a.scalar_audit)!=bool(a.instrumentation):p.error('--scalar-audit and --instrumentation must be supplied together')
    if a.retail_instrumentation and not a.instrumentation:p.error('--retail-instrumentation requires --instrumentation')
    native=read(n/'report.json');gpu=read(g/'report.json');original=read(r/'reference/report.json');comparison=read(r/'comparison.json');actors=read(r/'comparison.actors.json');plan=read(r/'plan.json')
    current=ROOT/'build/prepared-resources/manifest.json';stock_driver=a.stock_driver or Path(gpu['command'][0])
    terminal=read_ui(r/'retail-replay-state.tsv')
    def returned(ui):return bool(ui)and ui['replay']==ui['fade']==ui['pause']==0 and bool(ui['browser']or ui['title'])
    checks=dict(native_full_playback=native['passed'],GPU_every_update=gpu['passed']and gpu['window']['updates']==gpu['window']['rendered_frames']and gpu['window']['frames_with_missing_visuals']==0,
        native_GPU_identical=all((n/f).read_bytes()==(g/f).read_bytes()for f in ['behavior.txt','teams.txt','physical.bin']),
        original_natural_return=original['passed']and returned(terminal)and('last_ui'not in original or returned(original['last_ui'])),
        original_controller_bound=all(sha(r/'frozen-tools'/name)==digest for name,digest in plan['frozen_tools_sha256'].items())and(original.get('observer_sha256')is None or original['observer_sha256']==plan['frozen_tools_sha256']['observe_retail_natural_replay.py']),
        all_actor_words_match=actors['passed']and actors['mismatch_rows']==actors['missing_rows']==actors['extra_rows']==actors['ambiguous_count']==0,
        all_typed_team_words_match=comparison['passed']and comparison['mismatch_rows']==0,
        immutable_replay=native['replay_sha256']==gpu['replay_sha256']==selected['sha256']==plan['replay_sha256']==original['initial_files']['replay/phase1.rep'],
        current_resources=native['base_manifest_sha256']==gpu['base_manifest_sha256']==sha(current),
        original_tuple=all(original['initial_files'][f]==pin['sha256']for f,pin in plan['original_tuple'].items()),
        frozen_source_bound=sha(r/'state-source.cpp')==plan['DLL_source_sha256'],
        native_drivers_bound=sha(Path(native['command'][0]))==native['driver_sha256']and sha(stock_driver)==gpu['driver_sha256'],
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
    if a.stock_driver:refs.append(a.stock_driver)
    scalar=None
    if a.scalar_audit:
        audit=read(a.scalar_audit);build_path=a.instrumentation/'instrumentation-build.json';build=read(build_path)
        retail_dir=a.retail_instrumentation or a.instrumentation;retail_path=retail_dir/'instrumentation-build.json';retail_build=read(retail_path)
        expected_inputs={str(n/'audit.txt'):sha(n/'audit.txt'),str(r/'retail-replay-state.tsv'):sha(r/'retail-replay-state.tsv')}
        header_names={'script_state_digest.h','native_script_state_audit.h','retail_script_state_audit.h','watch-fields.h'}
        headers={Path(name.replace('\\','/')).name:digest for name,digest in build['sources'].items()if Path(name.replace('\\','/')).name in header_names}
        retail_headers={Path(name.replace('\\','/')).name:digest for name,digest in retail_build['sources'].items()if Path(name.replace('\\','/')).name in header_names}
        # The mutable build directory may already contain a later diagnostic.
        # Validate the executable archived with this capture instead.
        checks['native_drivers_bound']=native['driver_sha256']==sha(a.instrumentation/'diagnostic-driver.exe')and gpu['driver_sha256']==sha(stock_driver)
        checks.update(scalar_full_comparison=audit['passed']and not audit['partial']and audit['paired_rows']==actors['compared_rows']and audit['mismatch_rows']==audit['missing_rows']==audit['extra_rows']==0 and not audit['instrumentation_errors'],
            scalar_inputs_bound=audit['input_sha256']==expected_inputs,
            diagnostic_native_bound=native['driver_sha256']==build['outputs']['th155-audit-input.exe']==sha(a.instrumentation/'diagnostic-driver.exe'),
            diagnostic_original_bound=plan['DLL_sha256']==retail_build['outputs']['retail-script-state.dll']==sha(retail_dir/'diagnostic-observer.dll'),
            diagnostic_sources_bound=headers.keys()==header_names and headers==retail_headers and all(sha(a.instrumentation/name)==digest and sha(retail_dir/name)==digest for name,digest in headers.items())and build['watch_fields']==retail_build['watch_fields']and build.get('group_watch')==retail_build.get('group_watch')and plan['DLL_source_sha256']==next(digest for name,digest in retail_build['sources'].items()if name.replace('\\','/').endswith('/retail_script_state.cpp')),
            diagnostic_compiler=all(b['compiler']=='VS2015 Update3 190024210 x86 /fp:strict'and b['diagnostic_only']for b in [build,retail_build]),
            diagnostic_stock_GPU_bound=gpu['driver_sha256']==build['production_binaries']['th155-native.exe'])
        scalar=dict(paired_rows=audit['paired_rows'],paired_field_slots=audit['paired_field_slots'],fields_by_schema=audit['fields_by_schema'],hash_algorithm=audit['hash_algorithm'],limits=audit['limits'])
        refs += [a.scalar_audit,build_path]
        if a.retail_instrumentation:refs.append(retail_path)
    directories=[n,g,r,a.selection.parent]+([a.instrumentation]if a.instrumentation else[])
    if a.retail_instrumentation:directories.append(a.retail_instrumentation)
    files={f.resolve()for directory in directories for f in directory.rglob('*')if f.is_file()}
    stages=dict(native_playback=bool(checks['native_full_playback']),GPU_playback=bool(checks['GPU_every_update']and checks['native_GPU_identical']),original_actor_team_pair=all(checks[k]for k in ['original_natural_return','all_actor_words_match','all_typed_team_words_match','immutable_replay','current_resources','original_tuple','frozen_source_bound','native_drivers_bound','comparison_traces_bound','comparison_reports_bound','original_VM_values_unchanged','shared_private_worker']))
    if a.scalar_audit:stages['original_scalar_pair']=all(checks[k]for k in ['scalar_full_comparison','scalar_inputs_bound','diagnostic_native_bound','diagnostic_original_bound','diagnostic_sources_bound','diagnostic_compiler','diagnostic_stock_GPU_bound'])
    passed=all(checks.values());result=dict(scope=__doc__,passed=passed,completed=int(passed),total=1,percentage=100*int(passed),checks=checks,
        masters=metadata['master_name'],slaves=metadata['slave_name'],track_frames=native['track_frames'],replay_sha256=native['replay_sha256'],actor_rows=actors['compared_rows'],actor_fields=actors['fields'],
        team_rows=comparison['compared_team_rows'],typed_team_values=comparison['typed_resource_values'],team_fields=fields,
        team_fields_with_temporal_variation=[k for k in fields if any(len(v[k])>1 for v in values)],team_constants_by_side=[{k:next(iter(v[k]))for k in fields if len(v[k])==1}for v in values],actor_motion_summary=motion_rows,
        resource_manifest_sha256=native['base_manifest_sha256'],driver_sha256=dict(input=native['driver_sha256'],GPU=gpu['driver_sha256']),
        original_observer=dict(DLL_sha256=plan['DLL_sha256'],source_sha256=plan['DLL_source_sha256'],terminal_UI=terminal,instrumentation='Present dispatch interception for read-only sampling in isolated process; no VM calls or actor/input/clock/random replacement.'),
        references={f.as_posix():sha(f)for f in refs},verifier_sha256=sha(Path(__file__)),inventory=dict(files=len(files),bytes=sum(f.stat().st_size for f in files),full_resource_copies=0),
        stages=stages,stage_progress=dict(completed=sum(stages.values()),total=len(stages),percentage=100*sum(stages.values())/len(stages)),scalar_audit=scalar,pixels=False,whole_character_or_game_complete=False,limits=['Only listed actor fields, typed team slots and optional primitive actor-slot digests; opaque object contents, children and other branches are separate requirements.','Recorded partner metadata or constant state does not prove active partner behavior.','Present state sampling is not framebuffer or pixel equality.'])
    a.output.write_bytes((json.dumps(result,indent=2)+'\n').encode());print(json.dumps({k:result[k]for k in ['passed','completed','total','actor_rows','team_rows','typed_team_values']}));return 0 if passed else 1


if __name__=='__main__':raise SystemExit(main())
