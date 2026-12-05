#include "native_audio_vm.h"
#include "native_asset_io.h"
#include <cstdio>
#include <cstring>
#include <cmath>
#include <stdexcept>
#include <algorithm>
#include <map>

namespace NativeAudioVM {
namespace {
struct Player {std::shared_ptr<th155::AudioClip> clip;std::shared_ptr<th155::MusicPlayback> music;unsigned last=0;float volume=1;int attenuation=0;};
std::map<unsigned,Player> players;
std::map<std::string,std::weak_ptr<th155::AudioClip>> musicCache;
unsigned nextHandle=0;
static char tag;
th155::AudioEvents pending;
// Calibrated battle entry is already beyond retail's initial two-tick gate.
unsigned clock=3,requests=0,starts=0,seeks=0;
SQInteger release(SQUserPointer data,SQInteger) {
    const unsigned id=*static_cast<unsigned*>(data);
    auto it=players.find(id);
    if(it!=players.end()){th155::AudioEvent e(it->second.music?th155::AudioEvent::MusicRelease:th155::AudioEvent::Release);e.handle=id;players.erase(it);pending.push_back(std::move(e));}
    return 0;
}
unsigned handle(HSQUIRRELVM vm,SQInteger index) {
    SQUserPointer pointer,kind;
    if(SQ_FAILED(sq_getuserdata(vm,index,&pointer,&kind)) || kind!=&tag)throw std::runtime_error("invalid native sound handle");
    return *static_cast<unsigned*>(pointer);
}
unsigned word(const unsigned char* p){return p[0]|unsigned(p[1])<<8|unsigned(p[2])<<16|unsigned(p[3])<<24;}
unsigned half(const unsigned char* p){return p[0]|unsigned(p[1])<<8;}
SQInteger open(HSQUIRRELVM vm) {
    const SQChar* path;sq_getstring(vm,2,&path);FILE* f=native_asset_fopen(path,"rb");
    if(!f)return sq_throwerror(vm,"missing prepared sound");
    fseek(f,0,SEEK_END);long size=ftell(f);rewind(f);std::vector<unsigned char> bytes(size>0?size:0);
    bool ok=size>=27 && fread(bytes.data(),1,bytes.size(),f)==bytes.size();fclose(f);
    unsigned channels=ok?half(bytes.data()+7):0;
    unsigned rate=ok?word(bytes.data()+9):0,bits=ok?half(bytes.data()+19):0;
    unsigned alignment=channels*bits/8;
    if(!ok || memcmp(bytes.data(),"TFWA\0",5) || half(bytes.data()+5)!=1 || (channels!=1 && channels!=2) ||
        !rate || (bits!=8 && bits!=16 && bits!=24 && bits!=32) || word(bytes.data()+13)!=rate*alignment || half(bytes.data()+17)!=alignment ||
        half(bytes.data()+21)!=0 || word(bytes.data()+23)!=bytes.size()-27 || (bytes.size()-27)%alignment)
        return sq_throwerror(vm,"unsupported prepared SE PCM");
    Player player;player.clip=std::make_shared<th155::AudioClip>();player.clip->path=path;player.clip->channels=channels;
    player.clip->rate=rate;player.clip->bits=bits;
    player.clip->pcm.assign(bytes.begin()+27,bytes.end());unsigned id=nextHandle++;players.emplace(id,player);
    th155::AudioEvent e(th155::AudioEvent::Load);e.handle=id;e.clock=clock;e.clip=player.clip;pending.push_back(std::move(e));
    *static_cast<unsigned*>(sq_newuserdata(vm,sizeof(unsigned)))=id;sq_settypetag(vm,-1,&tag);sq_setreleasehook(vm,-1,release);return 1;
}
SQInteger volume(HSQUIRRELVM vm) {
    unsigned id=handle(vm,2);SQFloat gain;sq_getfloat(vm,3,&gain);
    players.at(id).volume=gain;
    th155::AudioEvent e(th155::AudioEvent::Volume);e.handle=id;e.clock=clock;
    // Retail56a110: threshold.002,scalar log10*3322,binary32 then truncate.
    e.attenuation=gain<=.002f?-10000:std::max(-10000,std::min(0,int(log10f(gain)*3322.0f)));
    players.at(id).attenuation=e.attenuation;
    pending.push_back(std::move(e));return 0;
}
SQInteger play(HSQUIRRELVM vm) {
    unsigned id=handle(vm,2);SQBool cue;sq_getbool(vm,3,&cue);
    Player& p=players.at(id);th155::AudioEvent e(th155::AudioEvent::Play);e.handle=id;e.clock=clock;e.cue=cue!=0;
    e.start=p.last+2<clock;if(e.start){p.last=clock;++starts;}if(e.cue)++seeks;++requests;
    pending.push_back(std::move(e));return 0;
}
SQInteger musicOpen(HSQUIRRELVM vm) {
    const SQChar* path;sq_getstring(vm,2,&path);auto clip=musicCache[path].lock();
    if(!clip) {
        FILE* f=native_asset_fopen(path,"rb");if(!f)return sq_throwerror(vm,"missing prepared BGM");
        unsigned char header[24];bool ok=fread(header,1,sizeof header,f)==sizeof header;
        unsigned frames=ok?word(header+12):0,start=ok?word(header+16):0,end=ok?word(header+20):0;
        if(!ok || memcmp(header,"TMBG",4) || word(header+4)!=44100 || word(header+8)!=2 || (end?start>=end:start!=0) || end>frames || !frames || frames>44100*60*30){fclose(f);return sq_throwerror(vm,"invalid prepared BGM PCM");}
        clip=std::make_shared<th155::AudioClip>();clip->path=path;clip->channels=2;clip->loop_start=start;clip->loop_end=end;clip->pcm.resize(size_t(frames)*4);
        ok=fread(clip->pcm.data(),1,clip->pcm.size(),f)==clip->pcm.size() && fgetc(f)==EOF;fclose(f);
        if(!ok)return sq_throwerror(vm,"truncated prepared BGM PCM");musicCache[path]=clip;
    }
    Player p;p.clip=clip;p.music=std::make_shared<th155::MusicPlayback>();
    // Retail Open56a680 calls56aba0/56d580 once before returning:one16KiB
    // stereo PCM block is already decoded when OP.Initialize queries GetPos.
    const unsigned initial=4096,total=unsigned(clip->pcm.size()/4);
    const unsigned decoded=clip->loop_end && initial>=clip->loop_end?
        clip->loop_start+(initial-clip->loop_end)%(clip->loop_end-clip->loop_start):std::min(initial,total);
    p.music->position=float(decoded)/clip->rate;
    unsigned id=nextHandle++;players.emplace(id,p);
    th155::AudioEvent e(th155::AudioEvent::MusicLoad);e.handle=id;e.clip=clip;e.playback=p.music;pending.push_back(std::move(e));
    *static_cast<unsigned*>(sq_newuserdata(vm,sizeof(unsigned)))=id;sq_settypetag(vm,-1,&tag);sq_setreleasehook(vm,-1,release);return 1;
}
SQInteger musicCommand(HSQUIRRELVM vm) {
    unsigned id=handle(vm,2);const SQChar* command;sq_getstring(vm,3,&command);
    if(strcmp(command,"play") && strcmp(command,"stop") && strcmp(command,"fade"))return sq_throwerror(vm,"invalid music command");
    th155::AudioEvent::Kind kind=!strcmp(command,"play")?th155::AudioEvent::MusicPlay:!strcmp(command,"stop")?th155::AudioEvent::MusicStop:th155::AudioEvent::MusicFade;
    th155::AudioEvent e(kind);e.handle=id;
    if(kind==th155::AudioEvent::MusicFade){SQInteger duration;sq_getinteger(vm,4,&duration);if(duration<=0)return sq_throwerror(vm,"invalid music fade duration");e.duration=unsigned(duration);}
    pending.push_back(std::move(e));return 0;
}
SQInteger musicVolume(HSQUIRRELVM vm) {
    unsigned id=handle(vm,2);SQFloat gain,parent;SQBool local;sq_getfloat(vm,3,&gain);sq_getfloat(vm,4,&parent);sq_getbool(vm,5,&local);
    th155::AudioEvent e(th155::AudioEvent::MusicVolume);e.handle=id;e.gain=gain;e.parent_gain=parent;e.start=local!=0;pending.push_back(std::move(e));return 0;
}
SQInteger musicPosition(HSQUIRRELVM vm){auto p=players.at(handle(vm,2)).music;sq_pushfloat(vm,p->position.load());return 1;}
SQInteger musicState(HSQUIRRELVM vm) {
    auto& p=players.at(handle(vm,2));sq_newarray(vm,0);
    sq_pushstring(vm,p.clip->path.c_str(),-1);sq_arrayappend(vm,-2);sq_pushfloat(vm,p.music->position.load());sq_arrayappend(vm,-2);
    sq_pushinteger(vm,p.music->playing.load());sq_arrayappend(vm,-2);sq_pushinteger(vm,p.music->loops.load());sq_arrayappend(vm,-2);
    sq_pushinteger(vm,p.music->refills.load());sq_arrayappend(vm,-2);return 1;
}
SQInteger stats(HSQUIRRELVM vm) {
    sq_newtable(vm);
    const char* keys[]={"players","clock","requests","starts","seeks","loaded_total"};
    const unsigned values[]={unsigned(players.size()),clock,requests,starts,seeks,nextHandle};
    for(unsigned i=0;i<6;++i){sq_pushstring(vm,keys[i],-1);sq_pushinteger(vm,values[i]);sq_newslot(vm,-3,SQFalse);}return 1;
}
SQInteger state(HSQUIRRELVM vm) {
    unsigned id=handle(vm,2);const auto& p=players.at(id);sq_newarray(vm,0);
    sq_pushinteger(vm,id);sq_arrayappend(vm,-2);sq_pushfloat(vm,p.volume);sq_arrayappend(vm,-2);
    sq_pushinteger(vm,p.attenuation);sq_arrayappend(vm,-2);sq_pushinteger(vm,p.last);sq_arrayappend(vm,-2);
    sq_pushinteger(vm,p.clip->channels);sq_arrayappend(vm,-2);sq_pushstring(vm,p.clip->path.c_str(),-1);sq_arrayappend(vm,-2);return 1;
}
void method(HSQUIRRELVM vm,const char* name,SQFUNCTION f,int n,const char* mask) {
    sq_pushstring(vm,name,-1);sq_newclosure(vm,f,0);sq_setparamscheck(vm,n,mask);sq_newslot(vm,-3,SQFalse);
}
}
void register_api(HSQUIRRELVM vm) {
    players.clear();musicCache.clear();pending.clear();pending.emplace_back(th155::AudioEvent::Reset);clock=3;requests=starts=seeks=nextHandle=0;
    sq_pushstring(vm,"NativeAudioHost",-1);sq_newtable(vm);
    method(vm,"Open",open,2,".s");method(vm,"Volume",volume,3,".un");method(vm,"Play",play,3,".ub");method(vm,"Stats",stats,1,".");method(vm,"State",state,2,".u");
    method(vm,"MusicOpen",musicOpen,2,".s");method(vm,"MusicCommand",musicCommand,-3,".us");
    method(vm,"MusicVolume",musicVolume,5,".unnb");method(vm,"MusicPosition",musicPosition,2,".u");method(vm,"MusicState",musicState,2,".u");
    sq_newslot(vm,-3,SQFalse);
}
void advance_clock(){++clock;}
void take_events(th155::AudioEvents& events){events.clear();events.swap(pending);}
}
