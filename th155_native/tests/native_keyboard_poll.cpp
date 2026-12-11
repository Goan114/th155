// Actual production NativeInput, with compile-time test replacements for the
// DirectInput factory and foreground query only. No real keyboard/focus access.
#define DIRECTINPUT_VERSION 0x0800
#include "retail_image.h"
#include <dinput.h>
#include "../src/native_xinput.h"
#include <cstring>
#include <string>
#include <vector>
#include <cstdio>
struct Keyboard {
    void** table;HRESULT status=S_OK;bool recover=false;
    unsigned char keys[256]={};std::string calls;
    DWORD cooperation=0;HWND window=nullptr;DWORD format[5]={};
};
struct Api {void** table;};
static Keyboard* current=nullptr;static Api api;
static bool foreground=true;
static HWND owner=reinterpret_cast<HWND>(0x10001);
static ULONG WINAPI release(void*){return 0;}
static HRESULT WINAPI unacquire(Keyboard*){return S_OK;}
static HRESULT WINAPI acquire(Keyboard* k){k->calls+='A';if(k->recover)k->status=S_OK;return S_OK;}
static HRESULT WINAPI get_state(Keyboard* k,DWORD bytes,LPVOID out){
    k->calls+='R';if(bytes!=256)return E_INVALIDARG;
    // A failed driver may have partially written the destination. Retail
    // explicitly clears all256 bytes after failure regardless of its contents.
    std::memcpy(out,k->keys,256);return k->status;
}
static HRESULT WINAPI data_format(Keyboard* k,LPCDIDATAFORMAT f){k->format[0]=f->dwSize;k->format[1]=f->dwObjSize;k->format[2]=f->dwFlags;k->format[3]=f->dwDataSize;k->format[4]=f->dwNumObjs;return S_OK;}
static HRESULT WINAPI cooperation(Keyboard* k,HWND window,DWORD flags){k->window=window;k->cooperation=flags;return S_OK;}
static HRESULT WINAPI create_device(Api*,REFGUID,LPDIRECTINPUTDEVICE8W* out,LPUNKNOWN){*out=reinterpret_cast<LPDIRECTINPUTDEVICE8W>(current);return S_OK;}
static HRESULT WINAPI enumerate(Api*,DWORD,LPDIENUMDEVICESCALLBACKW,LPVOID,DWORD){return S_OK;}
static HRESULT WINAPI fixture_create(HINSTANCE,DWORD,REFIID,LPVOID* out,LPUNKNOWN){*out=&api;return S_OK;}
static HWND fixture_foreground(){return foreground?owner:nullptr;}
static DWORD WINAPI no_xinput(DWORD,XINPUT_STATE*){return ERROR_DEVICE_NOT_CONNECTED;}
static DWORD WINAPI no_xinput_caps(DWORD,DWORD,XINPUT_CAPABILITIES*){return ERROR_DEVICE_NOT_CONNECTED;}
namespace th155 {static bool fixture_product(const GUID&){return false;}}
#define native_is_xinput_product fixture_product
#define XInputGetState no_xinput
#define XInputGetCapabilities no_xinput_caps
#define DirectInput8Create fixture_create
#define GetForegroundWindow fixture_foreground
#include "../src/native_input.cpp"
#undef DirectInput8Create
#undef GetForegroundWindow
#undef native_is_xinput_product
#undef XInputGetState
#undef XInputGetCapabilities
static_assert(_MSC_FULL_VER==190024210 && sizeof(void*)==4,"Original compiler required");
int main(int argc,char** argv){
    if(argc!=2 || !map_retail(argv[1]))return 2;
    void* table[32]={};table[2]=release;table[7]=acquire;table[8]=unacquire;table[9]=get_state;table[11]=data_format;table[13]=cooperation;
    void* api_table[11]={};api_table[2]=release;api_table[3]=create_device;api_table[4]=enumerate;api.table=api_table;
    Keyboard original,native;original.table=native.table=table;current=&original;
    *reinterpret_cast<void**>(retail+0x4daecc)=nullptr;
    *reinterpret_cast<void**>(retail+0x4daeec)=&api;
    *reinterpret_cast<HWND*>(retail+0x4dad30)=owner;
    const bool initialized=reinterpret_cast<bool(__cdecl*)()>(retail+0x3b7f0)();
    const bool original_initial_acquire=original.calls=="A";
    current=&native;
    auto original_poll=reinterpret_cast<void(__cdecl*)()>(retail+0x3b850);
    th155::NativeInput input(owner);const bool acquired_during_initialization=native.calls=="A";
    unsigned masks=0,sequences=0,paired=0;std::vector<unsigned> bad_masks,bad_sequences;
    for(unsigned step=0;step<6;++step){
        original.calls.clear();native.calls.clear();
        std::memset(original.keys,0,256);std::memset(native.keys,0,256);
        original.status=native.status=S_OK;original.recover=native.recover=false;
        if(step<3){original.keys[28]=native.keys[28]=128;
            if(step==1)original.keys[56]=native.keys[56]=128;
            if(step==2)original.keys[184]=native.keys[184]=1;
        }else{original.keys[44]=native.keys[44]=128;
            if(step==3){original.status=native.status=DIERR_INPUTLOST;original.recover=native.recover=true;}
            if(step==5)original.status=native.status=E_FAIL;
        }
        original_poll();const auto& raw=input.poll();
        if(std::memcmp(retail+0x4daf00,raw.keys,256))bad_masks.push_back(step);else++masks;
        if(original.calls!=native.calls)bad_sequences.push_back(step);else++sequences;
        if(!raw.active || !raw.pads.empty())return 3;++paired;
    }
    // Loss of focus is enforced by DirectInput's foreground device contract,
    // not by skipping the provider and the independent XInput service.
    foreground=false;original.calls.clear();native.calls.clear();
    original.status=native.status=DIERR_NOTACQUIRED;original.recover=native.recover=false;
    original_poll();const auto& lost=input.poll();unsigned char zero[256]={};
    const bool foreground_guard=lost.active && native.calls==original.calls && native.calls=="RA" && !std::memcmp(lost.keys,zero,256) && !std::memcmp(retail+0x4daf00,lost.keys,256);
    const bool init_equal=initialized && original_initial_acquire && native.cooperation==original.cooperation && native.window==original.window && !std::memcmp(native.format,original.format,sizeof native.format);
    const bool passed=init_equal && acquired_during_initialization && masks==paired && sequences==paired && foreground_guard;
    std::printf("{\"passed\":%s,\"original_initialization_success\":%s,\"initialization_requests_equal\":%s,\"original_cooperative_flags\":%u,\"native_cooperative_flags\":%u,\"paired_steps\":%u,\"equal_keyboard_buffers\":%u,\"equal_read_acquire_sequences\":%u,\"initial_acquire\":%s,\"unfocused_failed_read_matches_original\":%s,\"no_real_input_or_focus_access\":true,\"original_instruction_patches\":false,\"game_startup\":false,\"mask_mismatch_steps\":[",passed?"true":"false",initialized?"true":"false",init_equal?"true":"false",original.cooperation,native.cooperation,paired,masks,sequences,acquired_during_initialization?"true":"false",foreground_guard?"true":"false");
    for(unsigned i=0;i<bad_masks.size();++i)std::printf("%s%u",i?",":"",bad_masks[i]);
    std::printf("],\"sequence_mismatch_steps\":[");for(unsigned i=0;i<bad_sequences.size();++i)std::printf("%s%u",i?",":"",bad_sequences[i]);std::puts("]}");
    return passed?0:4;
}
