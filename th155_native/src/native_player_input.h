// Retail input counters and merging:568510/5685a0/568650/5687d0/568090.
#ifndef TH155_NATIVE_PLAYER_INPUT_H
#define TH155_NATIVE_PLAYER_INPUT_H
#include <algorithm>
#include <cmath>
#include <cstring>
#include <functional>
#include <memory>
#include <stdexcept>
#include <xmmintrin.h>
#include "native_input_state.h"
namespace th155 {
struct NativeDeviceMapping {
    int value[21];
    NativeDeviceMapping(){std::fill(value,value+21,-1);value[0]=-2;}
};
struct NativePlayerInputData {
    int held[14],released[14];
    float analog[6],direction,power;
    NativePlayerInputData(){clear();}
    void clear(){std::memset(this,0,sizeof(*this));}
};
static_assert(sizeof(NativePlayerInputData)==144,"input data ABI differs");
struct NativePlayerInput {
    NativePlayerInputData data;
    std::function<bool(NativePlayerInputData&)> replay_read;
    std::function<void(const NativePlayerInputData&)> replay_record;
    virtual ~NativePlayerInput(){}
    virtual void update(const NativeRawInput& input)=0;
    virtual void clear()=0;
    virtual void lock()=0;
    virtual int last_device()const=0;
};
struct NativeSingleInput:NativePlayerInput {
    NativeDeviceMapping mapping;
    unsigned lock_mask=0;
    bool assigned=false;
    void assign(const NativeDeviceMapping& next,unsigned pads){
        mapping=next;assigned=true;
        if(mapping.value[0]>=int(pads)){std::memset(mapping.value,0,sizeof(mapping.value));mapping.value[0]=-2;}
    }
    void clear()override{data.clear();}
    void lock()override{lock_mask=0x3fff;}
    int last_device()const override{return mapping.value[0];}
    static int increment(int n){return int(unsigned(n)+1);}
    static int decrement(int n){return int(unsigned(n)-1);}
    void axis(unsigned channel,bool negative,bool positive,bool keyboard){
        int& held=data.held[channel];int& released=data.released[channel];
        if(negative){held=decrement(held>0?0:held);released=0;if(keyboard)data.analog[channel]=-1.f;}
        else if(positive){held=increment(held<0?0:held);released=0;if(keyboard)data.analog[channel]=1.f;}
        else{released=held;held=0;if(keyboard)data.analog[channel]=0.f;}
    }
    void read(const NativeRawInput& input){
        const int* m=mapping.value;const int device=m[0];
        if(device<-1){clear();return;}
        if(device>=0 && unsigned(device)>=input.pads.size())return;
        const bool keyboard=device==-1;
        auto down=[&](int code){return keyboard?input.keys[unsigned(code)&255]>=128:native_pad_down(input.pads[device],code);};
        if(m[3]>=0 && m[4]>=0)axis(0,down(m[3]),down(m[4]),keyboard);
        if(m[1]>=0 && m[2]>=0)axis(1,down(m[1]),down(m[2]),keyboard);
        for(unsigned i=0;i<12;++i)if(m[9+i]>=0){
            int& held=data.held[2+i];int& released=data.released[2+i];
            if(down(m[9+i])){held=increment(held);released=0;}else{released=held;held=0;}
        }
        if(keyboard)std::fill(data.analog+2,data.analog+6,0.f);
        else{
            const auto& pad=input.pads[device];
            auto analog=[&](int code){return code>=256 && code<264?float(pad.axis[code-256])*(code<262?0.001f:1.f):0.f;};
            data.analog[0]=analog(m[5]);data.analog[1]=analog(m[6]);data.analog[2]=0.f;
            data.analog[3]=analog(m[7]);data.analog[4]=analog(m[8]);data.analog[5]=0.f;
        }
    }
    void update(const NativeRawInput& input)override{
        const bool playback=replay_read && replay_read(data);
        if(!playback){
            if(!assigned)throw std::bad_function_call();
            read(input);
            for(unsigned i=0;i<14;++i){const unsigned bit=1u<<i;
                if((lock_mask&bit) && data.held[i])data.held[i]=0;else lock_mask&=~bit;
            }
        }
        if(replay_record)replay_record(data);
        const float x=data.analog[0],y=data.analog[1];float direction;
#if defined(_MSC_VER) && defined(_M_IX86)
        __asm {
            fld y
            fld x
            fpatan
            fstp direction
        }
#else
        direction=std::atan2(y,x);
#endif
        data.direction=direction;
        const __m128 a=_mm_set_ss(x),b=_mm_set_ss(y);
        const float power=_mm_cvtss_f32(_mm_sqrt_ss(_mm_add_ss(_mm_mul_ss(a,a),_mm_mul_ss(b,b))));
        data.power=power>1.f?1.f:power;
    }
};
struct NativeMultiInput:NativePlayerInput {
    std::vector<std::shared_ptr<NativePlayerInput>> sources;
    int device=-2;
    void append(std::shared_ptr<NativePlayerInput> source){sources.push_back(std::move(source));}
    void release(){sources.clear();}
    void clear()override{for(auto& s:sources)s->clear();data.clear();}
    void lock()override{for(auto& s:sources)s->lock();}
    int last_device()const override{return device;}
    void update(const NativeRawInput& input)override{
        for(auto& s:sources)s->update(input);
        if(!(replay_read && replay_read(data))){
            data.clear();
            for(auto& s:sources){
                for(unsigned i=0;i<14;++i){
                    const int next=s->data.held[i],current=data.held[i];
                    const bool take=i<2?std::abs(next)>std::abs(current):next>current;
                    if(take){data.held[i]=next;device=s->last_device();}
                }
                for(unsigned i=0;i<6;++i)if(std::fabs(s->data.analog[i])>std::fabs(data.analog[i]))data.analog[i]=s->data.analog[i];
            }
        }
        if(replay_record)replay_record(data);
    }
};
}
#endif
