"""Typed primitive team slots, sampled with the existing replay actor observer."""
import hashlib

FIELDS=['life','regain_life','mp','op','sp','sp_max','sp_max2']
SCRIPT=br'''
local teamTrace=::NativeBehaviorTrace;
::NativeBehaviorTrace=function(playing){
 local before=NativeBehaviorLastCursor,segment=NativeBehaviorSegment;teamTrace(playing);
 if(NativeBehaviorLastCursor==0 || (before==NativeBehaviorLastCursor && segment==NativeBehaviorSegment))return;
 foreach(side,t in battle.team){
  local row=format("TEAM_ROW %d %d %d %d %d",NativeBehaviorLastCursor,battle.count,battle.state,battle.round,side);
  foreach(name in ["life","regain_life","mp","op","sp","sp_max","sp_max2"]){local value=t[name],kind=typeof value;
   if(kind=="integer")row+=format(" i:%d",value);
   else if(kind=="float")row+=format(" f:%.9g",value);
   else throw "team resource observer requires an actual numeric slot: "+name;
  }
  NativeBehaviorPrint(row+"\n");
 }
};
'''


def save(output,text):
    rows=[s.removeprefix('TEAM_ROW ')for s in text.splitlines()if s.startswith('TEAM_ROW ')]
    raw=('\n'.join(rows)+'\n').encode('ascii');(output/'teams.txt').write_bytes(raw)
    return dict(rows=len(rows),fields=FIELDS,encoding='i:decimal-integer or f:binary32-roundtrippable-decimal',
                sha256=hashlib.sha256(raw).hexdigest(),observer_sha256=hashlib.sha256(SCRIPT).hexdigest())
