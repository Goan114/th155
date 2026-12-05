#ifndef TH155_NATIVE_EMBEDDED_RING_GEOMETRY_H
#define TH155_NATIVE_EMBEDDED_RING_GEOMETRY_H
#include "effect_ring.h"
#include "native_effect_geometry.h"
#include "native_world_ring_geometry.h"
namespace th155 {
inline void native_embedded_ring_vertices(const EffectRing& ring,std::vector<NativeEffectVertex>& output){
    std::vector<NativeEffectVertex> polar((ring.segments+1)*3);
    for(unsigned segment=0;segment<=ring.segments;++segment){float raw[15];ring.vertices(segment,raw);
        for(unsigned band=0;band<3;++band){auto& v=polar[segment*3+band];v={};memcpy(v.position,raw+5*band,16);memcpy(&v.color,raw+5*band+4,4);}}
    output.clear();output.reserve(ring.segments*12);
    for(unsigned sector=0;sector<ring.segments;++sector){const unsigned a=3*sector;
        for(unsigned index:{a+1,a+4,a+3,a+1,a+3,a,a,a+3,a+5,a,a+5,a+2})output.push_back(polar[index]);}
}
inline RenderRow native_embedded_ring_row(const EffectRing& ring,const float* attachment,bool textured){
    float matrix[16];
    if(ring.billboard)ring.matrix(attachment[12],attachment[13],attachment[14],matrix);
    else native_world_ring_matrix(ring,attachment,matrix);
    RenderRow row;
    if(textured){
        row={double(ring.age),double(ring.phase),ring.opacity,double(ring.segments),ring.uOffset,ring.vOffset,ring.uvWidth,ring.uvHeight};
        row.insert(row.end(),ring.geometry,ring.geometry+9);
        for(auto color:ring.colors)row.push_back(double(color));
    }else row={double(ring.age),double(ring.phase),ring.opacity,ring.outer,ring.inner,ring.middle,double(ring.colors[0]),double(ring.colors[1]),double(ring.colors[2])};
    row.insert(row.end(),matrix,matrix+16);return row;
}
}
#endif
