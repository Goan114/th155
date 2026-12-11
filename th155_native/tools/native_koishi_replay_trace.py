"""Observe actual Koishi queue triplets across active and partner states."""
from pathlib import Path
import json
FIELDS=['autoCount','preAutoCount','attackType','autoCancelLevel','autoAttackTimes','autoAttack']
COLUMNS=['physical','count','side','motion','take','current_role','centerStop','cancelLV','flagState','hitResult','active_motion','active_centerStop','active_cancelLV','active_flagState','active_hitResult']+[f'{name}{i}'for name in FIELDS for i in range(3)]
SCRIPT=br'''
local koishiAdvance=AdvanceLocalBattle,koishiFrame=0,koishiLast=-1;
::AdvanceLocalBattle=function(l,r,f){local packet=koishiAdvance(l,r,f);++koishiFrame;
 if(loop.GetCurrentScene()==vs && replay.GetState()==replay.PLAY && "team"in battle && battle.team.len()==2 && battle.count!=koishiLast){
  koishiLast=battle.count;
  foreach(side,t in battle.team)if(t.master_name=="koishi"){
   local p=t.master,c=t.current,row=format("KOISHI_TRACE %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d",koishiFrame,battle.count,side,p.motion,p.keyTake,t.current==p?0:1,p.centerStop,p.cancelLV,p.flagState,p.hitResult,c.motion,c.centerStop,c.cancelLV,c.flagState,c.hitResult);
   foreach(name in ["autoCount","preAutoCount","attackType","autoCancelLevel","autoAttackTimes","autoAttack"]){
    foreach(value in p[name])row+=format(" %d",name=="autoAttack"?(value!=null?1:0):value);
   }
   print(row+"\n");
  }
 }
 return packet;
};
'''

def collect(output:Path,text:str):
 rows=[line.split()[1:]for line in text.splitlines()if line.startswith('KOISHI_TRACE ')]
 assert all(len(r)==len(COLUMNS)for r in rows)
 (output/'koishi.tsv').write_text('\t'.join(COLUMNS)+'\n'+''.join('\t'.join(r)+'\n'for r in rows),'ascii')
 result=dict(rows=len(rows),original_process_compared=False,game_state_writes=False)
 (output/'koishi-summary.json').write_text(json.dumps(result,indent=2)+'\n','utf8');return result
