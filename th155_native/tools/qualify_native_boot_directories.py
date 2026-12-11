"""Pair original/native startup directory dialogs, exits and positive startup."""
import argparse,ast,hashlib,json,re,struct
from pathlib import Path
from actor_sprites import GameResources
from closure import Closure

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text('utf8'))
def pe_bytes(data,address,count):
 pe=struct.unpack_from('<I',data,60)[0];opt=pe+24;image=struct.unpack_from('<I',data,opt+28)[0]
 section=opt+struct.unpack_from('<H',data,pe+20)[0]
 for i in range(struct.unpack_from('<H',data,pe+6)[0]):
  size,va,raw,offset=struct.unpack_from('<IIII',data,section+40*i+8)
  if va<=address-image<va+min(size,raw):
   start=offset+address-image-va;return data[start:start+count]
 raise ValueError(hex(address))

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['game','original','native','positive','snapshot','output']:p.add_argument('--'+name,type=Path,required=True)
 a=p.parse_args();root=Path(__file__).resolve().parents[1];version=read(root/'evidence/version.json')['files']
 assert all(sha(a.game/n)==version[n]['sha256']for n in ['th155.exe','th155.pak','th155b.pak'])
 resources=GameResources(a.game);base=Closure(resources.read('data/script/base.nut'));function=base.functions[1]
 assert function[0]==b'CheckDirectoryExisted';message=function[1][5]
 header=(root/'src/native_boot_directories.h').read_text('utf8')
 expression=re.search(r'error_message\(\)\{return (.*?);\}',header).group(1)
 assert b''.join(ast.literal_eval('b'+s)for s in re.findall(r'"[^"\n]*"',expression))==message
 dll=resources.read('data/plugin/se_libact.dll')
 assert pe_bytes(dll,0x101a5af4,1)==b'\0'
 assert pe_bytes(dll,0x10018dec,17)==bytes.fromhex('6a0068f45a1a10ff75f857ff1560821510')
 original=read(a.original/'reference/report.json');before=read(a.original/'before/report.json');native=read(a.native/'current/report.json')
 positive=read(a.positive/'report.json');snapshot=read(a.snapshot/'report.json');build=read(a.native/'build-report.json')
 driver=sha(root/'bin/th155-native.exe')
 assert driver==build['executables']['th155-native.exe']==positive['driver_sha256']==snapshot['driver_sha256']
 assert build['compiler']=='VS2015 Update3 190024210 x86'
 assert build['floating_point']=='strict; btGjkEpa2 only fast'
 def normalize(row):
  d=row['dialog'];assert d['found']and d['ansi_code_page']==1252 and d['acknowledged_OK']
  text=[]
  for byte in message:
   try:text.append(ord(bytes([byte]).decode('cp1252')))
   except UnicodeDecodeError:text.append(byte)
  assert d['title_utf16']==[]
  children=d['children'];assert [c['id']for c in children]==[1088,1,65535]
  assert children[0]['text_utf16']==[]and children[1]['text_utf16']==[79,75]and children[2]['text_utf16']==text
  assert row['exit_code']==0 and row['query_exit']==0 and row['fixture_unmodified']
  return dict(case=row['case'],title=d['title_utf16'],children=children,exit_code=row['exit_code'])
 assert [r['case']for r in original['rows']]==[r['case']for r in native['rows']]==['ss','replay','macro']
 pairs=[]
 for o,n in zip(original['rows'],native['rows']):
  assert o['program_sha256']==version['th155.exe']['sha256']and n['program_sha256']==driver
  assert normalize(o)==normalize(n)
  for folder,kind in [(a.original/'reference','original'),(a.native/'current','native')]:
   case=folder/o['case'];assert read(case/'restored.json')['restored_directory']
   assert read(case/'dialog.stdout')==(o if kind=='original'else n)['dialog']
  pairs.append(dict(case=o['case'],message_title_controls_equal=True,exit_code=0,fixtures_preserved_and_restored=True))
 old=before['rows'][0];assert old['case']=='ss'and old['exit_code']==3 and not old['dialog']['found']
 assert old['program_sha256']==sha(a.original/'before-native.exe')
 assert b'Cannot create ss directory'in(a.original/'before/ss/game.stderr').read_bytes()
 assert all(r['game_VM_calls']==r['game_memory_writes']==0 and not r['injection']for r in [original,native])
 assert positive['passed']and positive['created']==dict(ss=True,replay=True,macro=True)and positive['graphics']['updates']==1
 assert snapshot['passed']and snapshot['PNG_matches_same_native_frame']and snapshot['seed_files_preserved']
 assert positive['manifest_sha256']==snapshot['manifest_sha256']==sha(root/'build/prepared-resources/manifest.json')
 files=[a.original/'reference/report.json',a.original/'before/report.json',a.native/'current/report.json',a.native/'build-report.json',a.positive/'report.json',a.snapshot/'report.json']
 for folder in [a.original,a.native]:
  files += [folder/'plan.json',folder/'run.sh',folder/'frozen-tools/observe_boot_directory_errors.py',folder/'dialog-query.exe']
 report=dict(scope=__doc__,passed=True,completed=2,total=2,percent=100,pairs=pairs,
  before=dict(exit_code=3,modal=False,stderr='Cannot create ss directory'),current_driver_sha256=driver,
  compiler=build['compiler'],floating_point=build['floating_point'],message_cp932=message.hex(),
  static_original=dict(base_script_sha256=hashlib.sha256(resources.read('data/script/base.nut')).hexdigest(),libact_sha256=hashlib.sha256(dll).hexdigest(),MessageBox_call=hex(0x10018dec),caption='',type='MB_OK'),
  positive_directories=positive['created'],screenshot_regression=True,
  layers=dict(interaction='Three real OS modals acknowledged; same message/title/controls and normal exit.',state='Win32 directory attributes, file preservation, exit codes; no VM mutation.',same_Present='Not applicable to these OS modals; no game Present pairing claimed.',pixels='Not compared.'),
  verifier_audit=['Initial timeout buffered away helper output; current helper output is streamed to evidence files.',
   'A nonempty window-title search cannot exclude an empty-caption original dialog; matching uses Win32 dialog class.',
   'Intermediate audit failed after collecting a real modal because xwininfo was absent; current diagnostics use installed xdotool.',
   'Initial timeout cause is not fully established; successful original and current observations are the acceptance evidence.'],
  limits=['Three same-name file conflicts, missing-all creation and existing directory screenshot regression; not every filesystem ACL/share failure.',
   'Dialogs were compared under the same isolated Wine ACP1252; native Windows locale-specific OS layout and pixels are not qualified.',
   'Screenshot full-number-space and screenshot-directory-deleted-after-start modal UI remain separate from startup errors.'],
  proofs={str(f):sha(f)for f in files},source_sha256={str(root/f):sha(root/f)for f in ['src/native_boot_directories.h','src/native_window.cpp','src/native_screenshot.h','tests/native_dialog_query.cpp']},verifier_sha256=sha(Path(__file__)))
 with a.output.open('x',encoding='utf8')as f:f.write(json.dumps(report,indent=2)+'\n')
 print(json.dumps({k:report[k]for k in ['passed','completed','total','percent','current_driver_sha256']}))

if __name__=='__main__':main()
