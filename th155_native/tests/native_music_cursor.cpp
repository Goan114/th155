// Separate play/write cursors through original56d580 and the actual native
// music consumer. Synthetic PCM/COM decoder; no audio device or game startup.
#define NOMINMAX
#define DIRECTSOUND_VERSION 0x0800
#include "retail_image.h"
#include "../src/native_music.h"
#include <dsound.h>
#include <algorithm>
#include <atomic>
#include <cstring>
#include <stdexcept>
static_assert(_MSC_FULL_VER==190024210 && sizeof(void*)==4,"Original compiler required");
struct Buffer {
    void** table;
    std::atomic<unsigned> write{0},play_queries{0},write_queries{0},locks{0};
    std::atomic<HRESULT> query_result{S_OK};
    std::atomic<unsigned> rejected_queries{0};
    std::atomic<HRESULT> unlock_result{S_OK};
    std::atomic<unsigned> rejected_unlocks{0};
    unsigned last_offset=0;
    HRESULT stop_status=S_OK;
    std::vector<unsigned char> pcm=std::vector<unsigned char>(0x20000);
};
struct Device {void** table;Buffer* buffer;};
struct Decoder {void** table;unsigned reads=0;};
HRESULT WINAPI create(Device* d,LPCDSBUFFERDESC,LPDIRECTSOUNDBUFFER* out,LPUNKNOWN){*out=reinterpret_cast<LPDIRECTSOUNDBUFFER>(d->buffer);return S_OK;}
ULONG WINAPI release(Buffer*){return 0;}
HRESULT WINAPI position(Buffer* b,LPDWORD play,LPDWORD write){
    if(play){++b->play_queries;*play=0;}if(write){++b->write_queries;*write=b->write.load();}
    HRESULT result=b->query_result.load();if(FAILED(result))++b->rejected_queries;return result;
}
HRESULT WINAPI lock(Buffer* b,DWORD at,DWORD n,LPVOID* first,LPDWORD a,LPVOID* second,LPDWORD c,DWORD){
    if(at+n>b->pcm.size())return E_INVALIDARG;
    b->last_offset=at;++b->locks;*first=b->pcm.data()+at;*a=n;*second=nullptr;*c=0;return S_OK;
}
HRESULT WINAPI unlock(Buffer* b,LPVOID,DWORD,LPVOID,DWORD){
    HRESULT result=b->unlock_result.load();if(FAILED(result))++b->rejected_unlocks;return result;
}
HRESULT WINAPI play(Buffer*,DWORD,DWORD,DWORD){return S_OK;}
HRESULT WINAPI stop(Buffer* b){return b->stop_status;}
HRESULT WINAPI volume(Buffer*,LONG){return S_OK;}
unsigned __fastcall read(Decoder* d,void*,void* out,unsigned n){++d->reads;std::memset(out,0x3c,n);return n;}
int main(int argc,char** argv)try{
    bool failures=argc==3 && std::strcmp(argv[2],"--cursor-failures")==0;
    bool unlock_failures=argc==3 && std::strcmp(argv[2],"--unlock-failures")==0;
    if((argc!=2 && !failures && !unlock_failures) || !map_retail(argv[1]))return 2;
    void* table[23]={};table[2]=release;table[4]=position;table[11]=lock;
    table[12]=play;table[15]=volume;table[18]=stop;table[19]=unlock;
    void* device_table[11]={};device_table[3]=create;
    void* decoder_table[9]={};decoder_table[6]=read;Decoder decoder;decoder.table=decoder_table;
    Buffer original,native;original.table=native.table=table;Device device={device_table,&native};
    std::fill(original.pcm.begin(),original.pcm.begin()+0x8000,0x3c);
    unsigned ring[6]={unsigned(&original),0x20000,0x8000,DSBPLAY_LOOPING,0x8000,0};
    unsigned stream[18]={unsigned(ring)};unsigned player[2]={0,unsigned(stream)};
    auto refill=reinterpret_cast<unsigned(__thiscall*)(void*,void*)>(retail+0x16d580);
    auto original_stop=reinterpret_cast<void(__thiscall*)(void*)>(retail+0x16a8c0);
    th155::NativeMusic music(reinterpret_cast<IDirectSound8*>(&device));
    auto clip=std::make_shared<th155::AudioClip>();clip->channels=2;clip->loop_end=32;clip->pcm.assign(32*4,0x3c);
    auto status=std::make_shared<th155::MusicPlayback>();
    th155::AudioEvent load(th155::AudioEvent::MusicLoad);load.handle=1;load.clip=clip;load.playback=status;music.process(load);
    const unsigned initial_locks=native.locks.load();
    const unsigned initial_refills=status->refills.load();
    th155::AudioEvent begin(th155::AudioEvent::MusicPlay);begin.handle=1;music.process(begin);
    const unsigned cursors[]={0,0x3fff,0x4000,0x7fff,0x8000,0xc000,0x10000,0x14000,0x18000,0x1c000,0x1ffff,0,0x4000,0x2000,0x4000};
    unsigned steps=0,post_stop_refills=0;
    for(unsigned w:cursors){
        if(steps==5){
            original.stop_status=native.stop_status=E_FAIL;original_stop(player);
            th155::AudioEvent halt(th155::AudioEvent::MusicStop);halt.handle=1;music.process(halt);
            post_stop_refills=decoder.reads;
        }
        HRESULT result=(failures || unlock_failures) && steps>=3 && steps<8?E_FAIL:(failures || unlock_failures) && steps>=8 && steps<12?DSERR_BUFFERLOST:S_OK;
        original.query_result=native.query_result=failures?result:S_OK;
        original.unlock_result=native.unlock_result=unlock_failures?result:S_OK;
        original.write=w;native.write=w;
        // Exercise the actual worker, not just process()'s synchronous update.
        if((failures || unlock_failures) && (steps==3 || steps==8))Sleep(20);
        unsigned count=0;while(refill(ring,&decoder)){if(++count>8)return 3;}
        th155::AudioEvent settle(th155::AudioEvent::MusicVolume);settle.handle=1;settle.start=true;music.process(settle);
        if(native.play_queries || !native.write_queries || original.play_queries || !original.write_queries){
            std::fprintf(stderr,"cursor argument differs step%u write%u native_play_queries%u native_write_queries%u\n",steps,w,native.play_queries.load(),native.write_queries.load());return 4;
        }
        if(status->refills.load()!=decoder.reads+initial_refills || native.locks.load()!=initial_locks+original.locks.load() ||
           native.last_offset!=original.last_offset || native.pcm!=original.pcm){
            std::fprintf(stderr,"refill differs step%u write%u original%u native%u\n",steps,w,decoder.reads,status->refills.load());return 5;
        }
        ++steps;
    }
    if(decoder.reads<=post_stop_refills)return 6;
    if(failures && (!original.rejected_queries || !native.rejected_queries))return 8;
    if(unlock_failures && (!original.rejected_unlocks || !native.rejected_unlocks))return 9;
    std::printf("{\"passed\":true,\"steps\":%u,\"original_refills\":%u,\"native_incremental_refills\":%u,\"post_rejected_stop_refills\":%u,\"original_rejected_queries\":%u,\"native_rejected_queries\":%u,\"original_rejected_unlocks\":%u,\"native_rejected_unlocks\":%u,\"valid_cursor_supplied_even_on_error\":true,\"ring_pcm_equal\":true,\"write_cursor_only\":true,\"play_cursor_stationary\":true,\"audio_device_used\":false,\"instruction_patches\":false,\"game_startup\":false}\n",steps,decoder.reads,status->refills.load()-initial_refills,decoder.reads-post_stop_refills,original.rejected_queries.load(),native.rejected_queries.load(),original.rejected_unlocks.load(),native.rejected_unlocks.load());
}catch(const std::exception& e){std::fprintf(stderr,"%s\n",e.what());return 7;}
