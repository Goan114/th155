"""Read primitive Futo occult-ball state; no gameplay or outcome writes."""
import json
from pathlib import Path
COLUMNS=['physical','count','side','serial','motion','take','age','armed','hit','stop','shake','target_life','owner_life','x','y']
SCRIPT=br'''
local futoAdvance=AdvanceLocalBattle,futoFrame=0,futoShots=[],futoStocks=[null,null];
local futoFile=dofile;
::dofile=function(path,environment=null){
 local loaded=environment==null?futoFile.call(this,path):futoFile.call(this,path,environment);
 if(path!="/actor_definition_host.nut")return loaded;
 return function(){local result=loaded.call(this);
  local manager=manbow.Actor2D,create=manbow.Actor2D.CreateActor2D;
  manager.CreateActor2D <- function(cls,x,y,dir,init,param){
   local tracked=param!=null && "init"in param && param.init.getinfos().name=="Shot_Okult";
   if(tracked)print(format("FUTO_CREATE %d %d %d\n",futoFrame,this.brokenDish,this.okltBall));
   local object=create.call(this,cls,x,y,dir,init,param);
   if(tracked)futoShots.append(object.weakref());
   return object;
  };
  print("FUTO_FACTORY_READY\n");return result;
 };
};
::AdvanceLocalBattle=function(l,r,f){local packet=futoAdvance(l,r,f);++futoFrame;
 if(loop.GetCurrentScene()==vs && replay.GetState()==replay.PLAY && "team"in battle && battle.team.len()==2){
  foreach(side,t in battle.team)if(t.master_name=="futo"){
   if(futoStocks[side]!=t.master.brokenDish){futoStocks[side]=t.master.brokenDish;
    print(format("FUTO_STOCK %d %d %d %d\n",futoFrame,battle.count,side,t.master.brokenDish));}
   foreach(ball in futoShots)if(ball!=null)
    print(format("FUTO_TRACE %d %d %d %d %d %d %d %s %d %d %.9g %d %d %.9g %.9g\n",
     futoFrame,battle.count,side,NativeActorHost.Snapshot(ball).id,ball.motion,ball.keyTake,ball.count,
     ball.flag1==null?"null":ball.flag1.tostring(),ball.hitResult,ball.hitStopTime,
     camera.shake_radius,battle.team[1-side].life,t.life,ball.x,ball.y));
  }
 }
 return packet;
};
'''

def collect(output:Path,text:str):
    rows=[line.split()[1:]for line in text.splitlines()if line.startswith('FUTO_TRACE ')]
    assert all(len(row)==len(COLUMNS)for row in rows)
    (output/'futo.tsv').write_text('\t'.join(COLUMNS)+'\n'+''.join('\t'.join(row)+'\n'for row in rows),'ascii')
    hits=[dict(zip(COLUMNS,row))for row in rows if int(row[8])&1]
    creations=[list(map(int,line.split()[1:]))for line in text.splitlines()if line.startswith('FUTO_CREATE ')]
    stocks=[list(map(int,line.split()[1:]))for line in text.splitlines()if line.startswith('FUTO_STOCK ')]
    result=dict(rows=len(rows),creations=creations,stock_changes=stocks,player_hit_samples=len(hits),max_shake=max((float(row[10])for row in rows),default=0),hit_samples=hits,
        original_process_compared=False,limits='Actor creation wrapper forwards unchanged arguments/result; weak references only. Not yet branch acceptance.')
    (output/'futo-summary.json').write_text(json.dumps(result,indent=2)+'\n','utf8');return result
