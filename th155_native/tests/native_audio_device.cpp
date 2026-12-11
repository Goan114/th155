#include "native_audio.h"
#include <cstdio>
#include <cstring>
#include <stdexcept>

int main(int argc,char** argv)try {
    if(argc!=3)return 2;
    HWND window=CreateWindowExW(0,L"STATIC",L"TH155 audio verification",WS_POPUP,0,0,1,1,nullptr,nullptr,GetModuleHandleW(nullptr),nullptr);
    if(!window)throw std::runtime_error("Cannot create hidden audio test owner");
    th155::NativeAudioStats stats;
    {
        th155::NativeAudio audio(window);th155::AudioEvents events;
        for(int i=1;i<3;++i) {
            FILE* f=std::fopen(argv[i],"rb");if(!f)return 2;
            fseek(f,0,SEEK_END);long bytes=ftell(f);rewind(f);std::vector<unsigned char> data(bytes);
            bool ok=fread(data.data(),1,data.size(),f)==data.size();fclose(f);
            if(!ok || bytes<27 || memcmp(data.data(),"TFWA\0",5))return 2;
            th155::AudioEvent load(th155::AudioEvent::Load);load.handle=i-1;load.clip=std::make_shared<th155::AudioClip>();
            load.clip->path=argv[i];load.clip->channels=data[7];load.clip->pcm.assign(data.begin()+27,data.end());events.push_back(load);
            th155::AudioEvent volume(th155::AudioEvent::Volume);volume.handle=i-1;volume.attenuation=-10000;events.push_back(volume);
            th155::AudioEvent play(th155::AudioEvent::Play);play.handle=i-1;play.cue=play.start=true;events.push_back(play);
        }
        audio.process(events);Sleep(32);stats=audio.stats();
    }
    DestroyWindow(window);
    std::printf("{\"device_active\":%s,\"players\":%u,\"pcm_bytes\":%u,\"starts\":%u,\"muted_device_probe\":true,\"audible_output_compared\":false}\n",stats.device?"true":"false",stats.players,stats.pcm_bytes,stats.starts);
    return stats.device && stats.players==2 && stats.starts==2?0:1;
}catch(const std::exception& e){std::fprintf(stderr,"%s\n",e.what());return 1;}
