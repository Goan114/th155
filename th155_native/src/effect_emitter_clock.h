// Shared tEftEmitBase lifetime/opacity paths:5093e0,509530,4eff10.
#ifndef TH155_EFFECT_EMITTER_CLOCK_H
#define TH155_EFFECT_EMITTER_CLOCK_H
#include "effect_point.h"
struct EffectEmitterClock {
    unsigned age,phase,delayRemaining;
    float lifetimeClock,opacity;
    int birth,hold,fade,total;
    explicit EffectEmitterClock(const unsigned char* p):age(0),phase(0),
        delayRemaining(short(EffectPoint::word(p+0xa4))>0?EffectPoint::word(p+0xa4)-1:0),
        lifetimeClock(0),opacity(1),birth(short(EffectPoint::word(p+0xa6))),
        hold(short(EffectPoint::word(p+0xa8))),fade(short(EffectPoint::word(p+0xaa))),total(short(birth+hold+fade)){}
    void stop(){phase=phase?(phase<3?3:phase):4;}
    bool advanceClock(){
        if(phase==4)return false;
        if(delayRemaining){--delayRemaining;return false;}
        ++age;
        if(phase!=2 || hold>=0)lifetimeClock=lifetimeClock+1;
        if(phase<3){phase=1;if(lifetimeClock>=birth){phase=2;if(hold>=0 && lifetimeClock>=birth+hold)phase=3;}}
        if(phase>=3 && lifetimeClock>=birth+(hold<0?0:hold)+fade)phase=4;
        return true;
    }
    void sampleOpacity(){
        if(phase==1)opacity=birth>0?(1.0f/float(birth))*lifetimeClock:1;
        else if(phase==2)opacity=1;
        else if(phase==3)opacity=fade>0?1.0f-((lifetimeClock-float(birth)-float(hold<0?0:hold))*(1.0f/float(fade))):0;
    }
    static uint32_t colorSample(uint32_t first,uint32_t last,unsigned kind,unsigned parameter,float duration,float time){
        if(first==last)return first;
        uint32_t result=0;
        for(unsigned i=0;i<4;++i){
            float low=float((first>>(8*i))&255)/255.0f,high=float((last>>(8*i))&255)/255.0f;
            float value=EffectCurve::evaluate(kind,parameter,duration,time,low,high)*255.0f;
            if(value<0)value=0;if(value>255)value=255;result|=uint32_t(value)<<(8*i);
        }return result;
    }
};
#endif
