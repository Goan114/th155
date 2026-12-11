// Original43b930 normal DirectInput branch against actual NativeInput.
// Factory/foreground and COM/XInput providers are controlled test fixtures.
#define DIRECTINPUT_VERSION 0x0800
#include "retail_image.h"
#include <dinput.h>
#include "../src/native_xinput.h"
#include <cstring>
#include <string>
#include <cstdio>
struct Device {
    void** table;bool keyboard=false;HRESULT poll_status=S_OK,read_status=S_OK;
    DIJOYSTATE raw={};std::string calls;unsigned data_size=0;
};
struct Api {void** table;};
static Api api;static Device keyboard,native;
static HWND owner=reinterpret_cast<HWND>(0x10001);
static ULONG WINAPI release(void*){return 0;}
static HRESULT WINAPI unacquire(Device*){return S_OK;}
static HRESULT WINAPI acquire(Device* p){p->calls+='A';return S_OK;}
static HRESULT WINAPI poll(Device* p){p->calls+='P';return p->poll_status;}
static HRESULT WINAPI read(Device* p,DWORD n,LPVOID out){
    p->calls+='R';std::memset(out,0,n);
    if(!p->keyboard){if(n<sizeof(DIJOYSTATE))return E_INVALIDARG;std::memcpy(out,&p->raw,sizeof p->raw);}return p->read_status;
}
static HRESULT WINAPI caps(Device*,LPDIDEVCAPS out){out->dwButtons=12;return S_OK;}
static HRESULT WINAPI data(Device* p,LPCDIDATAFORMAT format){p->data_size=format->dwDataSize;return S_OK;}
static HRESULT WINAPI cooperate(Device*,HWND,DWORD){return S_OK;}
static HRESULT WINAPI property(Device*,REFGUID,LPCDIPROPHEADER){return S_OK;}
static HRESULT WINAPI objects(Device*,LPDIENUMDEVICEOBJECTSCALLBACKW callback,LPVOID context,DWORD){DIDEVICEOBJECTINSTANCEW object={};object.dwType=DIDFT_ABSAXIS;callback(&object,context);return S_OK;}
static HRESULT WINAPI create(Api*,REFGUID id,LPDIRECTINPUTDEVICE8W* out,LPUNKNOWN){
    *out=reinterpret_cast<LPDIRECTINPUTDEVICE8W>(IsEqualGUID(id,GUID_SysKeyboard)?&keyboard:&native);return S_OK;
}
static HRESULT WINAPI enumerate(Api*,DWORD,LPDIENUMDEVICESCALLBACKW callback,LPVOID context,DWORD){DIDEVICEINSTANCEW info={};info.dwSize=sizeof info;callback(&info,context);return S_OK;}
static HRESULT WINAPI factory(HINSTANCE,DWORD,REFIID,LPVOID* out,LPUNKNOWN){*out=&api;return S_OK;}
static HWND foreground(){return owner;}
static DWORD WINAPI absent_xinput(DWORD,void*){return ERROR_DEVICE_NOT_CONNECTED;}
static DWORD WINAPI native_absent_xinput(DWORD,XINPUT_STATE*){return ERROR_DEVICE_NOT_CONNECTED;}
static DWORD WINAPI native_absent_caps(DWORD,DWORD,XINPUT_CAPABILITIES*){return ERROR_DEVICE_NOT_CONNECTED;}
namespace th155 {static bool fixture_product(const GUID&){return false;}}
#define native_is_xinput_product fixture_product
#define XInputGetState native_absent_xinput
#define XInputGetCapabilities native_absent_caps
#define DirectInput8Create factory
#define GetForegroundWindow foreground
#include "../src/native_input.cpp"
#undef DirectInput8Create
#undef GetForegroundWindow
#undef native_is_xinput_product
#undef XInputGetState
#undef XInputGetCapabilities
static_assert(_MSC_FULL_VER==190024210 && sizeof(void*)==4,"Original compiler required");
int main(int argc,char** argv){
    if(argc!=2 || !map_retail(argv[1]))return 2;
    void* table[32]={};table[2]=release;table[3]=caps;table[4]=objects;table[6]=property;table[7]=acquire;
    table[8]=unacquire;table[9]=read;table[11]=data;table[13]=cooperate;table[25]=poll;
    void* api_table[11]={};api_table[2]=release;api_table[3]=create;api_table[4]=enumerate;api.table=api_table;
    Device original;original.table=keyboard.table=native.table=table;keyboard.keyboard=true;
    Device* original_devices[]={&original};th155::NativePadState output={};DIJOYSTATE center={};char successes=0,slot=-1;int buttons=12;
    *reinterpret_cast<void**>(retail+0x4daeec)=reinterpret_cast<void*>(1);
    *reinterpret_cast<unsigned char*>(retail+0x4dad2f)=1;
    *reinterpret_cast<void**>(retail+0x4db610)=original_devices;
    *reinterpret_cast<void**>(retail+0x4db628)=&output;
    *reinterpret_cast<void**>(retail+0x4db634)=&buttons;
    *reinterpret_cast<void**>(retail+0x4db640)=&center;
    *reinterpret_cast<void**>(retail+0x4db64c)=&successes;
    *reinterpret_cast<void**>(retail+0x4db658)=&slot;
    for(unsigned i=0;i<4;++i)*reinterpret_cast<int*>(retail+0x4daef0+4*i)=-1;
    *reinterpret_cast<void**>(retail+0x388520)=reinterpret_cast<void*>(absent_xinput);
    auto original_poll=reinterpret_cast<void(__cdecl*)()>(retail+0x3b930);
    th155::NativeInput input(owner);
    const DWORD hats[]={0,1,9000,9001,18000,18001,27000,27001,0xffffffff};
    unsigned paired=0,equal=0,sequences=0,axis_mismatches=0,hat_mismatches=0,button_mismatches=0;
    for(unsigned step=0;step<72;++step){
        original.calls.clear();native.calls.clear();
        original.raw=DIJOYSTATE();original.raw.lX=LONG(step);original.raw.lY=-LONG(step);original.raw.lZ=LONG(step)*2;
        original.raw.lRx=-LONG(step)*2;original.raw.lRy=LONG(step/2);original.raw.lRz=7;
        original.raw.rgdwPOV[0]=step<60?0xffffffff:hats[(step-60)%9];
        original.raw.rgbButtons[0]=128;original.raw.rgbButtons[11]=1;native.raw=original.raw;
        original.poll_status=native.poll_status=step==69?DIERR_INPUTLOST:S_OK;
        original.read_status=native.read_status=step==70?E_FAIL:step==71?S_FALSE:S_OK;
        original_poll();const auto& state=input.poll();if(state.pads.size()!=1)return 3;
        const auto& got=state.pads[0];if(!std::memcmp(&output,&got,sizeof output))++equal;
        else{axis_mismatches+=std::memcmp(output.axis,got.axis,24)!=0;hat_mismatches+=std::memcmp(output.axis+6,got.axis+6,8)!=0;button_mismatches+=std::memcmp(output.buttons,got.buttons,32)!=0;}
        if(original.calls==native.calls)++sequences;++paired;
    }
    const bool passed=equal==paired && sequences==paired && native.data_size==80 && successes==60;
    std::printf("{\"passed\":%s,\"paired_steps\":%u,\"equal_64_byte_states\":%u,\"equal_poll_acquire_read_sequences\":%u,\"axis_mismatches\":%u,\"POV_mismatches\":%u,\"button_byte_mismatches\":%u,\"native_data_format_bytes\":%u,\"original_calibration_successes\":%d,\"no_real_device_or_focus_access\":true,\"original_instruction_patches\":false,\"XInput_IAT_provider_replaced\":true,\"game_startup\":false}\n",passed?"true":"false",paired,equal,sequences,axis_mismatches,hat_mismatches,button_mismatches,native.data_size,int(successes));
    return passed?0:4;
}
