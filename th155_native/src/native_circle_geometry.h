#ifndef TH155_NATIVE_CIRCLE_GEOMETRY_H
#define TH155_NATIVE_CIRCLE_GEOMETRY_H
#include "native_effect_geometry.h"

namespace th155 {
struct NativeCircleMaterial {
    unsigned texture,segments,blend,color;
    float matrix[16];
};
struct NativeCircleInput {
    unsigned segments,width,height;
    float anime[6];
    std::uint32_t color[2];
};
inline void native_circle_vertices(const NativeCircleInput& input,std::vector<NativeEffectVertex>& vertices) {
    // Retail 55a3a0: the outer ring is offset by half a segment in both
    // angular position and U; normalized coordinates multiply reciprocals.
    const float step=1.f/input.segments,du=1.f/input.width,dv=1.f/input.height;
    const float top=input.anime[1]*dv,bottom=(input.anime[1]+input.anime[3])*dv;
    vertices.resize((input.segments+1)*2);
    for(unsigned i=0;i<=input.segments;++i) {
        float fraction=step*float(i),outer=(float(i)+.5f)*step;
        // Retail's literal at 84cdfc is 0x40c90fd8, below rounded 2*pi.
        float angle=fraction*6.283184051513672f,outerAngle=outer*6.283184051513672f;
        auto& a=vertices[2*i];auto& b=vertices[2*i+1];a={};b={};
        a.position[0]=::cosf(angle)*input.anime[4];a.position[1]=::sinf(angle)*input.anime[4];
        b.position[0]=::cosf(outerAngle)*input.anime[5];b.position[1]=::sinf(outerAngle)*input.anime[5];
        a.color=input.color[0];b.color=input.color[1];
        a.uv[0]=(fraction*input.anime[2]+input.anime[0])*du;a.uv[1]=top;
        b.uv[0]=(outer*input.anime[2]+input.anime[0])*du;b.uv[1]=bottom;
    }
}
}
#endif
