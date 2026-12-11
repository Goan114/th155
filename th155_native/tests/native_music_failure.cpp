// Original streaming play/stop/volume against the real native
// music consumer. Controlled COM buffers stay stationary and use silent PCM.
#define NOMINMAX
#define DIRECTSOUND_VERSION 0x0800
#include "retail_image.h"
#include "../src/native_music.h"
#include <dsound.h>
#include <cstring>
#include <stdexcept>
static_assert(_MSC_FULL_VER==190024210 && sizeof(void*)==4,"Original compiler required");
struct Call {
    unsigned kind,a,b,c;
    bool operator==(const Call& x)const{return kind==x.kind && a==x.a && b==x.b && c==x.c;}
};
struct Buffer {
    void** table;
    HRESULT status=S_OK;
    unsigned releases=0;
    std::vector<unsigned char> pcm=std::vector<unsigned char>(0x20000);
    std::vector<Call> calls;
};
struct Device {void** table;Buffer* buffer;};
HRESULT WINAPI create(Device* device,LPCDSBUFFERDESC description,LPDIRECTSOUNDBUFFER* out,LPUNKNOWN){
    if(description->dwBufferBytes!=0x20000)return E_INVALIDARG;
    *out=reinterpret_cast<LPDIRECTSOUNDBUFFER>(device->buffer);return S_OK;
}
ULONG WINAPI release(Buffer* b){return ++b->releases;}
HRESULT WINAPI position(Buffer*,LPDWORD play,LPDWORD write){if(play)*play=0;if(write)*write=0;return S_OK;}
HRESULT WINAPI format(Buffer*,LPWAVEFORMATEX out,DWORD size,LPDWORD written){if(out)std::memset(out,0,size);if(written)*written=18;return S_OK;}
HRESULT WINAPI lock(Buffer* b,DWORD at,DWORD bytes,LPVOID* first,LPDWORD a,LPVOID* second,LPDWORD c,DWORD){
    if(at+bytes>b->pcm.size())return E_INVALIDARG;
    *first=b->pcm.data()+at;*a=bytes;*second=nullptr;*c=0;return S_OK;
}
HRESULT WINAPI unlock(Buffer*,LPVOID,DWORD,LPVOID,DWORD){return S_OK;}
HRESULT WINAPI play(Buffer* b,DWORD a,DWORD c,DWORD d){b->calls.push_back({1,a,c,d});return b->status;}
HRESULT WINAPI stop(Buffer* b){b->calls.push_back({2,0,0,0});return b->status;}
HRESULT WINAPI volume(Buffer* b,LONG n){b->calls.push_back({3,unsigned(n),0,0});return b->status;}
int main(int argc,char** argv)try{
    if(argc!=2 || !map_retail(argv[1]))return 2;
    void* table[23]={};table[2]=release;table[4]=position;table[5]=format;table[11]=lock;
    table[12]=play;table[15]=volume;table[18]=stop;table[19]=unlock;
    void* device_table[11]={};device_table[3]=create;
    Buffer original,native;original.table=native.table=table;Device device={device_table,&native};
    unsigned buffer_owner[4]={unsigned(&original),0,0,DSBPLAY_LOOPING};
    unsigned stream[18]={unsigned(buffer_owner)};stream[16]=stream[17]=0x3f800000;
    unsigned player[2]={0,unsigned(stream)};
    auto original_play=reinterpret_cast<void(__thiscall*)(void*)>(retail+0x16a8a0);
    auto original_stop=reinterpret_cast<void(__thiscall*)(void*)>(retail+0x16a8c0);
    auto original_volume=reinterpret_cast<void(__thiscall*)(void*,float)>(retail+0x16aa10);
    unsigned failed=0,steps=0;
    {
        th155::NativeMusic music(reinterpret_cast<IDirectSound8*>(&device));
        auto clip=std::make_shared<th155::AudioClip>();clip->channels=2;clip->loop_end=32;clip->pcm.resize(32*4);
        th155::AudioEvent load(th155::AudioEvent::MusicLoad);load.handle=1;load.clip=clip;load.playback=std::make_shared<th155::MusicPlayback>();music.process(load);
        struct Step{th155::AudioEvent::Kind kind;float gain;HRESULT status;};
        const Step plan[]={
            {th155::AudioEvent::MusicVolume,0,E_FAIL},
            {th155::AudioEvent::MusicPlay,0,E_FAIL},
            {th155::AudioEvent::MusicStop,0,DSERR_BUFFERLOST},
            {th155::AudioEvent::MusicPlay,0,DSERR_BUFFERLOST},
            {th155::AudioEvent::MusicStop,0,E_FAIL},
            {th155::AudioEvent::MusicPlay,0,S_OK},
            {th155::AudioEvent::MusicStop,0,S_OK}};
        for(const auto& step:plan){
            original.status=native.status=step.status;original.calls.clear();native.calls.clear();
            if(step.kind==th155::AudioEvent::MusicPlay)original_play(player);
            else if(step.kind==th155::AudioEvent::MusicStop)original_stop(player);
            else original_volume(player,step.gain);
            th155::AudioEvent event(step.kind);event.handle=1;event.gain=step.gain;event.start=true;music.process(event);
            if(original.calls!=native.calls || original.calls.size()!=1)return 4;
            if(FAILED(step.status))++failed;++steps;
        }
        // The same unchecked Stop appears at retail background completion
        // 56b1e9. Exercise the production fade-completion path as well.
        original.status=native.status=E_FAIL;original.calls.clear();native.calls.clear();
        original_stop(player);
        th155::AudioEvent fade(th155::AudioEvent::MusicFade);fade.handle=1;fade.duration=1;music.process(fade);
        Sleep(20);
        th155::AudioEvent settle(th155::AudioEvent::MusicVolume);settle.handle=1;settle.start=true;settle.gain=0;music.process(settle);
        if(original.calls!=native.calls || original.calls.size()!=1)return 7;
        ++steps;++failed;
    }
    if(native.releases!=1)return 5;
    std::printf("{\"passed\":true,\"steps\":%u,\"failed_mutations\":%u,\"releases\":%u,\"real_native_music_consumer\":true,\"buffer_cursor_stationary\":true,\"audio_device_used\":false,\"instruction_patches\":false,\"game_startup\":false}\n",steps,failed,native.releases);
}catch(const std::exception& e){std::fprintf(stderr,"%s\n",e.what());return 6;}
