"""Pair Koishi's armed front queue across ordinary tag-out, bench and return."""
import argparse,csv,hashlib,json,struct
from pathlib import Path
from actor_sprites import GameResources
from closure import Closure
from native_koishi_replay_trace import FIELDS

def read(p):return json.loads(p.read_text('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def f32(a,b):return struct.pack('<f',float(a))==struct.pack('<f',float(b))

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['game','assets','native','gpu','control','original','replay','output']:p.add_argument('--'+name,type=Path,required=True)
 p.add_argument('--air',action='store_true',help='Require air registration/tag-out and ground callback after returning, rather than the ground expiry witness.')
 p.add_argument('--air-auto',action='store_true',help='With --air, require the post-return callback to execute while airborne instead of on the ground.')
 a=p.parse_args();n=read(a.native/'report.json');g=read(a.gpu/'report.json');u=read(a.control/'report.json');o=read(a.original/'reference/report.json')
 assert not a.air_auto or a.air,'--air-auto requires --air'
 root=Path(__file__).resolve().parents[1];version=read(root/'evidence/version.json')['files']
 assert all(r['passed']for r in [n,g,u,o])and o['returned_browser_or_title']
 assert all(o['initial_files'][name]==version[name]['sha256']for name in ['th155.exe','th155.pak','th155b.pak'])
 assert o['VM_calls']==o['process_writes']==0 and not o['injection']and o['replay_file_unchanged']
 assert n['base_manifest_sha256']==g['base_manifest_sha256']==u['base_manifest_sha256']==sha(a.assets/'manifest.json')
 assert n['driver_sha256']==u['driver_sha256']
 assert n['replay_sha256']==g['replay_sha256']==u['replay_sha256']==o['initial_files']['replay/phase1.rep']==sha(a.replay)
 assert o['observer_sha256']==sha(a.original/'frozen-tools/observe_retail_spellA_replay.py')
 assert o['maxcount']==o['expected_replay_updates']==n['track_frames'][0]
 assert n['metadata']['master_name']==['marisa','koishi']and n['metadata']['slave_name']==['reimu','reimu']
 for f in ['behavior.txt','teams.txt','koishi.tsv']:assert(a.native/f).read_bytes()==(a.gpu/f).read_bytes(),f
 for f in ['behavior.txt','teams.txt']:assert(a.native/f).read_bytes()==(a.control/f).read_bytes(),f
 for folder in [a.native,a.gpu,a.control]:
  profile=read(folder/'workspace.json')['private_profile_sha256']
  assert all(profile[name]==o['initial_files'][name]for name in ['system.dat','score.dat'])
 for folder,r in [(a.native,n),(a.gpu,g)]:assert r['koishi_helper_sha256']==sha(folder/'koishi-helper.py')
 actors={}
 for line in(a.native/'behavior.txt').read_text('ascii').splitlines():
  r=line.split();key=tuple(map(int,[r[1],r[4],r[5]]));assert key not in actors
  actors[key]=dict(life=int(r[6]),x=float(r[7]),y=float(r[8]),motion=int(r[12]),take=int(r[13]))
 queues={int(r['count']):r for r in csv.DictReader((a.native/'koishi.tsv').open(),delimiter='\t')}
 bench=[k for k,r in queues.items()if r['current_role']=='1'];assert bench==list(range(min(bench),max(bench)+1))
 start,end=min(bench),max(bench);returned=end+1
 expired=next(k for k in sorted(queues)if k>returned and queues[k-1]['autoAttack0']=='1'and queues[k]['autoAttack0']=='0')
 fields=[f'{name}{i}'for name in FIELDS for i in range(3)]
 signature=lambda k:tuple(queues[k][name]for name in fields)
 frozen=all(signature(k)==signature(start)for k in bench)
 samples=[json.loads(l)for l in(a.original/'reference/samples.jsonl').read_text('utf8').splitlines()]
 differences=[];actor_pairs=queue_pairs=word_pairs=initial_actor_samples=0;seen=set()
 for r in samples:
  k=r['count']
  for side,t in enumerate(r['teams']):
   key=(k,side,0 if t['role']=='master'else 1)
   # The existing production behavior trace begins after cursor1. Count0
   # is before any replay update; queue telemetry still covers it below.
   if k==0 and key not in actors:initial_actor_samples+=1;continue
   expected=actors[key];actor_pairs+=1
   for name,v in expected.items():
    if not(f32(t[name],v)if name in ['x','y']else t[name]==v):differences.append(dict(count=k,side=side,field=name,original=t[name],native=v))
   if 'koishi'not in t:continue
   q=t['koishi'];v=queues[k];queue_pairs+=1;seen.add(k)
   expected=dict(motion=int(v['motion']),take=int(v['take']),current_role='master'if v['current_role']=='0'else'slave')
   for name,val in expected.items():
    if q[name]!=val:differences.append(dict(count=k,field=name,original=q[name],native=val))
   for name in FIELDS:
    actual=q[name];assert len(actual)==3
    val=[bool(int(v[f'{name}{i}']))if name=='autoAttack'else int(v[f'{name}{i}'])for i in range(3)]
    word_pairs+=3
    if actual!=val:differences.append(dict(count=k,field=name,original=actual,native=val))
 critical={start-1,start,start+1,returned-1,returned,returned+1,expired-1,expired,expired+1}
 missing_critical=sorted(critical-seen);missing_bench=sorted(set(bench)-seen)
 resource=GameResources(a.game);manifest=read(a.assets/'manifest.json');sources={}
 for name in ['data/actor/koishi_init.nut','data/actor/koishi_base.nut']+(['data/actor/koishi.nut']if a.air else[]):
  raw=resource.read(name);digest=hashlib.sha256(raw).hexdigest();prepared=[f for f,h in manifest.items()if h==digest]
  assert prepared and all((a.assets/f).read_bytes()==raw for f in prepared);sources[name]=dict(sha256=digest,prepared=prepared)
 init=Closure(resource.read('data/actor/koishi_init.nut'))
 assert init.functions[3][1]==[]and all(op[1]in [0,23]for op in init.functions[3][2])
 checks=dict(full_original_flow=True,native_GPU_equal=True,unobserved_control_equal=True,
  actual_armed_bench=queues[start]['attackType0']=='6'and queues[start]['autoAttack0']=='1',
  whole_bench_queue_frozen=frozen and len(bench)>=300,return_retains_queue=signature(returned)==signature(start),
  actual_post_return_resume=int(queues[returned+1]['preAutoCount0'])<int(queues[returned]['preAutoCount0']),
  later_expiry_executes=queues[expired]['autoAttackTimes0']=='1'and queues[expired]['attackType0']=='0',
  substantial_pairs=actor_pairs>=2800 and queue_pairs>=1400,whole_bench_sampled=not missing_bench,
  exact_critical_boundaries=not missing_critical,no_differences=not differences)
 branch='ground front queue, ordinary ground tag, later expiry'
 if a.air:
  armed=next(k for k in sorted(queues)if queues[k]['autoAttack0']=='1')
  # Check actual air motion/coordinates and the incoming partner's air-change
  # take. An earlier input-only scout had landed before its tag and is not
  # accepted as an air tag merely because it previously registered in the air.
  checks.update(air_registration=queues[armed]['motion']=='1234'and actors[(armed,1,0)]['y']<360,
   actual_air_tag=actors[(start-1,1,0)]['y']<360 and actors[(start,1,1)]['motion']==3942,
   exact_air_registration=armed in seen and armed-1 in seen,
   ground_callback_after_return=queues[expired]['motion']=='1230'and int(queues[expired-1]['autoCount0'])>0)
  checks['later_ground_auto_executes']=checks.pop('later_expiry_executes')
  koishi=Closure(resource.read('data/actor/koishi.nut'))
  assert koishi.functions[276][0]==b'Atk_HighFront_Air_SetB'
  assert koishi.functions[278][1]==[b'centerStop',b'Atk_HighFrontAuto_Init',b'Atk_HighFrontAuto_Air_Init']
  branch='air front queue, actual air tag, frozen bench, ground callback after return'
  if a.air_auto:
   del checks['ground_callback_after_return']
   checks['air_callback_after_return']=queues[expired]['motion']=='1231'and actors[(expired,1,0)]['y']<360 and int(queues[expired-1]['autoCount0'])>0
   checks['later_air_auto_executes']=checks.pop('later_ground_auto_executes')
   ready=next((k for k in sorted(queues)if k>returned and queues[k]['autoAttack0']=='1'and queues[k]['preAutoCount0']=='0'),None)
   checks['waits_for_air_target_range']=ready is not None and ready<expired and all(queues[k]['autoAttack0']=='1'and queues[k]['preAutoCount0']=='0'for k in range(ready,expired))
   checks['whole_range_wait_sampled']=ready is not None and not(set(range(ready,expired+1))-seen)
   branch='air front queue, actual air tag, frozen bench, air callback after return'
 result=dict(scope=__doc__,passed=all(checks.values()),checks=checks,completed=2*int(all(checks.values())),total=2,
  branch=branch,
  actor_pairs=actor_pairs,queue_pairs=queue_pairs,array_values_paired=word_pairs,bench_interval=[start,end],bench_updates=len(bench),
  unpaired_preupdate_actor_samples=initial_actor_samples,
  frozen_timer_values=[int(queues[start]['autoCount0']),int(queues[start]['preAutoCount0'])],returned=returned,
  expired=expired if not a.air else None,triggered=expired if a.air else None,
  range_ready=ready if a.air_auto else None,range_wait_updates=expired-ready if a.air_auto and ready is not None else None,
  missing_critical_counts=missing_critical,missing_bench_counts=missing_bench,differences=differences,original_polling_errors=o['polling_errors'],
  unsampled_replay_counts=sorted(set(range(1,n['track_frames'][0]+1))-seen),
  original_report_sha256=sha(a.original/'reference/report.json'),original_samples_sha256=sha(a.original/'reference/samples.jsonl'),
  replay_sha256=sha(a.replay),sources=sources,verifier_sha256=sha(Path(__file__)),production_game_code_changed=False,
  same_Present=False,pixels=False,whole_character_complete=False,
  limits=[('Selected slot0 air front-type6, ordinary air B3 tag and air callback after return; offensive possession and other queues remain separate.'if a.air_auto else'Selected slot0 air front-type6, ordinary air B3 tag and ground callback after return; offensive possession and auto-attack while still airborne remain separate.'if a.air else'Selected slot0 ground front-type6 and ordinary B3 tag only; other queues, offensive possession and air cases remain separate.'),
   'autoAttack entries are compared by presence, not opaque closure identity. No full projectile or destructor claim.'])
 with a.output.open('x',encoding='utf8')as f:f.write(json.dumps(result,indent=2)+'\n')
 print(json.dumps({k:v for k,v in result.items()if k not in ['differences','sources']}));return 0 if result['passed']else 1

if __name__=='__main__':raise SystemExit(main())
