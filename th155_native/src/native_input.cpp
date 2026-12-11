#define DIRECTINPUT_VERSION 0x0800
#include "native_input.h"
#include <dinput.h>
#include <stdexcept>
#include <cstring>
namespace th155 {
struct NativeInput::Impl {
    HWND window;IDirectInput8W* api=nullptr;IDirectInputDevice8W* keyboard=nullptr;
    std::vector<IDirectInputDevice8W*> pads;NativeRawInput state;
    static BOOL CALLBACK enumerate(const DIDEVICEINSTANCEW* info,void* context) {
        auto& self=*static_cast<Impl*>(context);IDirectInputDevice8W* device=nullptr;
        if(FAILED(self.api->CreateDevice(info->guidInstance,&device,nullptr)))return DIENUM_CONTINUE;
        if(FAILED(device->SetDataFormat(&c_dfDIJoystick2)) ||
           FAILED(device->SetCooperativeLevel(self.window,DISCL_FOREGROUND|DISCL_NONEXCLUSIVE))){device->Release();return DIENUM_CONTINUE;}
        DIPROPRANGE range={};range.diph.dwSize=sizeof range;range.diph.dwHeaderSize=sizeof range.diph;range.diph.dwHow=DIPH_DEVICE;
        range.lMin=-1000;range.lMax=1000;
        if(FAILED(device->SetProperty(DIPROP_RANGE,&range.diph))){device->Release();return DIENUM_CONTINUE;}
        self.pads.push_back(device);return DIENUM_CONTINUE;
    }
    explicit Impl(HWND w):window(w) {
        if(FAILED(DirectInput8Create(GetModuleHandleW(nullptr),DIRECTINPUT_VERSION,IID_IDirectInput8W,reinterpret_cast<void**>(&api),nullptr)))
            throw std::runtime_error("Cannot create native input service");
        if(FAILED(api->CreateDevice(GUID_SysKeyboard,&keyboard,nullptr)) || FAILED(keyboard->SetDataFormat(&c_dfDIKeyboard)) ||
           FAILED(keyboard->SetCooperativeLevel(window,DISCL_FOREGROUND|DISCL_NONEXCLUSIVE)))throw std::runtime_error("Cannot initialize native keyboard");
        keyboard->Acquire(); // Retail43b84a acquires once during initialization.
        api->EnumDevices(DI8DEVCLASS_GAMECTRL,enumerate,this,DIEDFL_ATTACHEDONLY);state.pads.resize(pads.size());state.active=true;
    }
    ~Impl(){for(auto* pad:pads){pad->Unacquire();pad->Release();}if(keyboard){keyboard->Unacquire();keyboard->Release();}if(api)api->Release();}
    const NativeRawInput& poll() {
        for(auto& pad:state.pads)std::memset(&pad,0,sizeof pad);
        if(GetForegroundWindow()!=window){std::memset(state.keys,0,sizeof state.keys);return state;}
        // Retail43b850 reads first, reacquires only on failure, and clears any
        // partially written failed state. Alt+Enter never becomes a menu Enter.
        if(FAILED(keyboard->GetDeviceState(sizeof state.keys,state.keys))){
            keyboard->Acquire();std::memset(state.keys,0,sizeof state.keys);
        }else if(state.keys[0x38] || state.keys[0xb8])state.keys[0x1c]=0;
        for(unsigned i=0;i<pads.size();++i) {
            auto* device=pads[i];DIJOYSTATE2 raw={};device->Acquire();device->Poll();
            if(FAILED(device->GetDeviceState(sizeof raw,&raw)))continue;
            auto& pad=state.pads[i];const LONG axes[]={raw.lX,raw.lY,raw.lZ,raw.lRx,raw.lRy,raw.lRz};
            for(unsigned j=0;j<6;++j)pad.axis[j]=int(axes[j]);
            const DWORD pov=raw.rgdwPOV[0];
            if((pov&0xffff)!=0xffff){pad.axis[6]=pov>=4500 && pov<=13500?1:pov>=22500 && pov<=31500?-1:0;
                pad.axis[7]=pov>=13500 && pov<=22500?1:pov>=31500 || pov<=4500?-1:0;}
            for(unsigned j=0;j<32;++j)pad.buttons[j]=(raw.rgbButtons[j]&128)?1:0;
        }
        return state;
    }
};
NativeInput::NativeInput(HWND w):impl(new Impl(w)){}
NativeInput::~NativeInput()=default;
const NativeRawInput& NativeInput::poll(){return impl->poll();}
}
