"""Read-only Mamizou callback candidate scouting; not branch acceptance."""
import json
from pathlib import Path
COLUMNS=['physical','count','side','serial','motion','take','stock','revive','bound','damage','from_spellA','active','hit','cancel200','sp','sp_max2','op','direction','op_stop','slave_ban','spell_use_count']
SCRIPT=br'''
local mamiAdvance=AdvanceLocalBattle,mamiFrame=0,mamiPrevious=[null,null],mamiSignature=["",""],mamiPrint=print;
::AdvanceLocalBattle=function(l,r,f){local packet=mamiAdvance(l,r,f);++mamiFrame;
 if(loop.GetCurrentScene()==vs && replay.GetState()==replay.PLAY && "team"in battle && battle.team.len()==2){
  foreach(side,t in battle.team)if(t.master_name=="mamizou"){
   local p=t.master,previous=mamiPrevious[side],serial=NativeActorHost.Snapshot(p).id;
   local bound=p.event_getAttack==p.DamageLostRaccoon,fromA=previous!=null && previous.serial==serial && previous.fromA;
   if(bound && p.motion==4000)fromA=true;
   else if(!bound || p.motion==3010 || p.motion==3030 || p.motion==3031)fromA=false;
   local row={serial=serial,stock=p.raccoon,fromA=fromA};
   if(previous!=null && previous.serial==serial && row.stock<previous.stock)
    mamiPrint(format("MAMI_DROP %d %d %d %d %d %d %d %d\n",mamiFrame,battle.count,side,serial,previous.stock,row.stock,previous.fromA?1:0,p.IsDamage()));
   local signature=format("%d,%d,%d,%d,%d,%d,%d,%d,%d,%d",serial,p.motion,p.keyTake,p.raccoon,p.revive,bound?1:0,p.IsDamage(),fromA?1:0,p==t.current?1:0,p.hitResult);
   if(signature!=mamiSignature[side]){
    mamiSignature[side]=signature;
    mamiPrint(format("MAMI_TRACE %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d\n",mamiFrame,battle.count,side,serial,p.motion,p.keyTake,p.raccoon,p.revive,bound?1:0,p.IsDamage(),fromA?1:0,p==t.current?1:0,p.hitResult,p.Cancel_Check(200)?1:0,t.sp,t.sp_max2,t.op,p.direction.tointeger(),t.op_stop,t.slave_ban,t.spell_use_count));
   }
   mamiPrevious[side]=row;
  }
 }
 return packet;
};
'''
def collect(output:Path,text:str):
 rows=[list(map(int,l.split()[1:]))for l in text.splitlines()if l.startswith('MAMI_TRACE ')]
 drops=[list(map(int,l.split()[1:]))for l in text.splitlines()if l.startswith('MAMI_DROP ')]
 assert all(len(row)==len(COLUMNS)for row in rows)
 (output/'mamizou.tsv').write_text('\t'.join(COLUMNS)+'\n'+''.join('\t'.join(map(str,r))+'\n'for r in rows),'ascii')
 exits=[];previous={}
 for row in rows:
  key=row[2],row[3];before=previous.get(key)
  if before and before[4]==4000 and before[11]and not row[11]:
   exits.append(dict(previous_sparse_count=before[1],count=row[1],side=row[2],stock=row[6],before_bound=before[8],after_bound=row[8],motion=row[4]))
  previous[key]=row
 result=dict(spellA_exits_to_bench=exits,rows=len(rows),armed_spellA_samples=sum(r[8]and r[10]for r in rows),stock_drops=drops,
  spellA_origin_damage_candidates=[r for r in drops if r[6]and r[7]],
  retained_callback_while_inactive_samples=sum(r[8]and r[10]and not r[11]for r in rows),callback_branch_accepted=False,
  limits='Candidate provenance inferred from sampled motion and handler state; child resource loss, same-frame rebinding and mixed causes still require actual path/retail validation.')
 (output/'mamizou-summary.json').write_text(json.dumps(result,indent=2)+'\n','utf8');return result
