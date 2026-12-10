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
 if(endpointDamageTeam!=null && endpointDamageTeam.ref()==target && target.SetDamage==endpointDamageWrapper)return;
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

PLAYER_SCRIPT=r'''
local testEnemyDamageApply=endpointDamageApply,testPlayerTeam=null,testPlayerWrapper=null;
endpointDamageApply=function(frame){
 testEnemyDamageApply(frame);
 if(!("story"in getroottable()) || loop.env_stack.find(story)==null ||
    !("team"in battle) || battle.team==null || battle.team.len()!=2 || battle.state!=8)return;
 local team=battle.team[0];
 if(testPlayerTeam!=null && testPlayerTeam.ref()==team && team.SetDamage==testPlayerWrapper)return;
 local original=team.SetDamage;
 testPlayerWrapper=function(...){local args=[this];args.extend(vargv);local amount=args[1];
  args[1]=amount*PLAYER_PERCENT/100;
  print(format("ENDPOINT_PLAYER_DAMAGE %.9g %.9g\n",amount.tofloat(),args[1].tofloat()));
  return original.acall(args);
 };
 team.SetDamage=testPlayerWrapper;testPlayerTeam=team.weakref();
};
'''

def script(factor,scope='jyoon-final',player_percent=100):
 assert isinstance(factor,int) and 1<factor<=100
 assert scope in ['jyoon-final','story-route']
 source=SCRIPT
 if scope=='story-route':
  source=source.replace('battle.state!=8 || battle.boss_spell.len()!=1 ||\n    battle.team[0].master_name!="jyoon" || !battle.team[0].master.stg_mode','battle.state!=8')
 if player_percent!=100:source+=PLAYER_SCRIPT.replace('PLAYER_PERCENT',str(player_percent))
 return source.replace('DAMAGE_FACTOR',str(factor)).encode('ascii')

def declaration(factor,scope='jyoon-final',player_percent=100):
 return dict(enabled=factor!=1 or player_percent!=100,multiplier=factor,player_damage_percent=player_percent,scope='Enemy SetDamageBoss argument throughout selected STORY route'if scope=='story-route'else'Enemy SetDamageBoss argument in final Jyoon STG phase',player_resources_written=False,enemy_life_directly_written=False,stage_scene_or_outcome_written=False,unmodified_combat_acceptance=factor==1 and player_percent==100)
