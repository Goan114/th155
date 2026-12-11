// Capture original shared buffer creation43d970 and actual native BGM load.
// Creation deliberately fails after recording; no device or PCM is used.
#define NOMINMAX
#define DIRECTSOUND_VERSION 0x0800
#include "retail_image.h"
#include "../src/native_music.h"
#include <dsound.h>
#include <cstring>
#include <stdexcept>
static_assert(_MSC_FULL_VER==190024210 && sizeof(void*)==4,"Original compiler required");
struct Description {
    DSBUFFERDESC buffer={};WAVEFORMATEX format={};unsigned calls=0;
};
struct Device {void** table;Description* captured;};
HRESULT WINAPI create(Device* device,LPCDSBUFFERDESC input,LPDIRECTSOUNDBUFFER* out,LPUNKNOWN outer){
    if(outer || !input || input->dwSize!=sizeof(DSBUFFERDESC) || !input->lpwfxFormat)return E_INVALIDARG;
    ++device->captured->calls;device->captured->buffer=*input;device->captured->format=*input->lpwfxFormat;
    device->captured->buffer.lpwfxFormat=nullptr;*out=nullptr;return E_FAIL;
}
int main(int argc,char** argv)try{
    if(argc!=2 || !map_retail(argv[1]))return 2;
    void* table[11]={};table[3]=create;Description original,native;
    Device original_device={table,&original},native_device={table,&native};
    *reinterpret_cast<void**>(retail+0x4db00c)=&original_device;
    WAVEFORMATEX format={WAVE_FORMAT_PCM,2,44100,176400,4,16,0};
    void* output=nullptr;void* function=retail+0x3d970;HRESULT result;
    // The original helper receives out in ECX/format in EDX; its callers
    // clean the two stack words (bytes and decoder rate) themselves.
    __asm {
        lea ecx,output
        lea edx,format
        push 44100
        push 131072
        call function
        add esp,8
        mov result,eax
    }
    if(result!=E_FAIL || original.calls!=1 || original.buffer.dwFlags!=0x18088)return 3;
    {
        th155::NativeMusic music(reinterpret_cast<IDirectSound8*>(&native_device));
        th155::AudioEvent load(th155::AudioEvent::MusicLoad);load.handle=1;
        load.clip=std::make_shared<th155::AudioClip>();load.clip->channels=2;load.clip->pcm.resize(4);
        load.playback=std::make_shared<th155::MusicPlayback>();bool rejected=false;
        try{music.process(load);}catch(const std::runtime_error&){rejected=true;}
        if(!rejected || native.calls!=1)return 4;
    }
    if(std::memcmp(&original.buffer,&native.buffer,sizeof(DSBUFFERDESC)) ||
       std::memcmp(&original.format,&native.format,sizeof(WAVEFORMATEX))){
        std::fprintf(stderr,"description differs original_flags=0x%lx native_flags=0x%lx\n",original.buffer.dwFlags,native.buffer.dwFlags);return 5;
    }
    std::printf("{\"passed\":true,\"original_flags\":%lu,\"native_flags\":%lu,\"buffer_bytes\":%lu,\"format_equal\":true,\"complete_description_equal\":true,\"native_BGM_load_executed\":true,\"creation_deliberately_rejected\":true,\"original_instruction_patches\":false,\"audio_device_used\":false,\"game_startup\":false}\n",original.buffer.dwFlags,native.buffer.dwFlags,native.buffer.dwBufferBytes);
}catch(const std::exception& e){std::fprintf(stderr,"%s\n",e.what());return 6;}
