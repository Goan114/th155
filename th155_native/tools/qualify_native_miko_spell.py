"""Current third-card Miko mantle consumption in three normal-input cases.

Cold native/frozen GPU flow plus selected stable-polled original state fields.
No restored battle state, numeric overrides, complete-character or pixel claim.
"""
import argparse,hashlib,io,json,struct,zlib
from pathlib import Path
from actor_sprites import GameResources
from closure import Closure
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text('utf8'))

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 resources=GameResources(Path(r'D:\Touhou-project\Game\th155-1.21b'));csv=resources.read('data/spell/miko.csv')
 stream=io.BytesIO(zlib.decompress(csv[13:]));word=lambda:struct.unpack('<I',stream.read(4))[0]
 cards=[[stream.read(word())for _ in range(word())]for _ in range(word())]
 script=resources.read('data/actor/miko.nut');name,literals,ops=Closure(script).functions[294]
 source_checks=dict(current_card=cards[4][1]==b'1002'and cards[4][3]==b'Spell_D_Init'and cards[4][5]==b'1000',
  original_function=name==b'Spell_D_Init',two_actual_motions=ops[32][0]==4031 and ops[38][0]==4030,
  original_clears_time=literals[ops[57][0]]==b'styleTime'and ops[58][0]==0,
  original_clears_mantle=literals[ops[61][0]]==b'SetMantType'and ops[62][0]==-1)
 cases=[];proofs={};actor_fields=['life','x','y','motion'];resource_fields=['life','regain_life','mp','op','sp','sp_max','sp_max2','op_stop','spell_use_count','spell_active']
 for target,producer in [(0,'miko-spell-choice0-native'),(1,'miko-spell-choice1-pilot'),(2,'miko-spell-choice2-native')]:
  n=ROOT/'artifacts'/producer;g=ROOT/('artifacts/miko-spell-choice'+str(target)+'-gpu');r=ROOT/('artifacts/miko-spell-choice'+str(target)+'-original')
  native,gpu,original=read(n/'report.json'),read(g/'report.json'),read(r/'reference/report.json');plan,gp,rp=read(n/'plan.json'),read(g/'plan.json'),read(r/'plan.json')
  states=read(n/'states.json');battle=[s for s in states if s['scene']=='battle'and 0<s['count']<=gpu['recording']['frames'][0]and s['frame']<=gp['recording_save_frame']]
  bycount={s['count']:s for s in battle};assert len(bycount)==len(battle)
  samples=[json.loads(l)for l in(r/'reference/samples.jsonl').read_text().splitlines()];mismatches=[];paired=0;values=0;original_casts=[]
  expected_motion=4031 if target else 4030
  for row in samples:
   count=row['count'];expected=bycount.get(count)
   if expected is None:continue
   paired+=1
   for side,t in enumerate(row['teams']):
    native_actor=expected['teams'][side]
    for field in actor_fields:
     left,right=t[field],native_actor[field];same=format(left,'.6g')==format(right,'.6g')if field in ['x','y']else left==right;values+=1
     if not same:mismatches.append(dict(count=count,side=side,field=field,original=left,native=right))
    for field in resource_fields:
     left,right=t['team_resources'][field],native_actor[field];values+=1
     if left!=right:mismatches.append(dict(count=count,side=side,field='team.'+field,original=left,native=right))
   if row['teams'][1].get('miko')!=expected['miko']:mismatches.append(dict(count=count,side=1,field='miko',original=row['teams'][1].get('miko'),native=expected['miko']))
   if row['teams'][1]['motion']in[4030,4031]:original_casts.append(row)
  casts=[s for s in battle if s['teams'][1]['motion']in[4030,4031]];before=[s for s in battle if casts and s['count']<casts[0]['count']]
  checks=dict(native_flow=native['passed'],GPU_flow=gpu['passed'],frozen_states_events=gpu['checks']['frozen_states_exact']and gpu['checks']['frozen_events_exact'],
   actual_selected_card=gpu['recording']['metadata']['spell'][1]==2 and gpu['recording']['metadata']['master_name']==['mamizou','miko'],
   natural_meter=native['checks']['natural_meter_declaration'],
   native_variant=bool(casts)and all(s['teams'][1]['motion']==expected_motion for s in casts),
   native_clears_mantle=bool(casts)and all(s['miko']['style']==s['miko']['time']==0 for s in casts),
   requested_precondition=any(s['miko']['style']==target for s in before),
   original_variant=bool(original_casts)and all(s['teams'][1]['motion']==expected_motion for s in original_casts),
   original_clears_mantle=bool(original_casts)and all(s['teams'][1]['miko']['style']==s['teams'][1]['miko']['time']==0 for s in original_casts),
   selected_fields_equal=paired>0 and not mismatches,
   original_full_return=original['passed']and original['returned_browser_or_title']and original['maxcount']==gpu['recording']['frames'][0],
   original_reads_only=original['VM_calls']==original['process_writes']==0 and not original['injection'],
   actual_recording_bound=gpu['recording']['sha256']==sha(g/'recorded.rep')==rp['replay_sha256']==original['initial_files']['replay/phase1.rep'],
   original_tuple=all(original['initial_files'][f]==pin for f,pin in rp['original_files'].items()),
   profiles_match=plan['fixture_sha256']==gp['fixture_sha256']==rp['fixture_sha256']and all(original['initial_files'][f]==pin for f,pin in rp['fixture_sha256'].items()),
   source_observer_bound=original['observer_sha256']==rp['frozen_tools']['observe_retail_spellA_replay.py']==sha(r/'frozen-tools/observe_retail_spellA_replay.py'),
   private_files_restored=all(read(folder/'worker-restored.json')['all_private_files_restored']for folder in[n,g,r]),
   generation_bound=plan['manifest_sha256']==gp['manifest_sha256']==sha(ROOT/'build/prepared-resources/manifest.json')and plan['driver_sha256']==sha(ROOT/'bin/th155-input.exe')and gp['driver_sha256']==sha(ROOT/'bin/th155-native.exe'))
  cases.append(dict(target=target,passed=all(checks.values()),checks=checks,live_updates=native['frames'],recorded_updates=gpu['recording']['frames'][0],native_first_cast_count=casts[0]['count']if casts else None,
   original_matched_counts=paired,scalar_values_compared=values,original_cast_samples=len(original_casts),mismatch_count=len(mismatches),first_mismatches=mismatches[:8],rounds=sorted({s['round']for s in battle})))
  for folder in[n,g,r]:
   for filename in['plan.json','report.json','states.json','events.json','recorded.rep','reference/report.json','reference/samples.jsonl','worker-restored.json']:
    f=folder/filename
    if f.exists():proofs[str(f.relative_to(ROOT)).replace('\\','/')]=sha(f)
 report=dict(passed=all(source_checks.values())and all(c['passed']for c in cases),scope=__doc__,source_checks=source_checks,completed=sum(c['passed']for c in cases),total=3,cases=cases,
  source_pins=dict(spell_table=hashlib.sha256(csv).hexdigest(),miko_script=hashlib.sha256(script).hexdigest()),proofs=proofs,verifier_sha256=sha(Path(__file__)),production_game_code_changed=False,
  limits=['All SP and damage arise from normal inputs; no numeric overrides. The no-mantle case includes a natural round transition before casting.','Native production GPU matches frozen live states/events, not original pixels.','Original stable asynchronous polling checks captured counts only; actor x/y compared at six significant digits, as native Squirrel tostring telemetry is serialized. Other listed numeric values are compared directly, not claimed as all typed VM slots.','No same-Present, all-frame/all-field or full-character acceptance; third-card motion/consumption and cleanup only.'])
 a.output.write_bytes((json.dumps(report,indent=2)+'\n').encode());print(json.dumps(dict(passed=report['passed'],source_checks=source_checks,completed=report['completed'],total=3,cases=cases)));return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
