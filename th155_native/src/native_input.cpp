#define DIRECTINPUT_VERSION 0x0800
#include "native_input.h"
#include <dinput.h>
#include <stdexcept>
#include <cstring>
namespace th155 {
struct NativeInput::Impl {
    HWND window;IDirectInput8W* api=nullptr;IDirectInputDevice8W* keyboard=nullptr;
    struct Pad {IDirectInputDevice8W* device=nullptr;LONG center[6]={};unsigned samples=0,buttons=0;};
    std::vector<Pad> pads;NativeRawInput state;
    static BOOL CALLBACK enumerate(const DIDEVICEINSTANCEW* info,void* context) {
        auto& self=*static_cast<Impl*>(context);IDirectInputDevice8W* device=nullptr;
        if(FAILED(self.api->CreateDevice(info->guidInstance,&device,nullptr)))return DIENUM_CONTINUE;
        DIDEVCAPS caps={};caps.dwSize=sizeof caps;device->GetCapabilities(&caps);
        if(FAILED(device->SetDataFormat(&c_dfDIJoystick)) ||
           FAILED(device->SetCooperativeLevel(self.window,DISCL_FOREGROUND|DISCL_NONEXCLUSIVE))){device->Release();return DIENUM_CONTINUE;}
        DIPROPRANGE range={};range.diph.dwSize=sizeof range;range.diph.dwHeaderSize=sizeof range.diph;range.diph.dwHow=DIPH_DEVICE;
        range.lMin=-1000;range.lMax=1000;
        if(FAILED(device->SetProperty(DIPROP_RANGE,&range.diph))){device->Release();return DIENUM_CONTINUE;}
        Pad pad;pad.device=device;pad.buttons=caps.dwButtons>32?32:caps.dwButtons;
        self.pads.push_back(pad);return DIENUM_CONTINUE;
    }
    explicit Impl(HWND w):window(w) {
        if(FAILED(DirectInput8Create(GetModuleHandleW(nullptr),DIRECTINPUT_VERSION,IID_IDirectInput8W,reinterpret_cast<void**>(&api),nullptr)))
            throw std::runtime_error("Cannot create native input service");
        if(FAILED(api->CreateDevice(GUID_SysKeyboard,&keyboard,nullptr)) || FAILED(keyboard->SetDataFormat(&c_dfDIKeyboard)) ||
           FAILED(keyboard->SetCooperativeLevel(window,DISCL_FOREGROUND|DISCL_NONEXCLUSIVE)))throw std::runtime_error("Cannot initialize native keyboard");
        keyboard->Acquire(); // Retail43b84a acquires once during initialization.
        api->EnumDevices(DI8DEVCLASS_GAMECTRL,enumerate,this,DIEDFL_ATTACHEDONLY);state.pads.resize(pads.size());state.active=true;
    }
    ~Impl(){for(auto& pad:pads){pad.device->Unacquire();pad.device->Release();}if(keyboard){keyboard->Unacquire();keyboard->Release();}if(api)api->Release();}
    const NativeRawInput& poll() {
        if(GetForegroundWindow()!=window){
            std::memset(state.keys,0,sizeof state.keys);for(auto& pad:state.pads)std::memset(&pad,0,sizeof pad);return state;
        }
        // Retail43b850 reads first, reacquires only on failure, and clears any
        // partially written failed state. Alt+Enter never becomes a menu Enter.
        if(FAILED(keyboard->GetDeviceState(sizeof state.keys,state.keys))){
            keyboard->Acquire();std::memset(state.keys,0,sizeof state.keys);
        }else if(state.keys[0x38] || state.keys[0xb8])state.keys[0x1c]=0;
        for(unsigned i=0;i<pads.size();++i) {
            auto& source=pads[i];auto* device=source.device;auto& pad=state.pads[i];
            if(FAILED(device->Poll()))device->Acquire();
            DIJOYSTATE raw;
            // Retail43bb54 accepts S_OK only; failed reads never calibrate.
            if(device->GetDeviceState(sizeof raw,&raw)!=S_OK){std::memset(&pad,0,sizeof pad);continue;}
            const LONG axes[]={raw.lX,raw.lY,raw.lZ,raw.lRx,raw.lRy,raw.lRz};
            if(source.samples<60){std::memcpy(source.center,axes,sizeof axes);++source.samples;}
            for(unsigned j=0;j<6;++j)pad.axis[j]=int(axes[j]-source.center[j]);
            const DWORD pov=raw.rgdwPOV[0];
            if((pov&0xffff)==0xffff)pad.axis[6]=pad.axis[7]=0;
            else{pad.axis[6]=pov>18000?-1:pov-1<=17998?1:0;
                pad.axis[7]=pov-9000>18000?-1:pov-9001<=17998?1:0;}
            std::memset(pad.buttons,0,sizeof pad.buttons);std::memcpy(pad.buttons,raw.rgbButtons,source.buttons);
        }
        return state;
    }
};
NativeInput::NativeInput(HWND w):impl(new Impl(w)){}
NativeInput::~NativeInput()=default;
const NativeRawInput& NativeInput::poll(){return impl->poll();}
}
