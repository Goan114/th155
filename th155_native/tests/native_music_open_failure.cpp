// Original Open facade with a forced lower-level failure, then the production
// audio adapter/current VM and original sound.nut against read-only assets.
#include "retail_image.h"
#include "../src/native_audio_vm.h"
#include <sqstdio.h>
#include <sqstdaux.h>
#include <direct.h>
#include <cstring>
#include <fstream>
#include <iterator>
#include <stdexcept>
static_assert(_MSC_FULL_VER==190024210 && sizeof(void*)==4,"Original compiler required");
static unsigned failed_opens=0;
static bool __fastcall fail_open(void*,void*,const char*,unsigned,unsigned){++failed_opens;return false;}
static SQInteger load(HSQUIRRELVM v){
    const SQChar* path;sq_getstring(v,2,&path);
    if(SQ_FAILED(sqstd_loadfile(v,path[0]=='/'?path+1:path,SQTrue)))return sq_throwerror(v,"fixture asset load failed");return 1;
}
static SQInteger run_file(HSQUIRRELVM v){
    if(load(v)<0)return SQ_ERROR;sq_pushroottable(v);
    if(SQ_FAILED(sq_call(v,1,SQTrue,SQTrue)))return sq_throwerror(v,"fixture asset execution failed");return 1;
}
static void run(HSQUIRRELVM v,const std::string& text,const char* name){
    if(SQ_FAILED(sq_compilebuffer(v,text.data(),SQInteger(text.size()),name,SQTrue)))throw std::runtime_error("fixture compilation failed");
    sq_pushroottable(v);if(SQ_FAILED(sq_call(v,1,SQFalse,SQTrue))){
        sq_getlasterror(v);const SQChar* error=nullptr;sq_getstring(v,-1,&error);
        throw std::runtime_error(std::string(name)+": "+(error?error:"non-string VM error"));
    }
    sq_settop(v,0);
}
int main(int argc,char** argv)try{
    if(argc!=4 || !map_retail(argv[1]))return 2;
    // Only this lower-level routine is replaced in the private image. The
    // public56a4d0 failure branch and ownership behavior execute unchanged.
    auto hook=retail+0x16a680;hook[0]=0xe9;*reinterpret_cast<int*>(hook+1)=reinterpret_cast<unsigned char*>(fail_open)-(hook+5);
    auto original_open=reinterpret_cast<bool(__thiscall*)(void*,const char*,unsigned,unsigned)>(retail+0x16a4d0);
    for(unsigned owner:{0u,0x12345678u}){
        unsigned player[11]={0,owner,0,0,0,0,0,0,0,0,0},before[11];std::memcpy(before,player,sizeof player);
        if(original_open(player,"__th155_missing_open_fixture__.ogg",0,0) || std::memcmp(player,before,sizeof player))return 3;
    }
    std::ifstream stream(argv[3],std::ios::binary);if(!stream)return 2;
    const std::string host((std::istreambuf_iterator<char>(stream)),{});
    if(_chdir(argv[2]))return 2;
    auto vm=sq_open(128);sqstd_seterrorhandlers(vm);
    sq_pushroottable(vm);NativeAudioVM::register_api(vm);
    sq_pushstring(vm,"loadfile",-1);sq_newclosure(vm,load,0);sq_newslot(vm,-3,SQFalse);
    sq_pushstring(vm,"dofile",-1);sq_newclosure(vm,run_file,0);sq_newslot(vm,-3,SQFalse);sq_settop(vm,0);
    run(vm,R"(
        ::manbow <- {LoadCSVtoTable=function(path,table){return false;}};
        ::NativeReplayHost <- {Readable=function(path){return path=="music-files.nut";}};
        ::PlaySE <- function(id){};
        ::NativeAudioPlay <- function(id){};
        ::replay <- {PLAY=1,GetState=function(){return 1;}};
    )","bootstrap");
    run(vm,host,"production audio_host");
    run(vm,R"(
        local missing="__th155_missing_open_fixture__.ogg";
        local fresh=manbow.StreamingSoundPlayer();
        if(fresh.Open(missing)!=false)throw "fresh unknown Open must return false";
        sound.PlayBGM(101);
        local old=sound.bgm.playing;
        if(old==null)throw "valid original BGM entry did not open";
        local oldHandle=old.handle,position=old.GetPos();
        if(old.Open(missing)!=false || old.handle!=oldHandle || old.GetPos()!=position)
            throw "failed Open replaced existing handle or position";
        local row=sound.bgm.data[101],filename=row.filename;
        row.filename=missing;sound.current_bgm_index=-1;
        sound.PlayBGM(101);
        if(sound.bgm.playing!=old)throw "original PlayBGM replaced old player on failure";
        sound.bgm.play_next=null;sound.current_bgm_index=-1;
        sound.PreLoadBGM(101);
        if(sound.bgm.play_next!=null || sound.bgm.playing!=old)
            throw "original failed preload altered players";
        row.filename=filename;sound.current_bgm_index=-1;
        sound.PlayBGM(101);
        if(sound.bgm.playing==null || sound.bgm.playing==old)
            throw "valid PlayBGM did not recover after failure";
        sound.StopBGM(0);
    )","unknown BGM Open and original sound flow");
    th155::AudioEvents events;NativeAudioVM::take_events(events);unsigned music_loads=0,plays=0;
    for(const auto& event:events){if(event.kind==th155::AudioEvent::MusicLoad)++music_loads;if(event.kind==th155::AudioEvent::MusicPlay)++plays;}
    if(music_loads!=2 || plays!=2 || failed_opens!=2)return 4;
    sq_close(vm);NativeAudioVM::take_events(events);
    std::printf("{\"passed\":true,\"original_forced_lower_open_failures\":%u,\"fresh_unknown_returns_false\":true,\"failed_reopen_preserves_handle_and_position\":true,\"original_PlayBGM_and_PreLoadBGM_executed\":true,\"valid_music_loads\":%u,\"valid_music_play_requests\":%u,\"recovered_after_failure\":true,\"original_private_instruction_hook\":true,\"native_audio_VM_used\":true,\"audio_device_used\":false,\"game_startup\":false}\n",failed_opens,music_loads,plays);
}catch(const std::exception& e){std::fprintf(stderr,"%s\n",e.what());return 5;}
