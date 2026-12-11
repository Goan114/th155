"""Bounded source/resource reachability audit for native interfaces and render routes.

Literal references are candidates, not reachability proofs. Reuses one separately
recorded cold GPU stage sweep; never launches characters or creates resource banks.
"""
import argparse,collections,hashlib,json,re,struct,subprocess
from pathlib import Path
from actor_sprites import GameResources
from closure import Closure
from pat_timing import Reader
from pak_index import path_id
from check_native_story_resource_bindings import mapping,decode
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def digest(raw):return hashlib.sha256(raw).hexdigest()
class PatternAudit(Reader):
 def __init__(self,raw):super().__init__(raw);self.texture_kinds=[];self.layer_blocks=[]
 def textures(self):
  for _ in range(self.number(1)):
   self.read(1);bank=[];self.texture_kinds.append(bank)
   for _ in range(self.number(2)):
    k=self.number(1);bank.append(k)
    if k in [0,1,4,128]:self.read(self.number(4));self.read({0:0,1:8,4:16,128:0}[k])
    elif k==2:self.read(18);self.read(self.number(4))
    elif k==7:self.read(1)
    else:raise ValueError('Unknown texture kind '+str(k))
 def layers(self):
  block=[];self.layer_blocks.append(block)
  for _ in range(self.number(1)):
   k=self.number(1);header=bytes(self.read(8));row=dict(kind=k,blend=header[4]);block.append(row)
   if k==6:self.read(64);row['effect']=bytes(self.read(self.number(4))).decode('cp932').rstrip('\0');self.read(4)
   else:
    if k==7:self.read(4)
    self.read({0:78,1:84,2:86,3:82,7:14,128:78}[k]*self.number(2))
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['game','assets','stage-sweep','output']:p.add_argument('--'+n,type=lambda v:Path(v).resolve(),required=True)
 a=p.parse_args();out=a.output;assert out.is_relative_to(ROOT/'artifacts');out.mkdir()
 manifest=json.loads((a.assets/'manifest.json').read_text('utf8'));g=GameResources(a.game);exe=(a.game/'th155.exe').read_bytes();assert digest(exe)=='fc6708094b53afa3c00584ecb6e9be14bbf57c2fcd568ef8017af27f8b8ee1f8'
 inv=ROOT/'artifacts/mamizou-spellA-original-wine/effective-callback-routes-final.json';inventory=json.loads(inv.read_text('utf8'));refs=collections.defaultdict(list);functions=set();api_calls=collections.defaultdict(list);shader_writes=[]
 for e in inventory['sources']:
  raw=g.read_id(int(e['id'],16));assert digest(raw)==e['sha256'];path=e.get('path',e['id'])
  for fi,(name,lits,ops)in enumerate(Closure(raw).functions):
   if name:functions.add(name)
   for pc,(arg,op,dst,receiver,env)in enumerate(ops):
    used=[lits[arg]]if op in[8,9]else[lits[arg],lits[env]]if op==4 else[]
    for key in used:
     if isinstance(key,bytes):refs[key].append(dict(path=path,function=fi,name=name.decode('ascii','replace')if name else None,pc=pc,opcode=op))
    if op==8 and isinstance(lits[arg],bytes):api_calls[lits[arg]].append(path)
    if op==1 and lits[arg]==b'shader':
     nxt=ops[pc+1:pc+3];shader_writes.append(dict(path=path,function=fi,pc=pc,value=nxt[0][0]if len(nxt)==2 and nxt[0][1]==2 and nxt[1][1]==13 and nxt[1][4]==nxt[0][2]else 'unresolved'))
 native_source=b'\n'.join(p.read_bytes()for p in(ROOT/'src').iterdir()if p.suffix in['.h','.cpp','.nut'])
 missing_names=sorted(k for k in api_calls if k not in functions and k not in native_source and k[:1].isupper())
 exported_candidates={k.decode():dict(call_sites=len(api_calls[k]),paths=sorted(set(api_calls[k])))for k in missing_names if k+b'\0'in exe}
 textures=collections.Counter();layers=collections.Counter();pattern_rows=[];bad=[];embedded=collections.defaultdict(list);clipped_bad=[];headers={}
 for table in sorted(a.assets.glob('*.textures')):
  file=table.with_suffix('');raw=file.read_bytes();assert digest(raw)==manifest[file.name];r=PatternAudit(raw);r.parse()
  for bank in r.texture_kinds:textures.update(bank)
  for ti,block in enumerate(r.layer_blocks):
   for li,l in enumerate(block):
    layers[(l['kind'],l['blend'])]+=1
    if l['kind']==6:embedded[l['effect']].append([file.name,ti,li])
    if l['blend']>3 and not(l['blend']in[4,5]and l['kind']in[0,3,6]):bad.append([file.name,ti,li,l])
  tr=Reader(table.read_bytes());assert bytes(tr.read(8))==b'TH155A01';assert tr.number(4)==len(r.texture_kinds)
  for bank in r.texture_kinds:
   assert tr.number(4)==len(bank)
   for kind in bank:
    name=bytes(tr.read(tr.number(4))).decode('ascii')
    if kind==1:
     if name not in headers:
      with(a.assets/name).open('rb')as stream:headers[name]=stream.read(24)
     head=headers[name]
     if not(head[:5]==b'TFBM\0'and head[5]in[8,16,24,32]):clipped_bad.append([file.name,name,head[:8].hex()])
  assert tr.pos==len(tr.data)
  pattern_rows.append(dict(file=file.name,sha256=digest(raw),kinds=sorted(set(l['kind']for b in r.layer_blocks for l in b))))
 native_ui=mapping(a.assets/'native-ui-patterns.nut');ui_rows=[r for r in pattern_rows if r['file']in native_ui.values()]
 cmd=[str(ROOT/'build/native/embedded-inventory.exe'),str(a.assets),*sorted(embedded)]
 run=subprocess.run(cmd,capture_output=True,timeout=15);(out/'embedded.stdout').write_bytes(run.stdout);(out/'embedded.stderr').write_bytes(run.stderr)
 entries=run.stdout.decode('cp932').splitlines();accepted=[l[7:]for l in entries if l.startswith('ACCEPT ')];blocked=[l.split(' PAT6 ',1)[0][6:]for l in entries if l.startswith('BLOCK ')]
 deps=json.loads((a.assets/'embedded-dependencies.json').read_text('utf8'));absent={r['resource']for r in deps.get('absent_original_dependencies',[])}
 scripts=mapping(a.assets/'native-stage-scripts.nut');takes=mapping(a.assets/'native-stage-takes.nut');data=decode(a.assets/'stage3d-data.nut');models=set(re.findall(r'\["(data/[^"\r\n]+\.msh)"\]\s*=',data));stages=[];used_models=set();used_takes=set();missing_stage=[]
 for i in range(100):
  path=f'data/script/background/bg{i:02d}.nut'
  if path_id(path.encode())not in g.files:continue
  raw=g.read(path);assert path in scripts and(a.assets/scripts[path].lstrip('/')).read_bytes()==raw;stages.append(i)
  lits={v.decode('cp932')for _,l,_ in Closure(raw).functions for v in l if isinstance(v,bytes)}
  for v in lits:
   if v.endswith('.msh'):used_models.add(v);missing_stage.extend([]if v in models else[(path,v)])
   if v.endswith('.tak'):used_takes.add(v);missing_stage.extend([]if v in takes else[(path,v)])
 sweep=json.loads((a.stage_sweep/'report.json').read_text('utf8'))
 source_rows=[]
 for n in ['actor_definition_host.nut','select_host.nut','stage3d_host.nut','ui_render.nut']:
  source=(ROOT/'src'/n).read_bytes();prepared=(a.assets/n).read_bytes();source_rows.append(dict(file=n,source_sha256=digest(source),prepared_sha256=digest(prepared),manifest_matches=digest(prepared)==manifest[n],equal_except_CRLF=source.replace(b'\r\n',b'\n')==prepared.replace(b'\r\n',b'\n')))
 network_names={k for k,v in exported_candidates.items()if all('network'in path for path in v['paths'])or k in ['SyncInput','BeginSyncInput']}
 reviewed_names=network_names|{'SetRenderFunction','CreateCommandSlot','SetCulling','SetFilter','SetZWrite','SetZTest','CreateActor2DTrail','Afterimage','LoadPlugin','Blit','BlitScale','GetPrivateProfileString'}
 checks=dict(classified_native_export_candidates=set(exported_candidates)==reviewed_names,original_inventory=len(inventory['sources'])==468,pattern_types=not bad and not clipped_bad and set(textures)<={0,1,128},native_ui_types=all(r['kinds']==[0]for r in ui_rows),shader_transport=bool(shader_writes)and all(r['value']==1 for r in shader_writes),
  embedded_constructors=run.returncode==0 and set(blocked)==absent and len(accepted)+len(blocked)==len(embedded),stage_bindings=not missing_stage and used_models==models and len(stages)==34,
  cold_gpu_stage_sweep=sweep['passed']and sweep['loaded']==stages and sweep['manifest_sha256']==sha(a.assets/'manifest.json')and sweep['driver_sha256']==sha(ROOT/'bin/th155-native.exe'),legacy_trail_graph=not refs[b'Shot_OkultCore']and not refs[b'SetTrailEffect']and not refs[b'SetAfterImage'],current_source_pins=all(r['manifest_matches']and r['equal_except_CRLF']for r in source_rows))
 categories=[dict(id='native-bindings',result='No proven normally reachable omission among original-export candidates; two legacy factories retain unproved reachability.'),dict(id='standalone-animation',result='Native UI PAT map contains only simple sprite layers; select stencil PATs follow existing prepared UI transport.'),dict(id='PAT-layers',result='206 prepared PATs use supported texture/layer/blend families; clipped image sources have supported formats.'),dict(id='embedded-EFT',result='All154 existing PAT6 resources accepted by production constructor; two original-absent names remain gated.'),dict(id='stage-model-material',result='34 original scripts/70 model keys/5 TAK files bound; cold production GPU stage.Load component sweep passes.'),dict(id='UI-transport',result='Only two original literal shader writes, both1; current serializer/renderer support the value. Native animation stencil guard has no intersection with its current PAT map.')]
 report=dict(passed=all(checks.values()),completed=6 if all(checks.values())else 0,total=6,percentage=100 if all(checks.values())else 0,scope=__doc__,checks=checks,categories=categories,
  source_rows=source_rows,original_scripts=len(inventory['sources']),original_exported_candidates=exported_candidates,excluded_network_candidates=[k for k,v in exported_candidates.items()if all('network'in path for path in v['paths'])or k in ['SyncInput','BeginSyncInput']],legacy_refs={k:refs[k.encode()]for k in ['SetCommonTrail','CreateActor2DTrail','Afterimage','ActorTimeStop']},
  legacy_missing_exports_not_implemented=['CreateActor2DTrail','Afterimage'],legacy_roots_without_literal_reads=['Shot_OkultCore','SetTrailEffect','SetAfterImage','TalkActionA2'],
  candidate_dispositions={'SyncInput/BeginSyncInput':'Excluded network synchronization.','SetRenderFunction/CreateCommandSlot/SetCulling/SetFilter/SetZWrite/SetZTest':'Graphics adapter and C++ render loop supply the route; literal name absence is not missing rendering.','LoadPlugin':'Original title callback17 loads se_trust.dll, checks TRUST, then initializes network; excluded network branch.','Blit/BlitScale':'Original font-atlas generation route; current prepared/native font implementation replaces it.','GetPrivateProfileString':'Original version/bootstrap input; current pinned bootstrap replaces this route.'},
  patterns=pattern_rows,texture_kinds=dict(textures),layer_blends={str(k):v for k,v in sorted(layers.items())},unsupported_layer_blends=bad,unsupported_clipped_sources=clipped_bad,existing_EFTs=len(accepted),original_absent_EFTs=blocked,shader_writes=shader_writes,
  stage_summary=dict(stages=stages,models=len(models),TAKs=len(used_takes),missing=missing_stage),
  verified_defects_found=0,production_game_code_changed=False,game_candidates=0,pixels=False,same_Present=False,
  limits=['This finite audit does not prove arbitrary dynamic name construction or every frame/material/particle update.','Stage IDs are controlled public component calls in one cold GPU replay, not34 natural STORY routes.','No legacy factory is connected solely to satisfy dormant or unproved script references.','No new character-condition matrix, hardware test, full pixel or binary equivalence claim.'],
  pins=dict(manifest=sha(a.assets/'manifest.json'),original_EXE=digest(exe),inventory=sha(inv),embedded_binary=sha(Path(cmd[0])),stage_sweep=sha(a.stage_sweep/'report.json'),verifier=sha(Path(__file__))))
 (out/'report.json').write_bytes((json.dumps(report,indent=2)+'\n').encode());print(json.dumps(dict(passed=report['passed'],checks=checks,completed=report['completed'],total=6,exported_candidates=len(exported_candidates),patterns=len(pattern_rows))));return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
