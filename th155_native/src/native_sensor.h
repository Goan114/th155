// Sensor4a7430/4a7540/4a76a0:weak actor circles and17 weighted bins.
#ifndef TH155_NATIVE_SENSOR_H
#define TH155_NATIVE_SENSOR_H
#include <array>
#include <algorithm>
#include <cstdint>
#include <memory>
#include <vector>
#include <cmath>
#include <xmmintrin.h>
#if defined(_MSC_VER) && defined(_M_IX86)
extern "C" void __libm_sse2_asinf();
extern "C" void __libm_sse2_acosf();
#endif
namespace th155 {
inline float native_sensor_angle(float x,float y){float result;
#if defined(_MSC_VER) && defined(_M_IX86)
    __asm {fld y
           fld x
           fpatan
           fstp result}
#else
    result=float(std::atan2(double(y),double(x)));
#endif
    return result;
}
//These CRT entry points clobber all XMM registers. Keep a C++ call boundary
//so v140 spills live sector/position values around the inline-assembly call.
template<bool Cosine>
#if defined(_MSC_VER) && defined(_M_IX86)
__declspec(noinline)
#endif
inline float native_sensor_arc(float value){float result;
#if defined(_MSC_VER) && defined(_M_IX86)
    if(Cosine){__asm {movss xmm0,value
                     call __libm_sse2_acosf
                     movss result,xmm0}}
    else{__asm {movss xmm0,value
                call __libm_sse2_asinf
                movss result,xmm0}}
#else
    result=Cosine ? ::acosf(value) : ::asinf(value);
#endif
    return result;
}
template<class Actor> class NativeSensor {
public:
    struct Entry{std::weak_ptr<Actor> actor;float x,y,radius;std::uint32_t weight;};
    std::weak_ptr<Actor> owner;
    std::vector<Entry> entries;
    float offset_x=0,offset_y=0,center_radius=0,inner_radius=0,outer_radius=0;
    std::array<std::uint32_t,8> inner={{0}},outer={{0}};
    std::uint32_t center=0;
    void init(const std::shared_ptr<Actor>& actor,int c,int i,int o){if(actor)owner=actor;center_radius=float(c);inner_radius=float(i);outer_radius=float(o);}
    void add(const std::shared_ptr<Actor>& actor,int x,int y,int radius,int weight){entries.push_back({actor,float(x),float(y),float(radius),std::uint32_t(weight)});}
    static int sector(float angle){const float scaled=angle*1.2732394933700562f;return _mm_cvtt_ss2si(_mm_set_ss(scaled+8.5f));}
    static void range(std::array<std::uint32_t,8>& bins,int begin,int end,std::uint32_t weight){for(int n=begin;n<=end;++n)bins[unsigned(n)&7]+=weight;}
    void update(){
        inner.fill(0);outer.fill(0);center=0;auto base=owner.lock();if(!base)return;
        const float cx=offset_x*base->direction+base->x,cy=base->y+offset_y;
        entries.erase(std::remove_if(entries.begin(),entries.end(),[&](const Entry& entry){
            auto actor=entry.actor.lock();if(!actor)return true;
            float dx=entry.x*actor->direction;dx=dx+actor->x;dx=dx-cx;dx=dx*base->direction;
            //Retail4a7848 adds target.x to Y as well;do not substitute target.y.
            float dy=entry.y+actor->x;dy=dy-cy;
            float square=dy*dy;square=square+dx*dx;const float limit=outer_radius+entry.radius;
            if(square>limit*limit)return false;
            const float distance=_mm_cvtss_f32(_mm_sqrt_ss(_mm_set_ss(square)));
            if(square>entry.radius*entry.radius){
                const float angle=native_sensor_angle(dx,dy),half=native_sensor_arc<false>(entry.radius/distance);
                const int begin=sector(angle-half),end=sector(angle+half);const float sum=inner_radius+entry.radius;
                if(square>sum*sum)range(outer,begin,end,entry.weight);
                else{const float difference=inner_radius-entry.radius;
                    if(difference*difference>square)range(inner,begin,end,entry.weight);
                    else{range(inner,begin,end,entry.weight);range(outer,begin,end,entry.weight);}}
                const float center_limit=center_radius+entry.radius;if(center_limit*center_limit>square)center+=entry.weight;
            }else{
                center+=entry.weight;
                if(entry.radius-distance>inner_radius){for(auto& n:inner)n+=entry.weight;for(auto& n:outer)n+=entry.weight;}
                else{
                    if(entry.radius+distance>inner_radius){
                        const float angle=native_sensor_angle(dx,dy);
                        float value=inner_radius*inner_radius;value=value+square;value=value-entry.radius*entry.radius;
                        value=value/((distance+distance)*inner_radius);const float half=native_sensor_arc<true>(value);
                        range(outer,sector(angle-half),sector(angle+half),entry.weight);
                    }
                    for(auto& n:inner)n+=entry.weight;
                }
            }return false;
        }),entries.end());
    }
};
}
#endif
