// Retail scalar EFT curves: 0x4eeaa0, 0x4f30c0 and 0x4e7a00.
#ifndef TH155_EFFECT_CURVE_H
#define TH155_EFFECT_CURVE_H
#include <math.h>

namespace EffectCurve {
inline bool supported(unsigned kind) {return kind<=3;}

inline float decode(unsigned parameter) {
    // Exact binary32 constant at retail 0x84cc4c (8/255 rounded to float).
    return float(parameter)*0.0313725508749485f;
}

inline float evaluate(unsigned kind,unsigned parameter,float duration,float time,float low,float high) {
    if (low==high || duration<0.00001f) return low;
    if (time>=duration) return high;
    if(kind==3) {
        // 4f3157 clamps the acceleration span before 4e7b26 evaluates it.
        float span=duration*0.5f;if(span<1)span=1;
        float shape=parameter?decode(parameter):-1.0f;if(shape>span)span=shape;
        int count=int(duration*0.5f);if(count<1)count=1;
        float half=float(count),denominator=half+half;denominator=denominator-span;denominator=denominator*span;
        float slope=1.0f/denominator;float difference=high-low;difference=difference*0.5f;slope=slope*difference;
        if(span>time) {float value=time*time;value=value*slope;return value+low;}
        if(duration-span>time) {
            float value=span+span;value=value*slope;value=value*(time-half);
            float middle=high+low;middle=middle*0.5f;return value+middle;
        }
        float value=time-duration;value=value*value;value=value*slope;value=-value;return value+high;
    }
    float remaining=duration-time;
    float ratio=remaining/duration;
    float weight=ratio;
    if (kind==1) {
        float position=time/duration;
        float power=float(::pow(double(position),double(decode(parameter))));
        weight=1.0f-power;
    }
    if (kind==2) weight=float(::pow(double(ratio),double(decode(parameter))));
    float difference=low-high;
    float scaled=difference*weight;
    return scaled+high;
}

// Particle size update at retail 0x50ce2d and 0x50cf40. Nodes are already
// randomized and scaled at creation: start, end, and the middle control value.
inline float threePoint(unsigned kind,unsigned parameter,float duration,float time,
                        float start,float end,float middle) {
    float position=evaluate(kind,parameter,duration,time,0.0f,1.0f);
    float first,last,weight;
    if (position<0.5f) {first=start;last=middle;weight=position*2.0f;}
    else {first=middle;last=end;weight=position-0.5f;weight=weight+weight;}
    float difference=last-first;
    float scaled=difference*weight;
    return scaled+first;
}

class Clock {
    unsigned mode_,kind_,parameter_;
    float duration_,time_,low_,high_,value_;
public:
    Clock():mode_(0),kind_(0),parameter_(0),duration_(0),time_(0),low_(0),high_(0),value_(0) {}
    Clock(unsigned mode,unsigned kind,unsigned parameter,float duration,float low,float high):
        mode_(mode),kind_(kind),parameter_(parameter),duration_(duration),time_(0),
        low_(low),high_(high),value_(low) {}
    float advance(float delta) {
        // Retail 0x4e7d20 samples before incrementing. Ping-pong drops overshoot
        // and repeats each endpoint; repeat subtracts only one duration.
        if (!mode_) return value_;
        value_=evaluate(kind_,parameter_,duration_,time_,low_,high_);
        time_=time_+delta;
        if (time_>duration_) {
            if (mode_==1) {mode_=0;value_=high_;}
            else if (mode_==2) time_=time_-duration_;
            else if (mode_==3) {time_=0;float old=low_;low_=high_;high_=old;}
        }
        return value_;
    }
};
}
#endif
