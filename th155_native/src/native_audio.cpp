#define DIRECTSOUND_VERSION 0x0800
#include "native_audio.h"
#include "native_music.h"
#include <dsound.h>
#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <map>

namespace th155 {
namespace {void check(HRESULT hr,const char* what){if(FAILED(hr)){char error[180];std::snprintf(error,sizeof error,"%s (0x%08lx)",what,static_cast<unsigned long>(hr));throw std::runtime_error(error);}}}
struct NativeAudio::Impl {
    HWND window;IDirectSound8* device=nullptr;NativeAudioStats counters;
    std::unique_ptr<NativeMusic> music;
    struct Buffer {IDirectSoundBuffer* sound=nullptr;std::shared_ptr<AudioClip> clip;~Buffer(){if(sound){sound->Stop();sound->Release();}}};
    std::map<unsigned,std::unique_ptr<Buffer>> buffers;
    explicit Impl(HWND handle):window(handle){}
    ~Impl(){music.reset();buffers.clear();if(device)device->Release();}
    void ensure_device(){if(window && !device){check(DirectSoundCreate8(nullptr,&device,nullptr),"Create native sound device");check(device->SetCooperativeLevel(window,DSSCL_NORMAL),"Set sound cooperation");counters.device=true;}}
    void open(const AudioEvent& e) {
        std::unique_ptr<Buffer> b(new Buffer);b->clip=e.clip;
        if(window) {
            ensure_device();
            WAVEFORMATEX fmt={WAVE_FORMAT_PCM,WORD(e.clip->channels),e.clip->rate,e.clip->rate*e.clip->channels*e.clip->bits/8,WORD(e.clip->channels*e.clip->bits/8),WORD(e.clip->bits),0};
            DSBUFFERDESC desc={};desc.dwSize=sizeof desc;desc.dwFlags=DSBCAPS_CTRLVOLUME|DSBCAPS_GLOBALFOCUS|DSBCAPS_GETCURRENTPOSITION2;
            desc.dwBufferBytes=DWORD(e.clip->pcm.size());desc.lpwfxFormat=&fmt;
            check(device->CreateSoundBuffer(&desc,&b->sound,nullptr),"Create native SE buffer");
            void *first,*second;DWORD firstBytes,secondBytes;
            check(b->sound->Lock(0,desc.dwBufferBytes,&first,&firstBytes,&second,&secondBytes,DSBLOCK_ENTIREBUFFER),"Lock native SE buffer");
            std::memcpy(first,e.clip->pcm.data(),firstBytes);if(secondBytes)std::memcpy(second,e.clip->pcm.data()+firstBytes,secondBytes);
            check(b->sound->Unlock(first,firstBytes,second,secondBytes),"Upload original SE PCM");
        }
        ++counters.players;counters.pcm_bytes+=unsigned(e.clip->pcm.size());buffers.emplace(e.handle,std::move(b));
    }
    void process(const AudioEvents& events) {
        for(const auto& e:events) {
            if(e.kind==AudioEvent::Reset){music.reset();buffers.clear();const bool active=counters.device;counters=NativeAudioStats();counters.device=active;continue;}
            if(e.kind>=AudioEvent::MusicLoad){if(!music){ensure_device();music.reset(new NativeMusic(device));}music->process(e);continue;}
            if(e.kind==AudioEvent::Load){open(e);continue;}
            if(e.kind==AudioEvent::Release){buffers.erase(e.handle);continue;}
            auto* sound=buffers.at(e.handle)->sound;
            if(e.kind==AudioEvent::Volume) {
                if(sound)check(sound->SetVolume(e.attenuation),"Set native SE volume");++counters.volume_updates;
            } else {
                ++counters.requests;
                // Retail475c40 seeks before applying its two-tick Play gate.
                if(e.cue){if(sound)check(sound->SetCurrentPosition(0),"Cue native SE");++counters.seeks;}
                if(e.start){if(sound)check(sound->Play(0,0,0),"Play native SE");++counters.starts;}
            }
        }
    }
};
NativeAudio::NativeAudio(HWND window):impl(new Impl(window)){}
NativeAudio::~NativeAudio(){}
void NativeAudio::process(const AudioEvents& events){impl->process(events);}
NativeAudioStats NativeAudio::stats()const{return impl->counters;}
}
