// XInput state conversion43b9c1..43bb16 and PnP product classification43c390.
#ifndef TH155_NATIVE_XINPUT_H
#define TH155_NATIVE_XINPUT_H
#include <windows.h>
#include <Xinput.h>
#include <wbemidl.h>
#include <cwchar>
#include <cstring>
#include "native_input_state.h"
#pragma comment(lib,"Xinput9_1_0.lib")
#pragma comment(lib,"ole32.lib")
#pragma comment(lib,"oleaut32.lib")
namespace th155 {
inline void native_xinput_state(const XINPUT_STATE& input,NativePadState& out){
    const auto& p=input.Gamepad;std::memset(&out,0,sizeof out);
    out.axis[0]=int(p.sThumbLX)*1000/32768;out.axis[1]=int(p.sThumbLY)*-1000/32768;
    out.axis[2]=int(p.bLeftTrigger)*1000/255;out.axis[3]=int(p.sThumbRX)*1000/32768;
    out.axis[4]=int(p.sThumbRY)*-1000/32768;out.axis[5]=int(p.bRightTrigger)*1000/255;
    const unsigned buttons=p.wButtons;
    out.axis[6]=int((buttons>>3)&1)-int((buttons>>2)&1);
    out.axis[7]=int((buttons>>1)&1)-int(buttons&1);
    const unsigned flags[]={0x1000,0x2000,0x4000,0x8000,0x10,0x20,0x40,0x80,0x100,0x200};
    for(unsigned i=0;i<10;++i)out.buttons[i]=(buttons&flags[i])!=0;
}
inline bool native_xinput_product_id(const wchar_t* id,DWORD product){
    if(!id || !std::wcsstr(id,L"IG_"))return false;
    const auto vid=std::wcsstr(id,L"VID_"),pid=std::wcsstr(id,L"PID_");unsigned v=0,p=0;
    if(vid)swscanf_s(vid+4,L"%4x",&v);if(pid)swscanf_s(pid+4,L"%4x",&p);
    return product==DWORD((p<<16)|v);
}
template<class T> struct NativeInputCom {
    T* p=nullptr;~NativeInputCom(){if(p)p->Release();}
};
struct NativeInputBstr {
    BSTR p;explicit NativeInputBstr(const wchar_t* text):p(SysAllocString(text)){}
    ~NativeInputBstr(){SysFreeString(p);}
};
inline bool native_is_xinput_product(const GUID& product){
    struct Init {HRESULT hr=CoInitialize(nullptr);~Init(){if(SUCCEEDED(hr))CoUninitialize();}} init;
    NativeInputCom<IWbemLocator> locator;
    if(FAILED(CoCreateInstance(__uuidof(WbemLocator),nullptr,CLSCTX_INPROC_SERVER,
        __uuidof(IWbemLocator),reinterpret_cast<void**>(&locator.p))))return false;
    NativeInputBstr space(L"\\\\.\\root\\cimv2");NativeInputCom<IWbemServices> services;
    if(FAILED(locator.p->ConnectServer(space.p,nullptr,nullptr,nullptr,0,nullptr,nullptr,&services.p)))return false;
    CoSetProxyBlanket(services.p,RPC_C_AUTHN_WINNT,RPC_C_AUTHZ_NONE,nullptr,
        RPC_C_AUTHN_LEVEL_CALL,RPC_C_IMP_LEVEL_IMPERSONATE,nullptr,EOAC_NONE);
    NativeInputBstr type(L"Win32_PNPEntity"),key(L"DeviceID");NativeInputCom<IEnumWbemClassObject> objects;
    if(FAILED(services.p->CreateInstanceEnum(type.p,0,nullptr,&objects.p)))return false;
    for(;;){
        IWbemClassObject* rows[20]={};ULONG count=0;
        const HRESULT hr=objects.p->Next(10000,20,rows,&count);bool found=false;
        for(ULONG i=0;i<count;++i){
            VARIANT id;VariantInit(&id);
            if(SUCCEEDED(rows[i]->Get(key.p,0,&id,nullptr,nullptr)) && id.vt==VT_BSTR)
                found=found || native_xinput_product_id(id.bstrVal,product.Data1);
            VariantClear(&id);rows[i]->Release();
        }
        if(found)return true;if(FAILED(hr) || !count)return false;
    }
}
}
#endif
