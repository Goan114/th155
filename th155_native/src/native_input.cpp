#define DIRECTINPUT_VERSION 0x0800
#include "native_input.h"
#include <dinput.h>
#include <stdexcept>
#include <cstring>
#include "native_xinput.h"
namespace th155 {
struct NativeInput::Impl {
    HWND window;IDirectInput8W* api=nullptr;IDirectInputDevice8W* keyboard=nullptr;
    struct Pad {IDirectInputDevice8W* device=nullptr;LONG center[6]={};unsigned samples=0,buttons=0;int xinput=-1;};
    std::vector<Pad> pads;NativeRawInput state;
    DWORD packets[4]={~0u,~0u,~0u,~0u};
    static BOOL CALLBACK axis_range(const DIDEVICEOBJECTINSTANCEW* info,void* context){
        DIPROPRANGE range={};range.diph.dwSize=sizeof range;range.diph.dwHeaderSize=sizeof range.diph;
        range.diph.dwHow=DIPH_BYID;range.diph.dwObj=info->dwType;range.lMin=-1000;range.lMax=1000;
        return SUCCEEDED(static_cast<IDirectInputDevice8W*>(context)->SetProperty(DIPROP_RANGE,&range.diph));
    }
    static BOOL CALLBACK enumerate(const DIDEVICEINSTANCEW* info,void* context) {
        auto& self=*static_cast<Impl*>(context);IDirectInputDevice8W* device=nullptr;
        if(FAILED(self.api->CreateDevice(info->guidInstance,&device,nullptr)))return DIENUM_STOP;
        // Retail43c03f..43c064 sets format/cooperation before querying caps
        // and axes, and continues even when either SDK setter rejects it.
        device->SetDataFormat(&c_dfDIJoystick);
        device->SetCooperativeLevel(self.window,DISCL_FOREGROUND|DISCL_EXCLUSIVE);
        DIDEVCAPS caps={};caps.dwSize=sizeof caps;device->GetCapabilities(&caps);
        // Retail43c0a6/43c320 sets each enumerated axis by object ID. Ending
        // that enumeration on a rejected property does not discard the device.
        device->EnumObjects(axis_range,device,DIDFT_AXIS);
        Pad pad;pad.device=device;pad.buttons=caps.dwButtons>32?32:caps.dwButtons;
        if(native_is_xinput_product(info->guidProduct)){
            int first=0;for(const auto& old:self.pads)if(first<=old.xinput)first=old.xinput+1;
            for(int slot=first;slot<4;++slot){
                XINPUT_CAPABILITIES capability;
                if(XInputGetCapabilities(slot,0,&capability)!=ERROR_SUCCESS)continue;
                pad.xinput=slot;pad.buttons=16;XINPUT_STATE raw;
                if(XInputGetState(slot,&raw)==ERROR_SUCCESS)self.packets[slot]=raw.dwPacketNumber;
                break;
            }
        }
        self.pads.push_back(pad);return DIENUM_CONTINUE;
    }
    explicit Impl(HWND w):window(w) {
        if(FAILED(DirectInput8Create(GetModuleHandleW(nullptr),DIRECTINPUT_VERSION,IID_IDirectInput8W,reinterpret_cast<void**>(&api),nullptr)))
            throw std::runtime_error("Cannot create native input service");
        if(FAILED(api->CreateDevice(GUID_SysKeyboard,&keyboard,nullptr)) || FAILED(keyboard->SetDataFormat(&c_dfDIKeyboard)) ||
           FAILED(keyboard->SetCooperativeLevel(window,DISCL_FOREGROUND|DISCL_NONEXCLUSIVE|DISCL_NOWINKEY)))throw std::runtime_error("Cannot initialize native keyboard");
        keyboard->Acquire(); // Retail43b84a acquires once during initialization.
        api->EnumDevices(DI8DEVCLASS_GAMECTRL,enumerate,this,DIEDFL_ATTACHEDONLY);state.pads.resize(pads.size());state.active=true;
    }
    ~Impl(){for(auto& pad:pads)if(pad.device){pad.device->Unacquire();pad.device->Release();}if(keyboard){keyboard->Unacquire();keyboard->Release();}if(api)api->Release();}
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
            if(source.xinput>=0){
                XINPUT_STATE raw;
                if(XInputGetState(source.xinput,&raw)==ERROR_SUCCESS){native_xinput_state(raw,pad);packets[source.xinput]=raw.dwPacketNumber;}
                else std::memset(&pad,0,sizeof pad);
                continue;
            }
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
        // Retail43bce0 discovers unmapped slots every update. Newly appended
        // devices start with zero state; sampling begins on the next update.
        for(unsigned slot=0;slot<4;++slot)if(packets[slot]==~0u){
            XINPUT_STATE raw;if(XInputGetState(slot,&raw)!=ERROR_SUCCESS)continue;
            Pad pad;pad.xinput=int(slot);pad.buttons=16;pads.push_back(pad);
            state.pads.emplace_back();packets[slot]=raw.dwPacketNumber;
        }
        return state;
    }
};
NativeInput::NativeInput(HWND w):impl(new Impl(w)){}
NativeInput::~NativeInput()=default;
const NativeRawInput& NativeInput::poll(){return impl->poll();}
}
