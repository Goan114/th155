#ifndef TH155_NATIVE_INPUT_STATE_H
#define TH155_NATIVE_INPUT_STATE_H
#include <vector>
namespace th155 {
struct NativePadState {int axis[8];unsigned char buttons[32];};
struct NativeRawInput {bool active=false;unsigned char keys[256]={};std::vector<NativePadState> pads;};
inline bool native_key_down(const NativeRawInput& input,int code) {
    return code>=0 && code<256 && input.keys[code]>=128;
}
// Retail43b4c0: button aliases768..799, axis thresholds and POV signs.
inline bool native_pad_down(const NativePadState& p,int code) {
    if(code>=768 && code<800)return p.buttons[code-768]!=0;
    if(code>=0 && code<32)return p.buttons[code]!=0;
    static const int axes[]={0,1,2,0,1,2,3,4,5,3,4,5,7,6,7,6};
    if(code<512 || code>=528)return false;
    const int n=code-512,value=p.axis[axes[n]];
    return n<3 || (n>=6 && n<9)?float(value)>500.f:
           n<12?float(value)<-500.f:n==12 || n==15?value<0:value>0;
}
inline int native_first_key(const NativeRawInput& input) {
    for(int i=0;i<256;++i)if(native_key_down(input,i))return i;
    return -1;
}
inline int native_first_pad_button(const NativeRawInput& input) {
    for(const auto& pad:input.pads) {
        for(int code=512;code<529;++code)if(native_pad_down(pad,code))return code;
        for(int code=0;code<32;++code)if(native_pad_down(pad,code))return code;
    }
    return -1;
}
inline int native_system_mask(const NativeRawInput& input,int device) {
    const int keyboard[]={203,205,200,208,44,45,46,30,31,32,1};
    const int padCodes[]={515,512,516,513,0,1,2,3,4,5,-1};
    const int bits[]={1,2,4,8,16,32,64,128,256,512,1024};int mask=0;
    if(device<0) {
        for(unsigned i=0;i<11;++i)if(native_key_down(input,keyboard[i]))mask|=bits[i];
        if(native_key_down(input,28))mask|=16;
        if(native_key_down(input,1))mask|=32;
    } else if(unsigned(device)<input.pads.size()) {
        const auto& pad=input.pads[device];
        for(unsigned i=0;i<11;++i)if(native_pad_down(pad,padCodes[i]))mask|=bits[i];
        if(native_pad_down(pad,527))mask|=1;if(native_pad_down(pad,525))mask|=2;
        if(native_pad_down(pad,524))mask|=4;if(native_pad_down(pad,526))mask|=8;
    }
    return mask;
}
}
#endif
