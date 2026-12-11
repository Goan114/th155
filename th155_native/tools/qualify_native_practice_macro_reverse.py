"""Qualify a physically recorded retail macro consumed unchanged by native UI."""
import argparse,hashlib,json,re
from pathlib import Path
from replay_info import read_tracks

def read(p):return json.loads(p.read_text('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['original','native','regression','output']:p.add_argument('--'+name,type=Path,required=True)
 a=p.parse_args();root=Path(__file__).resolve().parents[1]
 o=read(a.original/'reference/report.json');n=read(a.native/'report.json');r=read(a.regression/'report.json')
 macro=a.original/'reference/recorded.mcr';metadata,tracks=read_tracks(macro.read_bytes(),expected_version=0)
 assert len(tracks)==1;words=tracks[0];length=len(words);assert length>1 and words[-1]==16384
 version=read(root/'evidence/version.json')['files']
 assert all(o['inputs'][name]==version[name]['sha256']for name in ['th155.exe','th155.pak','th155b.pak'])
 assert o['observer_sha256']==sha(a.original/'frozen-tools/observe_retail_practice_macro.py')
 assert o['VM_calls']==o['process_writes']==0 and not o['injection']
 assert all(n['fixture_sha256'][name]==o['inputs'][name]for name in ['system.dat','score.dat'])
 assert n['driver_sha256']==r['driver_sha256']and n['base_manifest_sha256']==r['base_manifest_sha256']
 for folder,report in [(a.native,n),(a.regression,r)]:
  states={k:json.loads(v)for k,v in re.findall(r'^MACRO_POINT (\S+) (\{.*\})$',(folder/'stderr.txt').read_text('cp932',errors='replace'),re.M)}
  assert states==report['states']and read(folder/'worker-restoration.json')['restored']
 samples=[json.loads(l)for l in(a.original/'reference/samples.jsonl').read_text('utf8').splitlines()]
 wraps=sum(y['cursor']<x['cursor']for x,y in zip(samples,samples[1:]))
 playing=n['states']['playing'];looped=n['states']['play_looped'];stopped=n['states']['play_stopped']
 checks=dict(original_natural_record_save=o['passed']and o['recorded']and o['record_tail']['macro_state']==1 and o['record_tail']['length']+1==length,
  actual_movement_and_attack=any(v&2 for v in words)and any(v&16 for v in words),
  actual_original_file=o['generated_macro_sha256']==sha(macro)and o['macro_frames']==length and o['active_words']==sum(v!=0 for v in words),
  original_two_loops_and_stop=wraps==o['wraps']and wraps>=2 and o['stopped']['macro_state']==0 and o['file_unchanged'],
  native_normal_load_flow=n['passed']and all(n['coverage'].values())and not n['scene_or_device_replaced'],
  same_bytes_and_metadata=n['source_macro_sha256']==n['files'][0]['sha256']==sha(macro)==sha(a.native/'recorded.mcr')and n['files'][0]['metadata']==metadata,
  no_native_rerecord=not n['saves'],
  actual_device_consumption=all(s['macro_state']==2 and s['automatic']and s['native_device']and s['tracks'][0][1]==length and s['tracks'][0][2]==sum(v!=0 for v in words[:s['tracks'][0][0]])for s in [playing,looped]),
  native_two_end_cue_loops=looped['begin_plays']-playing['begin_plays']==2,
  native_stopped_at_menu=stopped['macro_state']==0 and stopped['menu'],
  existing_record_mode_regression=r['passed']and r['files'][0]['sha256']==read(root/'artifacts/practice-macro-current-shared/report.json')['files'][0]['sha256'],
  zero_resource_copies=n['full_resource_copies']==r['full_resource_copies']==0)
 proofs=[a.original/'plan.json',a.original/'reference/report.json',a.original/'reference/samples.jsonl',macro,
  a.native/'report.json',a.native/'worker-restoration.json',a.regression/'report.json',a.regression/'worker-restoration.json']
 result=dict(scope=__doc__,passed=all(checks.values()),checks=checks,completed=2*int(all(checks.values())),total=2,
  original_frames=length,active_words=sum(v!=0 for v in words),original_samples=len(samples),original_wraps=wraps,
  native_cursor_before=playing['tracks'][0],native_cursor_after_two_loops=looped['tracks'][0],
  proofs={str(p):sha(p)for p in proofs},verifier_sha256=sha(Path(__file__)),production_game_code_changed=False,
  same_Present=False,pixels=False,limits=['One selected Marisa/Reimu macro slot; other slots, malformed inputs, and arbitrary metadata remain separate.',
   'Input file, real cursor/counters and UI lifecycle are checked; original/native actor trajectories are not paired by this test.'])
 with a.output.open('x',encoding='utf8')as f:f.write(json.dumps(result,indent=2)+'\n')
 print(json.dumps({k:v for k,v in result.items()if k!='proofs'}));return 0 if result['passed']else 1

if __name__=='__main__':raise SystemExit(main())
