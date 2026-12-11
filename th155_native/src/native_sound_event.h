// Retail475c40/56a110 ignores the runtime buffer-operation HRESULTs. Resource
// creation/upload remains separate; VM-produced cue/start gates are unchanged.
#ifndef TH155_NATIVE_SOUND_EVENT_H
#define TH155_NATIVE_SOUND_EVENT_H
#include "native_audio.h"
namespace th155 {
template<class Buffer> inline void native_sound_event(Buffer* sound,const AudioEvent& event,NativeAudioStats& counters){
    if(event.kind==AudioEvent::Volume){
        if(sound)sound->SetVolume(event.attenuation);++counters.volume_updates;
    }else{
        ++counters.requests;
        if(event.cue){if(sound)sound->SetCurrentPosition(0);++counters.seeks;}
        if(event.start){if(sound)sound->Play(0,0,0);++counters.starts;}
    }
}
}
#endif
