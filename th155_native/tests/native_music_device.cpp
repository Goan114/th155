#define NOMINMAX
#include "native_audio.h"
#include "native_music.h"
#include <cstdio>
#include <cstring>
#include <stdexcept>

void require(bool passed,const char* message){if(!passed)throw std::runtime_error(message);}
int main()try {
    // A short known PCM stream crosses many loop boundaries without waiting
    // for a two-minute retail track. The device stays muted throughout.
    auto clip=std::make_shared<th155::AudioClip>();clip->channels=2;clip->loop_start=441;clip->loop_end=882;
    clip->pcm.resize(4410*4);for(unsigned i=0;i<clip->pcm.size();++i)clip->pcm[i]=static_cast<unsigned char>(i*37+17);
    std::vector<unsigned char> copied(4000*4);th155::copy_music(*clip,800,4000,copied.data());
    for(unsigned i=0;i<4000;++i){unsigned frame=800+i;unsigned source=frame<882?frame:441+(frame-882)%441;
        require(!std::memcmp(copied.data()+i*4,clip->pcm.data()+source*4,4),"loop PCM boundary differs");}
    th155::AudioClip preview;preview.channels=2;preview.pcm={1,2,3,4,5,6,7,8};unsigned char tail[12];
    th155::copy_music(preview,1,3,tail);const unsigned char expected[]={5,6,7,8,0,0,0,0,0,0,0,0};
    require(!std::memcmp(tail,expected,12),"one-shot preview did not pad EOF with silence");
    {
        th155::NativeMusic offscreen(nullptr);auto status=std::make_shared<th155::MusicPlayback>();
        th155::AudioEvent load(th155::AudioEvent::MusicLoad);load.handle=0;load.clip=clip;load.playback=status;offscreen.process(load);load.clip.reset();
        th155::AudioEvent fade(th155::AudioEvent::MusicFade);fade.handle=0;fade.duration=1000;offscreen.process(fade);
        th155::AudioEvent release(th155::AudioEvent::MusicRelease);release.handle=0;offscreen.process(release);
        require(clip.use_count()==1,"offscreen music retained an inaudible fade clip");
    }
    HWND window=CreateWindowExW(0,L"STATIC",L"TH155 music verification",WS_POPUP,0,0,1,1,nullptr,nullptr,GetModuleHandleW(nullptr),nullptr);
    require(window!=nullptr,"cannot create hidden audio owner");
    auto state=std::make_shared<th155::MusicPlayback>();unsigned before,paused,resumed,loops;
    {
        th155::NativeAudio audio(window);th155::AudioEvents events;
        th155::AudioEvent load(th155::AudioEvent::MusicLoad);load.handle=1;load.clip=clip;load.playback=state;events.push_back(load);
        th155::AudioEvent volume(th155::AudioEvent::MusicVolume);volume.handle=1;volume.gain=0;volume.start=true;events.push_back(volume);
        th155::AudioEvent play(th155::AudioEvent::MusicPlay);play.handle=1;events.push_back(play);audio.process(events);
        Sleep(200);before=state->refills.load();loops=state->loops.load();require(before>1 && loops>0,"music worker did not advance or loop");
        th155::AudioEvent stop(th155::AudioEvent::MusicStop);stop.handle=1;audio.process({stop});paused=state->refills.load();
        Sleep(100);require(state->refills.load()==paused && state->playing.load()==0,"paused music advanced");
        audio.process({play});Sleep(160);resumed=state->refills.load();require(resumed>paused,"music did not resume");
        th155::AudioEvent fade(th155::AudioEvent::MusicFade);fade.handle=1;fade.duration=100;
        th155::AudioEvent release(th155::AudioEvent::MusicRelease);release.handle=1;audio.process({fade,release});
        require(state->playing.load()==1,"released music did not retain its background fade");Sleep(180);
        require(state->playing.load()==0,"background music fade did not finish");
    }
    DestroyWindow(window);
    std::printf("{\"passed\":true,\"device_muted\":true,\"loop_pcm_frames_checked\":4000,\"one_shot_eof_zero_padded\":true,\"offscreen_released_fade_clip\":true,\"refills_before_pause\":%u,\"refills_while_paused\":%u,\"refills_after_resume\":%u,\"observed_loops\":%u,\"released_background_fade_completed\":true,\"retail_mix_pcm_equal\":false}\n",before,paused,resumed,loops);
    return 0;
}catch(const std::exception& e){std::fprintf(stderr,"%s\n",e.what());return 1;}
