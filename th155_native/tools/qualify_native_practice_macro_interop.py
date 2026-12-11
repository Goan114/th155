"""Qualify one current native macro recording loaded/looped/stopped by retail."""
import argparse,hashlib,json,re
from pathlib import Path
from replay_info import read_tracks

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text('utf8'))

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['native','preservation','original','output']:p.add_argument('--'+name,type=Path,required=True)
 a=p.parse_args();n=read(a.native/'report.json');u=read(a.preservation/'report.json');o=read(a.original/'reference/report.json')
 root=Path(__file__).resolve().parents[1];version=read(root/'evidence/version.json')['files']
 for folder,r in [(a.native,n),(a.preservation,u)]:
  assert r['passed']and r['full_resource_copies']==0 and not r['scene_or_device_replaced']
  raw=(folder/'stderr.txt').read_text('cp932',errors='replace')
  states={k:json.loads(v)for k,v in re.findall(r'^MACRO_POINT (\S+) (\{.*\})$',raw,re.M)}
  assert states==r['states']
  assert read(folder/'worker-restoration.json')['restored']
 assert n['driver_sha256']==u['driver_sha256']and n['base_manifest_sha256']==u['base_manifest_sha256']
 macro=a.native/'recorded.mcr';metadata,tracks=read_tracks(macro.read_bytes(),expected_version=0)
 assert len(tracks)==1 and len(tracks[0])==211 and tracks[0][-1]==16384
 assert n['files'][0]['sha256']==u['files'][0]['sha256']==sha(macro)==sha(a.preservation/'recorded.mcr')
 assert o['passed']and o['VM_calls']==o['process_writes']==0 and not o['injection']
 assert all(o['inputs'][name]==version[name]['sha256']for name in ['th155.exe','th155.pak','th155b.pak'])
 assert all(o['inputs'][name]==n['fixture_sha256'][name]for name in ['system.dat','score.dat'])
 assert o['inputs']['macro/marisa_reimu_1.mcr']==sha(macro)and o['file_unchanged']
 assert o['observer_sha256']==sha(a.original/'frozen-tools/observe_retail_practice_macro.py')
 samples=[json.loads(l)for l in(a.original/'reference/samples.jsonl').read_text('utf8').splitlines()]
 wraps=sum(after['cursor']<before['cursor']for before,after in zip(samples,samples[1:]))
 checks=dict(native_record_save_play_loop_stop=all(n['coverage'].values()),
  actual_track_and_end_cue=True,existing_macro_preserved=read(a.preservation/'worker-restoration.json')['previous_macro_sha256']==sha(a.preservation/'previous-worker.mcr'),
  original_natural_practice=o['natural_practice_entered']and o['characters'][1]==dict(master_name='marisa',slave_name='reimu'),
  original_loaded_real_track=len(samples)>=250 and all(r['macro_state']==2 and r['length']==211 for r in samples),
  original_two_actual_cursor_wraps=wraps==o['wraps']and wraps>=2,
  original_pause_stop=o['stopped']['scene']=='practice'and o['stopped']['macro_state']==0,
  original_file_unchanged=o['file_unchanged'])
 proofs=[a.native/'report.json',a.native/'recorded.mcr',a.native/'worker-restoration.json',a.preservation/'report.json',
  a.preservation/'worker-restoration.json',a.original/'plan.json',a.original/'reference/report.json',a.original/'reference/samples.jsonl']
 result=dict(scope=__doc__,passed=all(checks.values()),checks=checks,completed=int(all(checks.values()))*2,total=2,
  macro_frames=211,active_words=sum(v!=0 for v in tracks[0]),original_samples=len(samples),original_wraps=wraps,
  proofs={str(p):sha(p)for p in proofs},verifier_sha256=sha(Path(__file__)),production_game_code_changed=False,
  same_Present=False,pixels=False,limits=['One Marisa/Reimu macro slot with normal end cue; not all nine slots or every malformed file.',
   'Original loading/cursor loops/stop and native physical record/play are accepted; actor trajectories and all device combinations are not paired.'])
 with a.output.open('x',encoding='utf8')as f:f.write(json.dumps(result,indent=2)+'\n')
 print(json.dumps({k:v for k,v in result.items()if k!='proofs'}));return 0 if result['passed']else 1

if __name__=='__main__':raise SystemExit(main())
