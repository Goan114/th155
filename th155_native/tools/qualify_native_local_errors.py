"""Qualify the bounded local-error closeout; no extra game executions."""
import argparse,ctypes,hashlib,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_text())
def converted(raw,cp):
 fn=ctypes.windll.kernel32.MultiByteToWideChar;n=fn(cp,0,raw,len(raw),None,0);value=ctypes.create_unicode_buffer(n);fn(cp,0,raw,len(raw),value,n);return list(map(ord,value[:]))
def dialog_matches(d):
 title=bytes.fromhex('83478389815b');message=bytes.fromhex('89e6919c95db91b690e683668342838c834e8367838a82aa91b68ddd82b582dc82b982f18142');cp=d['ansi_code_page']
 return d['found']and d['acknowledged_OK']and d['title_utf16']==converted(title,cp)and any(c['text_utf16']==converted(message,cp)for c in d['children'])
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['savedata','replay','native','original','output']:p.add_argument('--'+name,type=lambda v:Path(v).resolve(),required=True)
 a=p.parse_args();s=load(a.savedata/'report.json');r=load(a.replay/'report.json');n=load(a.native/'report.json');o=load(a.original/'reference/report.json');plan=load(a.original/'plan.json');restored=load(a.original/'worker-restored.json');build=load(ROOT/'build/delivery/report.json')
 empty=hashlib.sha256(b'').hexdigest();sources={'savedata':ROOT/'src/native_replay_vm.cpp','screenshot':ROOT/'src/native_screenshot.h'}
 checks=dict(savedata_component=s['passed']and len(s['rows'])==11,replay_component=r['passed']and len(r['value']['original'])==4,native_cold_flow=n['passed'],original_cold_flow=o['passed']and o['returned_browser_or_title']and o['maxcount']==o['expected_replay_updates']==1046,
  empty_original_profiles=plan['empty_profiles']and all(h==empty for h in plan['fixture_sha256'].values()),
  same_fault_files=plan['invalid_replays']==n['invalid_files']==r['fixtures'],same_replay=plan['replay_sha256']==n['replay_sha256'],
  original_bad_headers=sorted(o['browser_entries'],key=lambda e:e['name'])==sorted([dict(name=k,header_loaded=False)for k in r['fixtures']]+[dict(name='phase1.rep',header_loaded=True)],key=lambda e:e['name']),
  both_dialog_messages=dialog_matches(n['dialog'])and dialog_matches(o['screenshot_recovery']['dialog']),
  original_screenshot_recovered=o['screenshot_recovery']['png_dimensions']==[1280,720]and o['screenshot_recovery']['preexisting_files_preserved']and o['screenshot_recovery']['directory_restored'],
  private_files_restored=restored['all_private_files_restored']and n['checks']['private_files_restored'],
  production_build=build['compiler']=='VS2015 Update3 190024210 x86'and build['executables']['th155-native.exe']==n['driver_sha256']and build['executables']['th155-input.exe']==s['driver_sha256']==r['driver_sha256'],
  source_pins=s['source_sha256']==r['source_sha256']==n['savedata_source_sha256']==sha(sources['savedata'])and n['screenshot_source_sha256']==sha(sources['screenshot']),
  no_original_injection=plan['rootless']and plan['network']=='none'and plan['process_writes']==plan['VM_calls']==0 and not plan['injection'])
 regressions={name:load(ROOT/'artifacts'/name/'report.json')['passed']for name in ['savedata-malformed-merge-regression','savedata-malformed-replay-regression']};checks['necessary_regressions']=all(regressions.values())
 before=load(ROOT/'artifacts/savedata-malformed-before/report.json');checks['original_mismatch_recorded']=before['checks']['original_contract']and not before['checks']['native_exact']
 paths=[ROOT/'artifacts/savedata-malformed-before/report.json',a.savedata/'report.json',a.replay/'report.json',a.native/'report.json',a.original/'reference/report.json',a.original/'plan.json',a.original/'worker-restored.json',ROOT/'build/delivery/report.json']
 for name in regressions:paths.append(ROOT/'artifacts'/name/'report.json')
 files=[p for d in [a.savedata,a.replay,a.native,a.original]for p in d.rglob('*')if p.is_file()]
 attempt_dirs=['savedata-malformed-probe','savedata-malformed-before','savedata-malformed-after','savedata-malformed-production','savedata-malformed-merge-regression','savedata-malformed-replay-regression','replay-malformed-closeout','local-error-flow-native','local-error-flow-native02','local-error-flow-native03','local-error-flow-native04','local-error-flow-original']
 attempt_files=[p for d in attempt_dirs for p in (ROOT/'artifacts'/d).rglob('*')if p.is_file()]
 report=dict(passed=all(checks.values()),completed=3 if all(checks.values())else 0,total=3,percentage=100 if all(checks.values())else 0,
  checklist=['Malformed savedata: original11-case reader/return/recovery pairing plus stock execution and empty-profile cold boot.','Short replay headers: original rejection with old-state preservation; stock rejection/recovery and natural browser metadata plus full valid replay return.','Screenshot directory removed after boot: real OS error, directory restoration and subsequent PNG save in both programs.'],checks=checks,
  fix='Native savedata now uses original zero-initialized0xfa000 decode buffer and ignored inflate status; accepts nonzero bool and initialized-null unknown tags. No replay/screenshot game changes.',
  verification=dict(interaction='Both cold programs pass menu navigation, replay and screenshot recovery.',state='Component values/returns and recorder preservation/recovery exact; natural replay reaches1046 updates in both programs.',same_Present=False,pixels=False,arbitrary_corruption=False),
  verifier_audit=dict(game_candidates=1,failed_game_candidates=0,findings=['Native stderr gate delivery could lag behind rendering; replaced log timing with owned file rendezvous.','Browser all includes malformed filenames; only metadata headers reject. Navigate to actual valid file.','Native modal exposed sole button id2; helper now filters owned PID and uses actual enabled button instead of assuming IDOK1.','Compare original A-string after each environment codepage conversion: native932 versus Wine1252.'],failed_attempts=['artifacts/local-error-flow-native','artifacts/local-error-flow-native02','artifacts/local-error-flow-native03']),
  necessary_regressions=regressions,compiler=build,artifacts={str(p.relative_to(ROOT)).replace('\\','/'):sha(p)for p in paths},source_sha256={k:sha(v)for k,v in sources.items()},
  footprint=dict(final_capture_files=len(files),final_capture_bytes=sum(p.stat().st_size for p in files),all_attempt_files=len(attempt_files),all_attempt_bytes=sum(p.stat().st_size for p in attempt_files),full_resource_trees_created=0,per_frame_images=False),
  user_scope='Miko third-card3/3 plus this local-error3/3 complete; stop per latest user instruction. Hardware deferred and removed Mamizou branch remain excluded.',qualifier_sha256=sha(Path(__file__)))
 a.output.write_bytes((json.dumps(report,indent=2)+'\n').encode('utf-8'));print(json.dumps(dict(passed=report['passed'],checks=checks,footprint=report['footprint'])));return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
