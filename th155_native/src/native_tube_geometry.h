#ifndef TH155_NATIVE_TUBE_GEOMETRY_H
#define TH155_NATIVE_TUBE_GEOMETRY_H
#include "native_effect_geometry.h"
namespace th155 {
inline float native_vertex_channel(std::uint32_t color,unsigned channel){return float((color>>(8*channel))&255u)*(1.f/255.f);}
inline void native_set_vertex_channel(std::uint32_t& color,unsigned channel,float value){
    const auto byte=std::uint32_t(int(value*255.f))&255u;
    const auto shift=8*channel;color=(color&~(255u<<shift))|(byte<<shift);
}
struct NativeTubeInput {
    unsigned segments,width,height;
    float anime[7]; // left,top,width,height,radius0,radius1,length
    std::uint32_t color[2];
};
inline void native_tube_vertices(const NativeTubeInput& input,std::vector<NativeEffectVertex>& vertices){
    //55ac40 divides each segment index directly;unlike55a3a0,it does not
    // multiply a precomputed segment reciprocal or stagger the second rim.
    const float du=1.f/input.width,dv=1.f/input.height;
    const float top=input.anime[1]*dv,bottom=(input.anime[1]+input.anime[3])*dv;
    vertices.resize((input.segments+1)*2);
    for(unsigned i=0;i<=input.segments;++i){
        const float fraction=float(i)/float(input.segments),angle=fraction*6.283184051513672f;
        const float cosine=::cosf(angle),sine=::sinf(angle),u=(fraction*input.anime[2]+input.anime[0])*du;
        auto& a=vertices[2*i];auto& b=vertices[2*i+1];a={};b={};
        a.position[0]=cosine*input.anime[4];a.position[2]=sine*input.anime[4];
        b.position[0]=cosine*input.anime[5];b.position[1]=input.anime[6];b.position[2]=sine*input.anime[5];
        a.color=input.color[0];b.color=input.color[1];a.uv[0]=b.uv[0]=u;a.uv[1]=top;b.uv[1]=bottom;
    }
}
}
#endif
