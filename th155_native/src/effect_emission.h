// EFT emission clock and circular-source phase, retail 50b710/50b810/50b960.
#ifndef TH155_EFFECT_EMISSION_H
#define TH155_EFFECT_EMISSION_H
#include "effect_point.h"
struct EffectEmission {
    unsigned index,age,interval;
    float scale,delay,elapsed,shapePhase;
    unsigned char descriptor[472];
    EffectRandomPool* random;
    EffectEmission(unsigned identity,const unsigned char* source,float gameScale,EffectRandomPool& pool,bool start=true):
        index(identity),age(0),interval(0),scale(gameScale),delay(float(short(EffectPoint::word(source+0xde)))),elapsed(0),shapePhase(0),random(&pool) {
        memcpy(descriptor,source,EffectPoint::word(source));
        // Kind 3 is itself an emitter/mesh, with no point spawn clock or draw.
        if(start)initialize();
    }
    void initialize(){if(descriptor[2]!=2 && descriptor[2]!=3 && descriptor[2]!=4)interval=random->integer(descriptor[0xe3],descriptor[0xe4]);}
    bool advance() {
        delay=delay-1;
        if(delay>0)return false;
        // 50b810 advances the active-age clock only after the delay expires.
        // 50b960 then applies the lifetime bound before later emissions.
        ++age;
        int life=int(short(EffectPoint::word(descriptor+0xe0)));
        bool first=elapsed<0.00001f;
        if(!first && life>=0 && age>=unsigned(life))return false;
        unsigned previous=unsigned(elapsed);elapsed=elapsed+1;
        return first || (unsigned(elapsed)>previous && unsigned(elapsed)%interval==0);
    }
    void finish() {interval=random->integer(descriptor[0xe3],descriptor[0xe4]);}
    bool alive() const {
        int life=int(short(EffectPoint::word(descriptor+0xe0)));
        if(life<0)return true;
        // Kind 7's virtual 4fe3a0 retains the context through the longest
        // particle lifetime; the emission window itself remains +e0.
        if(descriptor[2]==7)life+=short(EffectPoint::word(descriptor+0xf2))+
            short(EffectPoint::word(descriptor+0xf6))+short(EffectPoint::word(descriptor+0xfa));
        else if(descriptor[2]==1)life+=short(EffectPoint::word(descriptor+0x14e))+
            short(EffectPoint::word(descriptor+0x152))+short(EffectPoint::word(descriptor+0x156));
        return age<=unsigned(life);
    }
};
#endif
