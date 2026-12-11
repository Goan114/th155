"""Read-only owner and Shion child slots during production browser playback."""
import json
from pathlib import Path

COLUMNS=['physical','count','side','active','banned','owner_motion','owner_take','current_role',
         'child_present','child_motion','child_take','child_x','child_y','child_life','child_count']
SCRIPT=br'''
local jyoonAdvance=AdvanceLocalBattle,jyoonFrame=0,jyoonLast=-1;
::AdvanceLocalBattle=function(l,r,f){local packet=jyoonAdvance(l,r,f);++jyoonFrame;
 if(loop.GetCurrentScene()==vs && replay.GetState()==replay.PLAY && "team"in battle && battle.team.len()==2 && battle.count!=jyoonLast){
  jyoonLast=battle.count;
  foreach(side,t in battle.team)if(t.master_name=="jyoon"){
   local p=t.master,c=p.shion;
   print(format("JYOON_TRACE %d %d %d %d %d %d %d %d %d %d %d %.9g %.9g %d %d\n",
    jyoonFrame,battle.count,side,p.shion_act?1:0,p.shion_ban?1:0,p.motion,p.keyTake,t.current==p?0:1,
    c?1:0,c?c.motion:-1,c?c.keyTake:-1,c?c.x:0.0,c?c.y:0.0,c?c.life:0,c?c.count:0));
  }
 }
 return packet;
};
'''

def collect(output:Path,text:str):
    rows=[line.split()[1:]for line in text.splitlines()if line.startswith('JYOON_TRACE ')]
    assert all(len(row)==len(COLUMNS)for row in rows)
    (output/'jyoon.tsv').write_text('\t'.join(COLUMNS)+'\n'+''.join('\t'.join(r)+'\n'for r in rows),'ascii')
    result=dict(rows=len(rows),original_process_compared=False,actor_or_outcome_writes=False)
    (output/'jyoon-summary.json').write_text(json.dumps(result,indent=2)+'\n','utf8')
    return result
