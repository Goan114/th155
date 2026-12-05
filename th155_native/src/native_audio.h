#ifndef TH155_NATIVE_AUDIO_H
#define TH155_NATIVE_AUDIO_H
#include <memory>
#include <windows.h>
#include "native_audio_events.h"
namespace th155 {
struct NativeAudioStats {unsigned players=0,pcm_bytes=0,requests=0,starts=0,seeks=0,volume_updates=0;bool device=false;};
class NativeAudio {
    struct Impl;std::unique_ptr<Impl> impl;
public:
    explicit NativeAudio(HWND window);
    ~NativeAudio();
    void process(const AudioEvents& events);
    NativeAudioStats stats()const;
};
}
#endif
