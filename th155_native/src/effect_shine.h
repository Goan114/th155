// tEftShine:4f4f10/4f51d0/4f5990/4f5cc0,untextured camera-facing family.
#ifndef TH155_EFFECT_SHINE_H
#define TH155_EFFECT_SHINE_H
#include "effect_emitter_clock.h"
#include "native_effect_geometry.h"
struct EffectShine:EffectEmitterClock {
    unsigned count,colorKind,colorParameter;
    float width,height,scale,firstRadius,lastRadius,radiusModulation;
    EffectCurve::Clock widthClock,heightClock,radiusClock;
    uint32_t colors[2],colorNodes[4];
    static bool supported(const unsigned char* p){
        return EffectPoint::word(p)==284 && p[2]==2 && !EffectPoint::dword(p+4) &&
            !EffectPoint::dword(p+8) && !EffectPoint::dword(p+0x3c) && !EffectPoint::dword(p+0x70) &&
            !EffectPoint::dword(p+0xdc) && !p[0xe0] && p[0xe1]>=3 && p[0xe1]<255 && p[0x116]<=2 &&
            EffectCurve::supported(p[0xf4]) && EffectCurve::supported(p[0x100]) && EffectCurve::supported(p[0x114]);
    }
    explicit EffectShine(const unsigned char* p,float gameScale=1):EffectEmitterClock(p),count(p[0xe1]),colorKind(p[0x114]),colorParameter(p[0x115]),
        width(EffectPoint::real(p+0xec)),height(EffectPoint::real(p+0xf8)),scale(gameScale),
        firstRadius(EffectPoint::real(p+0xe4)),lastRadius(EffectPoint::real(p+0xe8)),radiusModulation(1),
        widthClock(1,p[0xf4],p[0xf5],float(total),width,EffectPoint::real(p+0xf0)),
        heightClock(1,p[0x100],p[0x101],float(total),height,EffectPoint::real(p+0xfc)),
        radiusClock(p[0x116] && p[0x118]? (p[0x116]==1?3:2):0,0,0,float(p[0x117]),
            p[0x116]?float(100-int(p[0x118]))*0.01f:1,1){
        for(unsigned i=0;i<4;++i)colorNodes[i]=EffectPoint::dword(p+0x104+4*i);
        colors[0]=colorNodes[0];colors[1]=colorNodes[2];
    }
    bool advance(){
        if(!advanceClock())return phase!=4;
        width=widthClock.advance(1);height=heightClock.advance(1);
        for(unsigned i=0;i<2;++i)colors[i]=colorSample(colorNodes[2*i],colorNodes[2*i+1],colorKind,colorParameter,float(total),float(age-1));
        // 4f5122 initializes ping-pong/repeat;4f5302 samples before increment.
        radiusModulation=radiusClock.advance(1);
        sampleOpacity();return phase!=4;
    }
    float radius()const{
        float value=firstRadius;
        if(hold>=0){float ratio=lifetimeClock/float(total);float difference=lastRadius-firstRadius;ratio=ratio*difference;value=ratio+firstRadius;}
        float result=scale*radiusModulation;return result*value;
    }
    void vertices(const float* attachment,std::vector<th155::NativeEffectVertex>& output)const{
        output.clear();if(!phase || phase==4)return;
        const float radiusValue=radius(),step=6.2831854820251465f/float(count-1);
        th155::NativeEffectVertex center={};center.color=th155::render_argb(colors[0],opacity);
        for(unsigned i=0;i<3;++i)center.position[i]=attachment[12+i];
        const uint32_t outerColor=th155::render_argb(colors[1],opacity);
        auto rim=[&](float angle){th155::NativeEffectVertex v={};v.color=outerColor;
            float x=float(::sin(double(angle)))*radiusValue;x=x*width;
            float y=float(::cos(double(angle)))*radiusValue;y=y*height;
            const float basis[9]={1,0,0,0,-1,0,0,0,-1};
            for(unsigned i=0;i<3;++i){float value=y*basis[3+i];value=value+x*basis[i];value=value+0.0f*basis[6+i];v.position[i]=value+attachment[12+i];}return v;
        };
        float angle=0;auto previous=rim(angle);angle=angle+step;
        output.reserve(3*(count-1));
        for(unsigned i=1;i<count;++i){auto current=rim(angle);output.push_back(previous);output.push_back(center);output.push_back(current);previous=current;angle=angle+step;}
    }
};
#endif
