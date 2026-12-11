// Original SE methods versus real native VM events and the production buffer
// dispatcher. Controlled COM buffers fail without using an audio device.
#define DIRECTSOUND_VERSION 0x0800
#include "retail_image.h"
#include "../src/native_audio_vm.h"
#include "../src/native_sound_event.h"
#include <squirrel.h>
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
    HRESULT status=E_FAIL;
    unsigned formats=0;
    std::vector<Call> calls;
    HRESULT SetCurrentPosition(DWORD n){calls.push_back({1,n,0,0});return status;}
    HRESULT Play(DWORD a,DWORD b,DWORD c){calls.push_back({2,a,b,c});return status;}
    HRESULT SetVolume(LONG n){calls.push_back({3,unsigned(n),0,0});return status;}
};
HRESULT WINAPI format(Buffer* b,LPWAVEFORMATEX out,DWORD size,LPDWORD written){
    ++b->formats;if(out)std::memset(out,0,size);if(written)*written=18;return S_OK;
}
HRESULT WINAPI seek(Buffer* b,DWORD n){return b->SetCurrentPosition(n);}
HRESULT WINAPI play(Buffer* b,DWORD a,DWORD c,DWORD d){return b->Play(a,c,d);}
HRESULT WINAPI volume(Buffer* b,LONG n){return b->SetVolume(n);}
void method(HSQUIRRELVM vm,const char* name){
    sq_pushroottable(vm);sq_pushstring(vm,"NativeAudioHost",-1);sq_get(vm,-2);
    sq_pushstring(vm,name,-1);sq_get(vm,-2);sq_push(vm,-2);
}
void invoke(HSQUIRRELVM vm,SQInteger count,bool result=false){if(SQ_FAILED(sq_call(vm,count,result,SQTrue)))throw std::runtime_error("native audio VM call failed");}
int main(int argc,char** argv)try{
    if(argc!=3 || !map_retail(argv[1]))return 2;
    void* table[23]={};table[5]=format;table[12]=play;table[13]=seek;table[15]=volume;
    Buffer original,native;original.table=native.table=table;
    unsigned owner[4]={unsigned(&original),0,0,0},player[6]={0,unsigned(owner),0,0x3f800000,0x3f800000,0};
    typedef void(__thiscall* OriginalPlay)(void*,bool);
    typedef void(__thiscall* OriginalVolume)(void*,float);
    auto original_play=reinterpret_cast<OriginalPlay>(retail+0x75c40);
    auto original_volume=reinterpret_cast<OriginalVolume>(retail+0x16a110);
    auto vm=sq_open(64);sq_pushroottable(vm);NativeAudioVM::register_api(vm);sq_settop(vm,0);
    method(vm,"Open");sq_pushstring(vm,argv[2],-1);invoke(vm,2,true);
    HSQOBJECT handle;sq_getstackobj(vm,-1,&handle);sq_addref(vm,&handle);sq_settop(vm,0);
    th155::AudioEvents events;NativeAudioVM::take_events(events); // reset/load only
    th155::NativeAudioStats counters;
    unsigned clock=3,requests=0,failed_calls=0;
    struct Step{unsigned tick;bool set_volume,cue;HRESULT status;};
    const Step steps[]={{3,true,false,E_FAIL},{3,false,true,E_FAIL},{4,false,true,DSERR_BUFFERLOST},
        {5,false,false,E_FAIL},{6,false,true,DSERR_BUFFERLOST},{6,true,false,E_FAIL},
        {9,false,false,S_OK},{10,false,true,S_OK}};
    for(const auto& step:steps){
        while(clock<step.tick){NativeAudioVM::advance_clock();++clock;}
        *reinterpret_cast<unsigned*>(retail+0x4db004)=clock;
        original.status=native.status=step.status;original.calls.clear();native.calls.clear();
        if(step.set_volume){
            original_volume(player,0.f);method(vm,"Volume");sq_pushobject(vm,handle);sq_pushfloat(vm,0);invoke(vm,3);
        }else{
            ++requests;original_play(player,step.cue);method(vm,"Play");sq_pushobject(vm,handle);sq_pushbool(vm,step.cue?SQTrue:SQFalse);invoke(vm,3);
        }
        sq_settop(vm,0);NativeAudioVM::take_events(events);
        for(const auto& e:events){if(e.kind!=th155::AudioEvent::Play && e.kind!=th155::AudioEvent::Volume)return 3;th155::native_sound_event(&native,e,counters);}
        if(original.calls!=native.calls)return 4;
        if(FAILED(step.status))failed_calls+=unsigned(original.calls.size());
        method(vm,"State");sq_pushobject(vm,handle);invoke(vm,2,true);sq_pushinteger(vm,3);sq_get(vm,-2);SQInteger last;sq_getinteger(vm,-1,&last);sq_settop(vm,0);
        if(unsigned(last)!=player[5])return 5;
    }
    if(counters.requests!=requests || counters.starts!=3 || counters.seeks!=4 || counters.volume_updates!=2)return 6;
    sq_release(vm,&handle);sq_close(vm);
    std::printf("{\"passed\":true,\"steps\":8,\"failed_buffer_calls\":%u,\"play_requests\":%u,\"play_attempts\":%u,\"seek_attempts\":%u,\"volume_attempts\":%u,\"native_VM_events\":true,\"original_play_clock_matches\":true,\"audio_device_used\":false,\"instruction_patches\":false,\"game_startup\":false}\n",failed_calls,counters.requests,counters.starts,counters.seeks,counters.volume_updates);
}catch(const std::exception& e){std::fprintf(stderr,"%s\n",e.what());return 7;}
