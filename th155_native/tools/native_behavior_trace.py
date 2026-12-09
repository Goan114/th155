"""Read-only semantic fields shared by production recording/playback probes."""
SCRIPT=br'''
::NativeBehaviorLastCursor <- 0;
::NativeBehaviorPrint <- ::print;
local nativeBehaviorRecorder=null;
::NativeBehaviorSegment <- 0;
::NativeBehaviorTrace <- function(playing){
 if(replay.recorder==null){nativeBehaviorRecorder=null;NativeBehaviorLastCursor=0;return;}
 if(nativeBehaviorRecorder==null || nativeBehaviorRecorder.ref()!=replay.recorder){
  nativeBehaviorRecorder=replay.recorder.weakref();NativeBehaviorLastCursor=0;++NativeBehaviorSegment;
  NativeBehaviorPrint(format("BEHAVIOR_SEGMENT %d\n",NativeBehaviorSegment));
 }
 if(!("team"in battle) || battle.team.len()!=2)return;
 local tracks=NativeReplayHost.Snapshot(replay.recorder.handle);
 if(tracks.len()!=2)return;
 local n=tracks[0][playing?0:1];
 if(n<=NativeBehaviorLastCursor)return;
 foreach(t in battle.team)if(t==null || t.master==null || t.slave==null)return;
 NativeBehaviorLastCursor=n;
 foreach(side,t in battle.team)foreach(kind,a in [t.master,t.slave])
  NativeBehaviorPrint(format("BEHAVIOR_ROW %d %d %d %d %d %d %d %.9g %.9g %.9g %.9g %.9g %d %d %d\n",
   n,battle.count,battle.state,battle.round,side,kind,t.life,
   a.x,a.y,a.vx,a.vy,a.direction,a.motion,a.keyTake,a.keyFrame));
};
'''

def save_trace(output,text):
    rows=[];segments=[]
    for line in text.splitlines():
        if line.startswith('BEHAVIOR_SEGMENT '):
            segments.append(dict(segment=int(line.split()[1]),first_row=len(rows),rows=0,cursors=0))
        elif line.startswith('BEHAVIOR_ROW '):
            row=line.removeprefix('BEHAVIOR_ROW ');rows.append(row)
            if segments:
                segments[-1]['rows']+=1
                segments[-1]['cursors']=max(segments[-1]['cursors'],int(row.split()[0]))
    (output/'behavior.txt').write_text('\n'.join(rows)+'\n','ascii')
    return dict(rows=len(rows),cursors=sum(s['cursors']for s in segments)if segments else len({row.split()[0]for row in rows}),segments=segments,fields=['cursor','battle_count','battle_state','round','side','master_or_slave','life','x','y','vx','vy','direction','motion','take','key'],original_state_compared=False)
