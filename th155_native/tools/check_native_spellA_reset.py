"""Exercise the actual armed SpellA handler through public GetDamageReset.

The spell is entered using preserved physical input. The reset itself is an
explicit diagnostic call, not a naturally landed attack or retail process run.
No production script or normal combat numbers are modified.
"""
import argparse,hashlib,json,shutil,struct,subprocess
from pathlib import Path
from native_practice_support import JSON_SERIALIZER
from native_replay_workspace import Lease
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
PROBE=r'''
local advance=AdvanceLocalBattle,frame=0,episode=false,fired=false,log=print;
local serialize=FontRenderPacket;::FontRenderPacket=function(){return DRAW_PACKET && frame%120==0?serialize():"[]";};
local children=function(){local values=[];foreach(v in NativeActorHost.LiveActors())if(v.motion==5996)values.append(v.serial);return values;};
local snapshot=function(p){return {stock=p.raccoon,revive=p.revive,motion=p.motion,take=p.keyTake,
 handler=p.event_getAttack==p.DamageLostRaccoon,has_handler=p.event_getAttack!=null,life=p.team.life,
 hurt=NativeActorHost.Snapshot(p).hurt_shapes,children=children()};};
::AdvanceLocalBattle=function(l,r,f){Now+=16;++frame;local packet=advance(l,r,f);
 local top=loop.GetCurrentScene();
 if(top==vs && battle.team[0].master_name=="mamizou"){
  local p=battle.team[0].master,active=p.motion==4000;
  if(CANCEL_PROBE && active)log("SPELLA_CANCEL "+json({frame=frame,take=p.keyTake,handler=p.event_getAttack==p.DamageLostRaccoon,
   cancelLV=p.cancelLV,flagState=p.flagState,hitResult=p.hitResult,attack=p.IsAttack(),
   cancel200=p.Cancel_Check(200),sp=p.team.sp,sp_max2=p.team.sp_max2,used=p.team.spell_use_count,cancel100=p.Cancel_Check(100),cancel60=p.Cancel_Check(60),cancel9=p.Cancel_Check(9),op=p.team.op})+"\n");
  if(active && !episode)fired=false;episode=active;
  if(active && !fired && p.event_getAttack==p.DamageLostRaccoon){
   fired=true;local before=snapshot(p);
   if(DO_RESET)p.GetDamageReset();local after=snapshot(p);
   if(DO_RESET)p.GetDamageReset();local twice=snapshot(p);
   log("SPELLA_RESET "+json({frame=frame,before=before,after=after,twice=twice,
     public_reset_binding=p.GetDamageReset.getinfos().name=="GetDamageReset"})+"\n");
  }
 }else episode=false;
 if(frame==FRAME_COUNT)log("SPELLA_RESET_END "+json({frame=frame,title=top==menu.title,
  live=NativeActorHost.LiveActors().len(),children=children()})+"\n");
 return DRAW_PACKET?packet:"";
};
'''
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['assets','driver','fixture','producer','output']:p.add_argument('--'+n,type=Path,required=True)
 p.add_argument('--cancel-probe',action='store_true');p.add_argument('--reset',action='store_true');p.add_argument('--gpu',action='store_true');a=p.parse_args();out=a.output.resolve();out.mkdir()
 old=json.loads((a.producer/'report.json').read_text());plan=json.loads((a.producer/'plan.json').read_text())
 assert old['passed'] and sha(a.producer/'plan.json')==old['plan_sha256'] and sha(a.producer/'physical.bin')==old['physical_sha256']
 raw=(a.producer/'physical.bin').read_bytes();frames,pads=struct.unpack_from('<II',raw,8)
 assert raw[:8]==b'TH155INP' and len(raw)==16+frames*(256+64*pads)
 assert {n:sha(a.fixture/n)for n in ['system.dat','score.dat']}==plan['fixture_sha256']
 (out/'physical.bin').write_bytes(raw)
 probe=PROBE.replace('CANCEL_PROBE',str(a.cancel_probe).lower()).replace('DO_RESET',str(a.reset).lower()).replace('DRAW_PACKET',str(a.gpu).lower()).replace('FRAME_COUNT',str(frames))
 entry=b'::Now <- 1000;NativeWindowHost.TimeMS <- function(){return Now;};NativeWindowHost.SleepMS <- function(ms){Now+=ms;};\n'+(a.assets/'battle_host.nut').read_bytes()+JSON_SERIALIZER.encode()+probe.encode()
 (out/'entry.nut').write_bytes(entry)
 lease=Lease(ROOT/'sandbox/replay-worker',a.assets);bank=lease.bank
 try:
  for n in ['system.dat','score.dat']:shutil.copyfile(a.fixture/n,bank/n)
  (bank/'battle_host.nut').write_bytes(entry)
  command=[str(a.driver.resolve()),str(bank)]
  command+=['--offscreen','--physical-inputs',str(out/'physical.bin'),'--frames',str(frames),'--render-every','120']if a.gpu else[str(out/'physical.bin')]
  with(out/"stdout.txt").open("wb")as stdout,(out/"stderr.txt").open("wb")as stderr:
   run=subprocess.run(command,stdout=stdout,stderr=stderr,timeout=120)
 finally:lease.close()
 run.stdout=(out/'stdout.txt').read_bytes();run.stderr=(out/'stderr.txt').read_bytes()
 rows=[json.loads(l.split(b' ',1)[1])for l in run.stderr.splitlines()if l.startswith(b'SPELLA_RESET ')]
 ends=[json.loads(l.split(b' ',1)[1])for l in run.stderr.splitlines()if l.startswith(b'SPELLA_RESET_END ')]
 checks={'process':run.returncode==0 and b'AN ERROR'not in run.stderr,'natural_spell_entered':len(rows)>=1,
 'actual_protected_binding':bool(rows)and all(r['before']['handler']and r['before']['hurt']==0 and r['before']['take']in [3,4,5]for r in rows),
 'public_reset_binding':bool(rows)and all(r['public_reset_binding']for r in rows),
 'title_cleanup':len(ends)==1 and ends[0]['title']and ends[0]['live']==0 and not ends[0]['children']}
 if a.reset:
  checks.update(stock_decrement_once=bool(rows)and all(r['before']['stock']-r['after']['stock']==1 for r in rows),
   handler_cleared=bool(rows)and all(not r['after']['has_handler']for r in rows),
   second_reset_idempotent=bool(rows)and all(r['after']==r['twice']for r in rows),
   child_created=bool(rows)and all(len(set(r['after']['children'])-set(r['before']['children']))==1 for r in rows),
   life_unchanged=bool(rows)and all(r['before']['life']==r['after']['life']for r in rows))
 else:checks['control_unchanged']=bool(rows)and all(r['before']==r['after']==r['twice']for r in rows)
 cancels=[json.loads(l.split(b' ',1)[1])for l in run.stderr.splitlines()if l.startswith(b'SPELLA_CANCEL ')]
 if a.cancel_probe:checks['cancel_probe_samples']=len(cancels)>0
 (out/'cancels.json').write_text(json.dumps(cancels,indent=2)+'\n','utf8')
 report=dict(cancel_probe=a.cancel_probe,passed=all(checks.values()),scope=__doc__,checks=checks,rows=rows,end=ends,
  diagnostic_public_reset_calls=a.reset,natural_attack_witness=False,original_process_compared=False,pixels=False,
  command=command,source_producer=str(a.producer),physical_sha256=sha(out/'physical.bin'),
  manifest_sha256=sha(a.assets/'manifest.json'),driver_sha256=sha(a.driver),entry_sha256=sha(out/'entry.nut'),verifier_sha256=sha(Path(__file__)))
 (out/'report.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
 print(json.dumps({k:report[k]for k in ['passed','checks','rows','end']}));return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
