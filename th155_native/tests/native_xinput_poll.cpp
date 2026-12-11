// Mapped original XInput branch and actual NativeInput with synthetic APIs.
#define DIRECTINPUT_VERSION 0x0800
#include "retail_image.h"
#include <dinput.h>
#include "../src/native_xinput.h"
#include <cstring>
#include <cstdio>
#include <vector>
struct Device{void** table;};struct Api{void** table;};
static Device device;static Api api;
static bool connected[4]={true,false,false,false},original_call=false;
static XINPUT_STATE states[4]={};static std::vector<unsigned> queries[2];static unsigned DI_reads=0,DI_polls=0;
static ULONG WINAPI release(void*){return 0;}
static HRESULT WINAPI simple(Device*){return S_OK;}
static HRESULT WINAPI poll(Device*){++DI_polls;return S_OK;}
static HRESULT WINAPI read(Device*,DWORD bytes,LPVOID out){if(bytes!=256)++DI_reads;std::memset(out,0,bytes);return S_OK;}
static HRESULT WINAPI caps(Device*,LPDIDEVCAPS p){p->dwButtons=16;return S_OK;}
static HRESULT WINAPI data(Device*,LPCDIDATAFORMAT){return S_OK;}
static HRESULT WINAPI cooperate(Device*,HWND,DWORD){return S_OK;}
static HRESULT WINAPI property(Device*,REFGUID,LPCDIPROPHEADER){return S_OK;}
static HRESULT WINAPI objects(Device*,LPDIENUMDEVICEOBJECTSCALLBACKW,LPVOID,DWORD){return S_OK;}
static HRESULT WINAPI create(Api*,REFGUID,LPDIRECTINPUTDEVICE8W* out,LPUNKNOWN){*out=reinterpret_cast<LPDIRECTINPUTDEVICE8W>(&device);return S_OK;}
static HRESULT WINAPI enumerate(Api*,DWORD,LPDIENUMDEVICESCALLBACKW callback,LPVOID context,DWORD){DIDEVICEINSTANCEW info={};info.dwSize=sizeof info;info.guidProduct.Data1=0x028e045e;callback(&info,context);return S_OK;}
static HRESULT WINAPI factory(HINSTANCE,DWORD,REFIID,LPVOID* out,LPUNKNOWN){*out=&api;return S_OK;}
static HWND foreground(){return reinterpret_cast<HWND>(0x10001);}
static DWORD WINAPI get_state(DWORD slot,XINPUT_STATE* out){queries[original_call?0:1].push_back(slot);if(!connected[slot])return ERROR_DEVICE_NOT_CONNECTED;*out=states[slot];return ERROR_SUCCESS;}
static DWORD WINAPI get_caps(DWORD slot,DWORD flags,XINPUT_CAPABILITIES* out){if(flags || !connected[slot])return ERROR_DEVICE_NOT_CONNECTED;std::memset(out,0,sizeof *out);return ERROR_SUCCESS;}
namespace th155 {static bool fixture_product(const GUID& p){return p.Data1==0x028e045e;}}
#define native_is_xinput_product fixture_product
#define DirectInput8Create factory
#define GetForegroundWindow foreground
#define XInputGetState get_state
#define XInputGetCapabilities get_caps
#include "../src/native_input.cpp"
#undef native_is_xinput_product
#undef DirectInput8Create
#undef GetForegroundWindow
#undef XInputGetState
#undef XInputGetCapabilities
static_assert(_MSC_FULL_VER==190024210 && sizeof(void*)==4,"Original compiler required");
int main(int argc,char** argv){
    if(argc!=2 || !map_retail(argv[1]))return 2;
    void* table[32]={};table[2]=release;table[3]=caps;table[4]=objects;table[6]=property;table[7]=table[8]=simple;
    table[9]=read;table[11]=data;table[13]=cooperate;table[25]=poll;device.table=table;
    void* api_table[11]={};api_table[2]=release;api_table[3]=create;api_table[4]=enumerate;api.table=api_table;
    th155::NativePadState expected[2]={};signed char slots[2]={0,2};Device* devices[2]={&device,nullptr};
    *reinterpret_cast<void**>(retail+0x4daeec)=reinterpret_cast<void*>(1);
    *reinterpret_cast<unsigned char*>(retail+0x4dad2f)=1;
    *reinterpret_cast<void**>(retail+0x4db610)=devices;
    *reinterpret_cast<void**>(retail+0x4db628)=expected;
    *reinterpret_cast<void**>(retail+0x4db658)=slots;
    for(unsigned i=0;i<4;++i)*reinterpret_cast<DWORD*>(retail+0x4daef0+4*i)=i==0?0:~0u;
    *reinterpret_cast<void**>(retail+0x388520)=reinterpret_cast<void*>(get_state);
    auto original_poll=reinterpret_cast<void(__cdecl*)()>(retail+0x3b930);
    th155::NativeInput input(foreground());unsigned paired=0;
    for(unsigned step=0;step<8;++step){
        auto& p=states[0].Gamepad;states[0].dwPacketNumber=step;
        p.sThumbLX=step%2?32767:-32768;p.sThumbLY=step%2?-32768:32767;
        p.sThumbRX=step?SHORT(step*-701):0;p.sThumbRY=step?SHORT(step*1907):0;
        p.bLeftTrigger=BYTE(step*36);p.bRightTrigger=BYTE(255-step*36);p.wButtons=step==4?0xffff:WORD(0x1010u<<step);
        connected[0]=step!=5;queries[0].clear();queries[1].clear();
        original_call=true;original_poll();original_call=false;const auto& raw=input.poll();
        if(raw.pads.size()!=1 || std::memcmp(expected,raw.pads.data(),64) || queries[0]!=queries[1]){
            std::fprintf(stderr,"XInput route differs step%u original_axis0=%d native_axis0=%d native_DI_reads=%u native_XInput_queries=%u\n",step,expected[0].axis[0],raw.pads.empty()?0:raw.pads[0].axis[0],DI_reads,unsigned(queries[1].size()));return 3;
        }
        ++paired;
    }
    // Native discovery has zero state for one update, preserves old IDs and
    // routes the new slot on subsequent updates. Original allocation is not run.
    connected[2]=true;states[2].dwPacketNumber=17;states[2].Gamepad=states[0].Gamepad;
    auto raw=input.poll();th155::NativePadState zero={};
    if(raw.pads.size()!=2 || std::memcmp(&raw.pads[1],&zero,64))return 4;
    *reinterpret_cast<unsigned char*>(retail+0x4dad2f)=2;
    *reinterpret_cast<DWORD*>(retail+0x4daef0+8)=17;
    queries[0].clear();queries[1].clear();original_call=true;original_poll();original_call=false;raw=input.poll();
    if(raw.pads.size()!=2 || std::memcmp(expected,raw.pads.data(),128) || queries[0]!=queries[1] || DI_reads || DI_polls)return 5;
    if(!th155::native_xinput_product_id(L"USB\\VID_045E&PID_028E&IG_00",0x028e045e) ||
       th155::native_xinput_product_id(L"USB\\VID_045E&PID_028E",0x028e045e) ||
       th155::native_xinput_product_id(L"USB\\VID_045E&PID_028F&IG_00",0x028e045e))return 6;
    std::printf("{\"passed\":true,\"mapped_single_slot_steps\":%u,\"mapped_two_slot_steps\":1,\"full_64_byte_states_equal\":true,\"XInput_query_order_equal\":true,\"disconnect_and_reconnect\":true,\"native_new_slot_zero_then_sampled\":true,\"normal_DI_reads_for_XInput\":%u,\"normal_DI_polls_for_XInput\":%u,\"PnP_identifier_cases\":3,\"WMI_provider_replaced\":true,\"original_instruction_patches\":false,\"XInput_IAT_provider_replaced\":true,\"no_real_input_or_focus_access\":true,\"game_startup\":false}\n",paired,DI_reads,DI_polls);
}
