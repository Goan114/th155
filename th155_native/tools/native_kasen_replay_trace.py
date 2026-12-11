"""Observe the real referenced occult shot and owner during browser playback."""
import json
from pathlib import Path
COLUMNS=['physical','count','side','owner_motion','owner_take','owner_life','owner_damage',
         'serial','present','motion','take','age','hit','cancel','life','captured','x','y']
SCRIPT=br'''
local kasenAdvance=AdvanceLocalBattle,kasenFrame=0,kasenLast=-1,kasenObjects=[null,null];
::AdvanceLocalBattle=function(l,r,f){local packet=kasenAdvance(l,r,f);++kasenFrame;
 if(loop.GetCurrentScene()==vs && replay.GetState()==replay.PLAY && "team"in battle && battle.team.len()==2 && battle.count!=kasenLast){
  kasenLast=battle.count;local live={};foreach(v in NativeActorHost.LiveActors())live[v.serial] <- true;
  foreach(side,t in battle.team)if(t.master_name=="kasen"){
   local p=t.master;
   if((p.motion==2500 || p.motion==2501) && p.flag1){
    local shot=p.flag1;kasenObjects[side]={id=NativeActorHost.Snapshot(shot).id,object=shot.weakref()};
   }
   local saved=kasenObjects[side],present=saved!=null && saved.id in live && saved.object!=null;
   local shot=present?saved.object:null;
   print(format("KASEN_TRACE %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %.9g %.9g\n",
    kasenFrame,battle.count,side,p.motion,p.keyTake,t.life,p.IsDamage()?1:0,saved?saved.id:0,present?1:0,
    shot?shot.motion:-1,shot?shot.keyTake:-1,shot?shot.count:0,shot?shot.hitResult:0,
    shot?shot.cancelCount:0,shot?shot.life:0,shot && shot.flag3!=null?1:0,shot?shot.x:0.0,shot?shot.y:0.0));
  }
 }
 return packet;
};
'''

def collect(output:Path,text:str):
    rows=[line.split()[1:]for line in text.splitlines()if line.startswith('KASEN_TRACE ')]
    assert all(len(row)==len(COLUMNS)for row in rows)
    (output/'kasen.tsv').write_text('\t'.join(COLUMNS)+'\n'+''.join('\t'.join(r)+'\n'for r in rows),'ascii')
    hits=[dict(zip(COLUMNS,r))for r in rows if r[6]=='1'and r[8]=='1']
    result=dict(rows=len(rows),owner_hit_live_shot_samples=hits,original_process_compared=False,actor_or_outcome_writes=False)
    (output/'kasen-summary.json').write_text(json.dumps(result,indent=2)+'\n','utf8');return result
