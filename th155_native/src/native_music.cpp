#define DIRECTSOUND_VERSION 0x0800
#define NOMINMAX
#include "native_music.h"
#include <windows.h>
#include <dsound.h>
#include <map>
#include <thread>
#include <mutex>
#include <condition_variable>
#include <chrono>
#include <algorithm>
#include <cmath>
#include <cstring>
#include <stdexcept>

namespace th155 {
unsigned music_frame(const AudioClip& c,uint64_t frame){
    if(!c.loop_end)return unsigned(std::min(frame,uint64_t(c.pcm.size()/(c.channels*c.bits/8))));
    return unsigned(frame<c.loop_end?frame:c.loop_start+(frame-c.loop_end)%(c.loop_end-c.loop_start));
}
void copy_music(const AudioClip& c,uint64_t frame,unsigned frames,unsigned char* out) {
    const unsigned block=c.channels*c.bits/8;
    while(frames){unsigned source=music_frame(c,frame),end=c.loop_end?c.loop_end:unsigned(c.pcm.size()/block),count=std::min(frames,end-source);
        if(!count){std::memset(out,0,size_t(frames)*block);return;}
        std::memcpy(out,c.pcm.data()+size_t(source)*block,size_t(count)*block);out+=count*block;frame+=count;frames-=count;}
}
namespace {
void check(HRESULT result){if(FAILED(result))throw std::runtime_error("native music DirectSound operation failed");}
int attenuation(float gain){return gain<=.002f?-10000:std::max(-10000,std::min(0,int(log10f(gain)*3322.0f)));}
}
struct NativeMusic::Impl {
    // Retail56cfe0 creates a0x20000-byte streaming buffer. Worker cadence and
    // Vorbis rounding remain independent until paired original PCM validation.
    static const unsigned ring_bytes=0x20000,chunk_bytes=0x4000;
    IDirectSound8* device;std::mutex mutex;std::condition_variable wake;bool ending=false;std::thread worker;
    struct Stream {
        IDirectSoundBuffer* sound=nullptr;std::shared_ptr<AudioClip> clip;std::shared_ptr<MusicPlayback> playback;
        uint64_t written=0;unsigned fade_ms=0;ULONGLONG fade_start=0;
        float gain=1,parent=1,fade_gain=1;bool detached=false;int last_attenuation=1;
        ~Stream(){if(playback)playback->playing=0;if(sound){sound->Stop();sound->Release();}}
    };
    std::map<unsigned,std::unique_ptr<Stream>> streams;std::string failure;
    explicit Impl(IDirectSound8* value):device(value){if(device)worker=std::thread([this](){run();});}
    ~Impl(){{std::lock_guard<std::mutex> lock(mutex);ending=true;}wake.notify_one();if(worker.joinable())worker.join();}
    void upload(Stream& s,unsigned offset,unsigned bytes,bool initializing=false) {
        void *first,*second;DWORD a,b;
        check(s.sound->Lock(offset,bytes,&first,&a,&second,&b,0));
        const unsigned block=s.clip->channels*s.clip->bits/8;
        copy_music(*s.clip,s.written/block,a/block,static_cast<unsigned char*>(first));
        if(b)copy_music(*s.clip,(s.written+a)/block,b/block,static_cast<unsigned char*>(second));
        // Retail56d649 advances decoded position even when Unlock fails.
        // Keep initialization's existing contract separate from runtime refill.
        HRESULT committed=s.sound->Unlock(first,a,second,b);if(initializing)check(committed);
        s.written+=bytes;
        const unsigned frame=music_frame(*s.clip,s.written/block);
        s.playback->position=float(frame)/s.clip->rate;++s.playback->refills;
        // Diagnostic loops, like position, follows decoded PCM rather than
        // inferring audible revolutions from possibly backward device cursors.
        const uint64_t frames=s.written/block;
        s.playback->loops=!s.clip->loop_end || frames<s.clip->loop_end?0:unsigned(1+(frames-s.clip->loop_end)/(s.clip->loop_end-s.clip->loop_start));
    }
    void volume(Stream& s,float value) {
        const int db=attenuation(value*s.parent);
        // Retail56aa10 ignores SetVolume; a failed runtime mutation does not
        // terminate playback or poison the streaming worker.
        if(db!=s.last_attenuation){if(s.sound)s.sound->SetVolume(db);s.last_attenuation=db;}
    }
    void update(Stream& s,ULONGLONG now) {
        if(s.sound) {
            // Retail56d59c requests only the write cursor and continues polling
            // after Stop, including a rejected Stop. The actual cursor owns
            // refill progress; a request-side playing flag cannot gate it.
            // Retail56d59f consumes the query output without testing HRESULT.
            // A rejected query must not poison the whole streaming worker.
            DWORD cursor=0;s.sound->GetCurrentPosition(nullptr,&cursor);
            // Retail56d59f..56d5c9 tests ring offsets directly. A cursor can
            // move backward after Stop; treating that as a whole revolution
            // would overwrite a complete ring with newly decoded PCM.
            const unsigned ahead=(cursor+chunk_bytes)%ring_bytes;
            for(;;){
                const unsigned at=unsigned(s.written%ring_bytes);
                if(ahead+chunk_bytes<ring_bytes?at>ahead:at<=chunk_bytes)break;
                upload(s,at,chunk_bytes);
            }
        }
        if(s.fade_ms) {
            const float fraction=std::min(1.0f,float(now-s.fade_start)/s.fade_ms);
            volume(s,s.fade_gain*(1.0f-fraction));
            if(fraction>=1){s.gain=0;s.fade_ms=0;s.playback->playing=0;if(s.sound)s.sound->Stop();}
        }
    }
    void run() {
        std::unique_lock<std::mutex> lock(mutex);
        while(!ending) {
            try {for(auto i=streams.begin();i!=streams.end();) {
                update(*i->second,GetTickCount64());
                if(i->second->detached && !i->second->fade_ms)i=streams.erase(i);else ++i;
            }}catch(const std::exception& e){failure=e.what();return;}
            wake.wait_for(lock,std::chrono::milliseconds(5),[this](){return ending;});
        }
    }
    void process(const AudioEvent& e) {
        std::lock_guard<std::mutex> lock(mutex);if(!failure.empty())throw std::runtime_error(failure);
        if(e.kind==AudioEvent::Reset){streams.clear();return;}
        if(e.kind==AudioEvent::MusicLoad) {
            std::unique_ptr<Stream> s(new Stream);s->clip=e.clip;s->playback=e.playback;
            if(device) {
                WAVEFORMATEX fmt={WAVE_FORMAT_PCM,WORD(e.clip->channels),e.clip->rate,e.clip->rate*e.clip->channels*2,WORD(e.clip->channels*2),16,0};
                // Same original43d970 descriptor as SE: force software mixing.
                DSBUFFERDESC desc={};desc.dwSize=sizeof desc;desc.dwFlags=DSBCAPS_LOCSOFTWARE|DSBCAPS_CTRLVOLUME|DSBCAPS_GLOBALFOCUS|DSBCAPS_GETCURRENTPOSITION2;
                desc.dwBufferBytes=ring_bytes;desc.lpwfxFormat=&fmt;check(device->CreateSoundBuffer(&desc,&s->sound,nullptr));
                void *first,*second;DWORD a,b;
                check(s->sound->Lock(0,ring_bytes,&first,&a,&second,&b,DSBLOCK_ENTIREBUFFER));
                std::memset(first,0,a);if(b)std::memset(second,0,b);check(s->sound->Unlock(first,a,second,b));
                upload(*s,0,2*chunk_bytes,true);
            }
            streams.emplace(e.handle,std::move(s));return;
        }
        auto i=streams.find(e.handle);if(i==streams.end())throw std::runtime_error("missing native music handle");Stream& s=*i->second;
        update(s,GetTickCount64());
        // No output device means there is no background clock or audible tail
        // to retain in accelerated offscreen verification.
        if(e.kind==AudioEvent::MusicRelease){s.detached=true;if(!device || !s.fade_ms)streams.erase(i);return;}
        if(e.kind==AudioEvent::MusicVolume){
            if(e.start)s.gain=e.gain;s.parent=e.parent_gain;
            const float current=s.fade_ms?s.fade_gain*(1.0f-std::min(1.0f,float(GetTickCount64()-s.fade_start)/s.fade_ms)):s.gain;
            volume(s,e.start?s.gain:current);
        }
        // Streaming player56a8a0/56a8c0 likewise leaves these HRESULTs to the
        // device. Creation, initial upload and runtime Lock retain their checks.
        if(e.kind==AudioEvent::MusicPlay){s.playback->playing=1;if(s.sound)s.sound->Play(0,0,DSBPLAY_LOOPING);}
        if(e.kind==AudioEvent::MusicStop){s.playback->playing=0;if(s.sound)s.sound->Stop();}
        if(e.kind==AudioEvent::MusicFade){s.fade_ms=e.duration;s.fade_start=GetTickCount64();s.fade_gain=s.gain;}
    }
};
NativeMusic::NativeMusic(IDirectSound8* device):impl(new Impl(device)){}
NativeMusic::~NativeMusic(){}
void NativeMusic::process(const AudioEvent& e){impl->process(e);}
}
