"""Pair bounded read-only original polling with the exact native recording producer."""
import argparse,bisect,json
from pathlib import Path
from check_native_story_flow import ROOT,sha,write
from replay_info import read_tracks


def read(path):return json.loads(path.read_text('utf8'))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['original','producer','recording','output']:p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--case',choices=['spellA','grab-control','kasen-occult','kasen-spellA','nitori-capture'],default='spellA');p.add_argument('--gpu',type=Path)
    a=p.parse_args();r=read(a.original/'report.json');n=read(a.producer/'report.json');plan=read(a.producer/'plan.json');export=read(a.recording/'report.json')
    original=[json.loads(line)for line in(a.original/'samples.jsonl').read_text().splitlines()]
    save_frame=read(a.recording/'plan.json')['recording_save_frame'];assert save_frame>0
    # A completed producer can keep the VS scene while result dialogue stops
    # the battle clock. Pair only the prefix actually exported to this replay.
    states=[s for s in read(a.producer/'states.json')if s['scene']=='battle'and s['frame']<=save_frame];by_count={s['count']:s for s in states}
    offsets={s['frame']-s['count']for s in states};assert len(offsets)==1;offset=offsets.pop()
    events=[s for s in read(a.producer/'events.json')if s['scene']=='battle'];frames=[s['frame']for s in events]
    mismatches=[];state_pairs=0;event_pairs=0;object_pairs=0
    keys=[('raccoon','stock'),('revive','revive'),('take','take'),('motion','motion'),('hurt','hurt'),('flagState','flagState'),('invinGrab','invinGrab'),('centerStop','centerStop'),('event_getAttack_nonnull','handler')]
    for row in original:
        count=row['count'];actor=row['teams'][0]
        if count in by_count:
            state_pairs+=1;native=by_count[count]
            for i in range(2):
                for key in ['motion','life','sp','x','y']:
                    value=row['teams'][i][key]
                    # Native JSON serializer emits %g (six significant digits).
                    # This checks equality at recorded precision, not float bits.
                    if key in ['x','y']:value=float(format(value,'.6g'))
                    expected=native['teams'][i][key]
                    if value!=expected:mismatches.append(dict(count=count,team=i,field=key,original=value,native=expected))
        index=bisect.bisect_right(frames,count+offset)-1
        if index>=0:
            event_pairs+=1;native=events[index]
            for original_key,native_key in keys:
                value=actor[original_key];expected=native[native_key]
                if original_key=='flagState':value&=0xffffffff;expected&=0xffffffff
                if value!=expected:mismatches.append(dict(count=count,team=0,field=original_key,original=value,native=expected))
            if a.case=='kasen-spellA':
                value=sorted(o['take']for o in row.get('objects',[])if o['motion']==2509)
                expected=sorted(o['take']for o in native['kasen_shots'])
                object_pairs+=1
                if value!=expected:mismatches.append(dict(count=count,team=1,field='Kasen2509 live takes',original=value,native=expected))
            if a.case=='nitori-capture':
                value=sorted((o['take'],o['count'],o['hitResult'],o['cancelCount'])for o in row.get('objects',[])if o['motion']==4019 and 'hitResult'in o and 'cancelCount'in o)
                obj=native.get('nitori',{}).get('object')
                expected=[(obj['take'],obj['count'],obj['hitResult'],obj['cancel'])]if obj else[]
                object_pairs+=1
                if value!=expected:mismatches.append(dict(count=count,team=1,field='Nitori4019 take/count/hit/cancel',original=value,native=expected))
    armed=[s for s in original if s['teams'][0]['motion']==4000 and s['teams'][0]['event_getAttack_nonnull']]
    grab=[s for s in armed if s['teams'][1]['motion']==1800]
    metadata,tracks=read_tracks((a.recording/'recorded.rep').read_bytes())
    checks=dict(original_natural_playback_and_return=r['passed']and r['returned_browser_or_title'],
        unchanged_recording=r['replay_file_unchanged']and r['initial_files']['replay/phase1.rep']==sha(a.recording/'recorded.rep')==export['recording']['sha256'],
        exact_producer_bound=sha(a.producer/'plan.json')==n['plan_sha256']and sha(a.producer/'physical.bin')==n['physical_sha256']==export['physical_sha256'],
        original_EXE_pinned=r['initial_files']['th155.exe']==read(ROOT/'evidence/version.json')['files']['th155.exe']['sha256'],
        same_prepared_tuple=plan['manifest_sha256']==sha(ROOT/'build/prepared-resources/manifest.json'),
        two_actual_tracks=metadata['master_name']==['mamizou','nitori'if a.case=='nitori-capture'else'kasen'if a.case.startswith('kasen-')else'marisa']and len(tracks)==2 and len(tracks[0])==len(tracks[1])>0,
        bounded_original_complete=r['maxcount']==len(tracks[0])and state_pairs>=len(tracks[0])//6-4 and event_pairs>=state_pairs,
        observed_states_match=not mismatches,
        original_read_only=r['VM_calls']==r['process_writes']==0 and not r['injection'],
        native_no_actor_or_outcome_writes=not plan['actor_device_or_outcome_writes'])
    if a.case in['spellA','kasen-spellA']:
        checks['armed_window_observed']=bool(armed)and all(s['teams'][0]['take']in[3,4,5]and s['teams'][0]['hurt']==0 and s['teams'][0]['raccoon']==4 for s in armed)
        if a.case=='spellA':checks['actual_grab_whiff_during_window']=bool(grab)and all(s['teams'][1]['hitResult']==0 for s in grab)
        else:
            shots=[s for s in armed if s.get('objects')]
            checks['actual_Kasen_projectile_during_window']=len(shots)>=20
            checks['Kasen_hit_gate_zero']=bool(shots)and all(o['hitResult']==0 for s in shots for o in s['objects'])
            checks['Kasen_return_without_capture']=any(o['take']in[2,3]for s in shots for o in s['objects'])and all(s['teams'][1]['motion']!=2501 for s in armed)
            assert a.gpu is not None
            gpu=read(a.gpu/'report.json');checks['frozen_gpu_states_and_events']=gpu['passed']and gpu['checks']['frozen_states_exact']and gpu['checks']['frozen_events_exact']and gpu['physical_sha256']==n['physical_sha256']
    elif a.case=='nitori-capture':
        grab=[s for s in original if s['teams'][0]['motion']==301 and any(o['motion']==4019 and o['take']==4 for o in s.get('objects',[]))]
        captures=[s for s in original if any(o['motion']==4019 and o['take']==4 for o in s.get('objects',[]))]
        native_capture=[e for e in events if e.get('nitori',{}).get('object')and e['nitori']['object']['take']==4]
        checks['actual_capture_and_late_damage']=bool(grab)and any(s['count']>grab[-1]['count']and s['teams'][0]['life']<grab[0]['teams'][0]['life']for s in original)
        checks['captured_window_has_no_free_sample']=len(native_capture)==150 and [e['nitori']['object']['count']for e in native_capture]==list(range(150))and [e['frame']for e in native_capture]==list(range(native_capture[0]['frame'],native_capture[0]['frame']+150))and all(not e['free']for e in native_capture)and bool(captures)and all(s['teams'][0]['motion']in [201,301]for s in captures)
        checks['captured_handler_not_armed']=bool(captures)and all(s['teams'][0]['raccoon']==4 and not s['teams'][0]['event_getAttack_nonnull']for s in captures)
        assert a.gpu is not None
        gpu=read(a.gpu/'report.json');checks['frozen_gpu_states_and_events']=gpu['passed']and gpu['checks']['frozen_states_exact']and gpu['checks']['frozen_events_exact']and gpu['physical_sha256']==n['physical_sha256']
    else:
        grab=[s for s in original if s['teams'][0]['motion']==301 and s['teams'][1]['motion']==(2501 if a.case=='kasen-occult'else 1802)]
        checks['actual_grab_lock']=bool(grab)
        checks['actual_throw_damage_after_lock']=bool(grab)and any(s['count']>grab[-1]['count']and s['teams'][0]['life']<grab[0]['teams'][0]['life']for s in original)
        checks['resource_unchanged_and_handler_not_armed']=all(s['teams'][0]['raccoon']==4 and not s['teams'][0]['event_getAttack_nonnull']for s in original)
        assert a.gpu is not None
        gpu=read(a.gpu/'report.json');checks['frozen_gpu_states_and_events']=gpu['passed']and gpu['checks']['frozen_states_exact']and gpu['checks']['frozen_events_exact']and gpu['physical_sha256']==n['physical_sha256']
        if a.case=='kasen-occult':
            shot_events=[e for e in events if e['kasen_shots']]
            checks['native_shot_lifecycle_before_teardown']=bool(shot_events)and any(e['frame']>shot_events[-1]['frame']and not e['kasen_shots']for e in events)
            checks['native_shot_reaches_capture_take']=any(any(v['take']in[2,3]for v in e['kasen_shots'])for e in shot_events)
    report=dict(passed=all(checks.values()),scope=__doc__,checks=checks,state_pairs=state_pairs,event_pairs=event_pairs,
        mismatches=mismatches,armed_samples=len(armed),grab_samples=len(grab),grab_counts=[s['count']for s in grab],object_pairs=object_pairs,
        case=a.case,producer=str(a.producer),original=str(a.original),recording=str(a.recording),
        original_report_sha256=sha(a.original/'report.json'),original_samples_sha256=sha(a.original/'samples.jsonl'),
        native_report_sha256=sha(a.producer/'report.json'),producer_offset=offset,verifier_sha256=sha(Path(__file__)),
        coordinate_precision='Equality after six-significant-digit serialization; no float-bit equivalence claim.',
        same_Present=False,pixels=False,whole_character_complete=False,callback_branch_closed=False,
        limits=['One natural original replay; polling samples are not every update.',
                'The generic forward+A grab was observed and missed in both versions. Special scripted grabs remain unverified.',
                'No actual DamageLostRaccoon callback firing in SpellA is claimed.'])
    if a.case=='grab-control':report['limits'][1]='Ordinary stance generic grab/throw positive control only; special scripted grabs remain unverified.'
    if a.case=='kasen-occult':report['limits'][1]='Kasen occult catch/forced damage positive control; original object internals and the protected SpellA interaction are not covered.'
    if a.case=='kasen-spellA':report['limits'][1]='Kasen occult projectile whiff/return under SpellA; projectile live/take snapshots match. Other special capture routes remain unverified.'
    if a.case=='nitori-capture':report['limits'][1]='One Nitori SpellB capture and delayed damage control; target stays in301/201 during the observed captured window. No protected SpellA landing or general retarget impossibility is proved.'
    write(a.output,report);print(json.dumps({k:report[k]for k in ['passed','state_pairs','event_pairs','armed_samples','grab_samples']}))
    return 0 if report['passed']else 1


if __name__=='__main__':raise SystemExit(main())
