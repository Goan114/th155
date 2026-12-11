// Original axis callback43c320 and actual NativeInput enumeration.
#define DIRECTINPUT_VERSION 0x0800
#include "retail_image.h"
#include <dinput.h>
#include "../src/native_xinput.h"
#include <cstring>
#include <vector>
#include <cstdio>
struct Device{void** table;bool keyboard=false;std::vector<DIPROPRANGE> requests;std::vector<unsigned> initialization;};struct Api{void** table;};
static Device key,native;static Api api;static unsigned mode=0;
static Device* target=&native;static unsigned enumeration_count=1,create_attempts=0;
static ULONG WINAPI release(void*){return 0;}
static HRESULT WINAPI simple(Device*){return S_OK;}
static HRESULT WINAPI read(Device*,DWORD bytes,LPVOID output){std::memset(output,0,bytes);return DIERR_NOTACQUIRED;}
static HRESULT WINAPI caps(Device* d,LPDIDEVCAPS p){if(d!=&key){d->initialization.push_back(3);d->initialization.push_back(p->dwSize);}p->dwButtons=12;return S_OK;}
static HRESULT WINAPI data(Device* d,LPCDIDATAFORMAT f){if(d!=&key){auto& a=d->initialization;a.insert(a.end(),{11,f->dwSize,f->dwObjSize,f->dwFlags,f->dwDataSize,f->dwNumObjs});}return d!=&key && mode==4?E_FAIL:S_OK;}
static HRESULT WINAPI cooperate(Device* d,HWND window,DWORD flags){if(d!=&key){d->initialization.push_back(13);d->initialization.push_back(reinterpret_cast<unsigned>(window));d->initialization.push_back(flags);}return d!=&key && mode==5?E_FAIL:S_OK;}
static HRESULT WINAPI property(Device* d,REFGUID kind,LPCDIPROPHEADER header){
    if(reinterpret_cast<ULONG_PTR>(&kind)!=4u)return E_INVALIDARG;
    d->requests.push_back(*reinterpret_cast<const DIPROPRANGE*>(header));
    if(header->dwHow!=DIPH_BYID)return E_INVALIDARG;
    return mode==1 && d->requests.size()==2?E_FAIL:S_OK;
}
static HRESULT WINAPI objects(Device* d,LPDIENUMDEVICEOBJECTSCALLBACKW callback,LPVOID context,DWORD flags){
    if(d!=&key){d->initialization.push_back(4);d->initialization.push_back(flags);}
    if(flags!=DIDFT_AXIS)return E_INVALIDARG;
    for(unsigned i=0;i<(mode==2?0u:3u);++i){DIDEVICEOBJECTINSTANCEW object={};object.dwSize=sizeof object;
        object.dwType=DIDFT_ABSAXIS|DIDFT_MAKEINSTANCE(i);if(!callback(&object,context))break;}
    return S_OK;
}
static HRESULT WINAPI create(Api*,REFGUID id,LPDIRECTINPUTDEVICE8W* out,LPUNKNOWN){if(IsEqualGUID(id,GUID_SysKeyboard)){*out=reinterpret_cast<LPDIRECTINPUTDEVICE8W>(&key);return S_OK;}++create_attempts;if(mode==6)return E_FAIL;*out=reinterpret_cast<LPDIRECTINPUTDEVICE8W>(target);return S_OK;}
static HRESULT WINAPI enumerate(Api*,DWORD,LPDIENUMDEVICESCALLBACKW callback,LPVOID context,DWORD){for(unsigned i=0;i<enumeration_count;++i){DIDEVICEINSTANCEW object={};object.dwSize=sizeof object;object.guidInstance.Data1=i;if(!callback(&object,context))break;}return S_OK;}
static HRESULT WINAPI factory(HINSTANCE,DWORD,REFIID,LPVOID* out,LPUNKNOWN){*out=&api;return S_OK;}
static HWND foreground(){return nullptr;}
static DWORD WINAPI no_state(DWORD,XINPUT_STATE*){return ERROR_DEVICE_NOT_CONNECTED;}
static DWORD WINAPI no_caps(DWORD,DWORD,XINPUT_CAPABILITIES*){return ERROR_DEVICE_NOT_CONNECTED;}
namespace th155 {static bool fixture_product(const GUID&){return false;}}
#define native_is_xinput_product fixture_product
#define DirectInput8Create factory
#define GetForegroundWindow foreground
#define XInputGetState no_state
#define XInputGetCapabilities no_caps
#include "../src/native_input.cpp"
#undef native_is_xinput_product
#undef DirectInput8Create
#undef GetForegroundWindow
#undef XInputGetState
#undef XInputGetCapabilities
static_assert(_MSC_FULL_VER==190024210 && sizeof(void*)==4,"Original compiler required");
int main(int argc,char** argv){
    if(argc!=2 || !map_retail(argv[1]))return 2;
    void* table[32]={};table[2]=release;table[3]=caps;table[4]=objects;table[6]=property;
    table[7]=table[8]=table[25]=simple;table[9]=read;table[11]=data;table[13]=cooperate;key.table=native.table=table;
    void* api_table[11]={};api_table[2]=release;api_table[3]=create;api_table[4]=enumerate;api.table=api_table;
    auto original=reinterpret_cast<BOOL(WINAPI*)(const DIDEVICEOBJECTINSTANCEW*,void*)>(retail+0x3c320);
    unsigned paired=0;
    for(mode=0;mode<3;++mode){
        Device expected;expected.table=table;
        objects(&expected,original,&expected,DIDFT_AXIS);native.requests.clear();
        th155::NativeInput input(reinterpret_cast<HWND>(0x10001));const auto& state=input.poll();
        if(state.pads.size()!=1 || expected.requests.size()!=native.requests.size() ||
           (!expected.requests.empty() && std::memcmp(expected.requests.data(),native.requests.data(),expected.requests.size()*sizeof(DIPROPRANGE)))){
            std::fprintf(stderr,"axis initialization differs mode%u original_requests%u native_requests%u retained_pads%u\n",mode,unsigned(expected.requests.size()),unsigned(native.requests.size()),unsigned(state.pads.size()));return 3;
        }
        ++paired;
    }
    std::printf("{\"passed\":true,\"paired_cases\":%u,\"full_DIPROPRANGE_requests_equal\":true,\"device_retained_after_axis_failure\":true,\"button_only_device_retained\":true,\"no_real_input_or_focus_access\":true,\"original_instruction_patches\":false,\"game_startup\":false}\n",paired);
    return 0;
}
