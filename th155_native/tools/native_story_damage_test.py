"""Explicit damage-multiplier fixture for final-STG ending-flow testing.

Calls the original enemy team's SetDamage method with a scaled argument. Does
not assign life, resources, scenes, stages or results. Both producer and GPU
replay must declare and use the same fixture; unmodified combat is not claimed.
"""
SCRIPT=r'''
local endpointDamageTeam=null,endpointDamageWrapper=null;
local endpointDamageApply=function(frame){
 if(!("story"in getroottable()) || loop.env_stack.find(story)==null ||
    !("team"in battle) || battle.team==null || battle.team.len()!=2 ||
    battle.state!=8 || battle.boss_spell.len()!=1 ||
    battle.team[0].master_name!="jyoon" || !battle.team[0].master.stg_mode)return;
 local target=battle.team[1];
 if(endpointDamageTeam!=null && endpointDamageTeam.ref()==target)return;
 local original=target.SetDamage;
 if(original.getinfos().name!="SetDamageBoss")throw "damage fixture requires original SetDamageBoss";
 endpointDamageWrapper=function(damage,disable_ko=false){
  local before=this.life,scaled=damage*DAMAGE_FACTOR;
  local result=original.call(this,scaled,disable_ko);
  print(format("ENDPOINT_TEST_DAMAGE %.9g %.9g %d %d %d\n",damage.tofloat(),scaled.tofloat(),before,this.life,disable_ko?1:0));
  return result;
 };
 target.SetDamage=endpointDamageWrapper;endpointDamageTeam=target.weakref();
 print(format("ENDPOINT_TEST_INSTALL %d %d\n",frame,DAMAGE_FACTOR));
};
'''

def script(factor):
 assert isinstance(factor,int) and 1<factor<=100
 return SCRIPT.replace('DAMAGE_FACTOR',str(factor)).encode('ascii')

def declaration(factor):
 return dict(enabled=factor!=1,multiplier=factor,scope='Enemy SetDamageBoss argument in final Jyoon STG phase',player_resources_written=False,enemy_life_directly_written=False,stage_scene_or_outcome_written=False,unmodified_combat_acceptance=factor==1)
