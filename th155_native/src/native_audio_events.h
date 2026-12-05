#ifndef TH155_NATIVE_AUDIO_EVENTS_H
#define TH155_NATIVE_AUDIO_EVENTS_H
#include <memory>
#include <string>
#include <vector>
#include <cstdint>
#include <atomic>
namespace th155 {
struct AudioClip {std::string path;std::vector<unsigned char> pcm;unsigned rate=44100,channels=1,bits=16,loop_start=0,loop_end=0;};
struct MusicPlayback {std::atomic<float> position{0};std::atomic<unsigned> playing{0},loops{0},refills{0};};
struct AudioEvent {
    enum Kind {Reset,Load,Volume,Play,Release,MusicLoad,MusicPlay,MusicStop,MusicFade,MusicVolume,MusicRelease} kind;
    unsigned handle=0,clock=0;int attenuation=0;bool cue=false,start=false;
    unsigned duration=0;float gain=1,parent_gain=1;
    std::shared_ptr<AudioClip> clip;
    std::shared_ptr<MusicPlayback> playback;
    explicit AudioEvent(Kind k):kind(k){}
};
using AudioEvents=std::vector<AudioEvent>;
}
#endif
