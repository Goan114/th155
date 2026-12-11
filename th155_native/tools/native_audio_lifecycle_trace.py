"""Primitive audio observations and weak references; never starts/stops players."""
SCRIPT=br'''
local audioSeen=[];
::ObserveChainAudio <- function(label,index,frame){
 local remember=function(p){if(p==null)return;
  foreach(old in audioSeen)if(old==p)return;audioSeen.append(p.weakref());};
 local current=sound.bgm.playing,next=sound.bgm.play_next;
 remember(current);remember(next);
 local alive=0;foreach(old in audioSeen)if(old!=null)++alive;
 local stats=NativeAudioHost.Stats(),path="-",nextpath="-",playing=0;
 if(current!=null){local row=NativeAudioHost.MusicState(current.handle);path=row[0];playing=row[2];}
 if(next!=null)nextpath=NativeAudioHost.MusicState(next.handle)[0];
 print(format("CHAIN_AUDIO %s %d %d %d %d %d %d %d %d %s %d %s %d %d\n",
  label,index,frame,stats.players,stats.requests,stats.starts,stats.seeks,stats.loaded_total,
  sound.current_bgm_index,path,playing,nextpath,audioSeen.len(),alive));
};
'''
