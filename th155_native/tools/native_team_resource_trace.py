"""Typed primitive team slots, sampled with the existing replay actor observer."""
import hashlib
import json

FIELDS=['life','regain_life','mp','op','sp','sp_max','sp_max2']
DETAIL_FIELDS=FIELDS+['op_stop','op_stop_max','slave_ban','sp_stop','combo_count','combo_stun',
                     'damage_life','mp_stop','sp2_enable','spell_active','spell_time','spell_use_count']
TEMPLATE=br'''
local teamTrace=::NativeBehaviorTrace;
::NativeBehaviorTrace=function(playing){
 local before=NativeBehaviorLastCursor,segment=NativeBehaviorSegment;teamTrace(playing);
 if(NativeBehaviorLastCursor==0 || (before==NativeBehaviorLastCursor && segment==NativeBehaviorSegment))return;
 foreach(side,t in battle.team){
  local row=format("TEAM_ROW %d %d %d %d %d",NativeBehaviorLastCursor,battle.count,battle.state,battle.round,side);
  foreach(name in TEAM_FIELDS){local value=t[name],kind=typeof value;
   if(kind=="integer")row+=format(" i:%d",value);
   else if(kind=="float")row+=format(" f:%.9g",value);
   else if(kind=="bool")row+=format(" b:%d",value?1:0);
   else throw "team resource observer requires an actual numeric slot: "+name;
  }
  NativeBehaviorPrint(row+"\n");
 }
};
'''

def script(fields):
    return TEMPLATE.replace(b'TEAM_FIELDS',json.dumps(fields).encode('ascii'))

SCRIPT=script(FIELDS)

def save(output,text,fields=FIELDS):
    rows=[s.removeprefix('TEAM_ROW ')for s in text.splitlines()if s.startswith('TEAM_ROW ')]
    raw=('\n'.join(rows)+'\n').encode('ascii');(output/'teams.txt').write_bytes(raw)
    return dict(rows=len(rows),fields=fields,encoding='i:integer, f:binary32-roundtrippable-decimal, b:boolean',
                sha256=hashlib.sha256(raw).hexdigest(),observer_sha256=hashlib.sha256(script(fields)).hexdigest())
