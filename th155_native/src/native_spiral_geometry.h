#ifndef TH155_NATIVE_SPIRAL_GEOMETRY_H
#define TH155_NATIVE_SPIRAL_GEOMETRY_H
#include "effect_spiral.h"
#include "native_effect_geometry.h"
namespace th155 {
inline void native_spiral_vertices(const EffectSpiral& particle,const float* camera,std::vector<NativeEffectVertex>& output,const unsigned char* texture=nullptr){
    if(particle.phase==4)return;
    NativeEffectVertex bands[2][3]={};float previous[3]={},u=texture?EffectPoint::real(texture+0xc):0;
    for(unsigned i=0;i<particle.count;++i){
        float positions[9];uint32_t colors[3];particle.vertices(i,camera,positions,colors);
        auto& band=bands[i&1];
        for(unsigned j=0;j<3;++j){memcpy(band[j].position,positions+3*j,12);band[j].color=colors[j];}
        if(texture){
            if(i){const float x=positions[0]-previous[0],y=positions[1]-previous[1],z=positions[2]-previous[2];
                float distance=x*x;distance=distance+z*z;distance=distance+y*y;distance=float(::sqrt(double(distance)));
                float increment=distance*0.01f;increment=EffectPoint::real(texture+0x14)*increment;u=u+increment;}
            const float v=EffectPoint::real(texture+0x10),repeat=EffectPoint::real(texture+0x18);
            for(unsigned j=0;j<3;++j)band[j].uv[0]=u;
            band[0].uv[1]=repeat*0.5f+v;band[1].uv[1]=v+repeat;band[2].uv[1]=v;
            memcpy(previous,positions,12);
        }
        if(i)for(unsigned n:{1u,4u,0u,4u,3u,0u,0u,3u,2u,3u,5u,2u})
            output.push_back(bands[n<3?(i-1)&1:i&1][n%3]);
    }
}
}
#endif
