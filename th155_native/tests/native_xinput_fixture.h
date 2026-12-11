#pragma once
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
static unsigned char keyboard_bytes[256]={};
static bool connected[4]={true,false,false,false},original_call=false;
static bool focus_active=true;
static std::vector<char> keyboard_calls[2];
static XINPUT_STATE states[4]={};static std::vector<unsigned> queries[2];static unsigned DI_reads=0,DI_polls=0;
static ULONG WINAPI release(void*){return 0;}
static HRESULT WINAPI simple(Device*){return S_OK;}
static HRESULT WINAPI acquire(Device*){keyboard_calls[original_call?0:1].push_back('A');return S_OK;}
static HRESULT WINAPI poll(Device*){++DI_polls;return S_OK;}
static HRESULT WINAPI read(Device*,DWORD bytes,LPVOID out){if(bytes==256){keyboard_calls[original_call?0:1].push_back('R');std::memcpy(out,keyboard_bytes,256);return focus_active?S_OK:DIERR_NOTACQUIRED;}else{++DI_reads;std::memset(out,0,bytes);}return S_OK;}
static HRESULT WINAPI caps(Device*,LPDIDEVCAPS p){p->dwButtons=16;return S_OK;}
static HRESULT WINAPI data(Device*,LPCDIDATAFORMAT){return S_OK;}
static HRESULT WINAPI cooperate(Device*,HWND,DWORD){return S_OK;}
static HRESULT WINAPI property(Device*,REFGUID,LPCDIPROPHEADER){return S_OK;}
static HRESULT WINAPI objects(Device*,LPDIENUMDEVICEOBJECTSCALLBACKW,LPVOID,DWORD){return S_OK;}
static HRESULT WINAPI create(Api*,REFGUID,LPDIRECTINPUTDEVICE8W* out,LPUNKNOWN){*out=reinterpret_cast<LPDIRECTINPUTDEVICE8W>(&device);return S_OK;}
static HRESULT WINAPI enumerate(Api*,DWORD,LPDIENUMDEVICESCALLBACKW callback,LPVOID context,DWORD){DIDEVICEINSTANCEW info={};info.dwSize=sizeof info;info.guidProduct.Data1=0x028e045e;callback(&info,context);return S_OK;}
static HRESULT WINAPI factory(HINSTANCE,DWORD,REFIID,LPVOID* out,LPUNKNOWN){*out=&api;return S_OK;}
static HWND foreground(){return focus_active?reinterpret_cast<HWND>(0x10001):nullptr;}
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
