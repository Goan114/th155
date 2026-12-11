"""Bind retail Print Screen observations, current PNG content and regression."""
import argparse,ast,hashlib,json,re
from pathlib import Path
from PIL import Image

def read(p):return json.loads(p.read_text('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['game','native','original','component','regression','output']:p.add_argument('--'+name,type=Path,required=True)
 a=p.parse_args();root=Path(__file__).resolve().parents[1];n=read(a.native/'report.json');o=read(a.original/'reference/report.json');c=read(a.component/'oracle.stdout');r=read(a.regression/'report.json')
 version=read(root/'evidence/version.json')['files']
 assert all(o['initial_files'][name]==version[name]['sha256']for name in ['th155.exe','th155.pak','th155b.pak'])
 assert o['VM_calls']==o['process_writes']==0 and not o['injection']
 assert o['observer_sha256']==sha(a.original/'frozen-tools/observe_retail_screenshot.py')
 assert n['driver_sha256']==r['driver_sha256']==sha(root/'bin/th155-native.exe')
 images=[]
 for name in ['00002.png','00004.png']:
  native=a.native/name;original=a.original/'reference'/name;ni=Image.open(native);oi=Image.open(original);ni.load();oi.load()
  assert ni.size==oi.size==(1280,720)and ni.mode==oi.mode=='RGB'
  images.append(dict(name=name,native_sha256=sha(native),original_sha256=sha(original),size=list(ni.size),mode=ni.mode))
 raw=a.native/'final.rgba';assert sha(raw)==n['raw_capture_sha256']
 same_frame=Image.frombytes('RGBA',(1280,720),raw.read_bytes()).convert('RGB').tobytes()==Image.open(a.native/'00004.png').tobytes()
 baseline=root/'artifacts/koishi-partner-gpu'
 regression=all((baseline/name).read_bytes()==(a.regression/name).read_bytes()for name in ['behavior.txt','teams.txt','koishi.tsv'])
 header=(root/'src/native_screenshot.h').read_text('utf8');exe=(a.game/'th155.exe').read_bytes();messages={}
 assert sha(a.game/'th155.exe')==version['th155.exe']['sha256']
 for name,addr in [('title',0x7e2aa0),('no_directory_message',0x7e2aa8),('full_message',0x7e2adc)]:
  body=re.search(r'static const char\* '+name+r'\(\)\{return (.*?);\}',header).group(1)
  value=b''.join(ast.literal_eval('b'+s)for s in re.findall(r'"[^"\n]*"',body));off=addr-0x7e2ad0+0x3e12d0
  assert value==exe[off:exe.find(b'\0',off)],name;messages[name]=value.hex()
 checks=dict(original_two_key_presses=o['passed']and len(o['actions'])==2 and all(row['held_counter']>1 for row in o['actions']),
  original_seed_files_preserved=o['seed_files_preserved'],native_key_hold_and_gap=n['passed']and n['long_hold_updates']==21,
  native_seed_files_preserved=n['seed_files_preserved'],same_RGB_PNG_geometry=True,same_native_frame_pixels=same_frame,
  path_component=c['passed']and c['full_attribute_calls']==100000 and c['missing_directory']and c['not_directory'],
  original_message_bytes=True,gameplay_regression=r['passed']and regression)
 proofs=[a.native/'report.json',raw,a.original/'plan.json',a.original/'reference/report.json',a.component/'oracle.stdout',a.regression/'report.json']
 result=dict(scope=__doc__,passed=all(checks.values()),checks=checks,completed=2*int(all(checks.values())),total=2,images=images,error_messages_cp932=messages,
  proofs={str(p):sha(p)for p in proofs},verifier_sha256=sha(Path(__file__)),original_pixels_compared=False,
  limits=['Original/current PNG size and color model are matched; same-native-frame pixel identity does not claim original scene pixel alignment.',
   'Real Print key is exercised in isolated original Wine; current native test injects raw keyboard frames through its production loop.',
   'Missing/full directory selectors are component-tested and message bytes matched; native modal error UI and original bootstrap failure dialog remain unverified.'])
 with a.output.open('x',encoding='utf8')as f:f.write(json.dumps(result,indent=2)+'\n')
 print(json.dumps({k:v for k,v in result.items()if k not in ['images','proofs','error_messages_cp932']}));return 0 if result['passed']else 1

if __name__=='__main__':raise SystemExit(main())
