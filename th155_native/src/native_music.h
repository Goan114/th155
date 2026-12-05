#ifndef TH155_NATIVE_MUSIC_H
#define TH155_NATIVE_MUSIC_H
#include "native_audio_events.h"
#include <memory>
struct IDirectSound8;
namespace th155 {
// Independent worker keeps the music ring advancing during UI/logic stalls.
// GetPos reports decoder/read-ahead position, as retail does, not game frames.
class NativeMusic {
    struct Impl;std::unique_ptr<Impl> impl;
public:
    explicit NativeMusic(IDirectSound8* device);
    ~NativeMusic();
    void process(const AudioEvent& event);
};
// Copies a logical stream range through the introduction and loop region.
void copy_music(const AudioClip& clip,uint64_t frame,unsigned frames,unsigned char* destination);
unsigned music_frame(const AudioClip& clip,uint64_t frame);
}
#endif
