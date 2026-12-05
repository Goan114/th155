#ifndef TH155_NATIVE_CARTESIAN_RING_GEOMETRY_H
#define TH155_NATIVE_CARTESIAN_RING_GEOMETRY_H
#include "effect_ring.h"
#include "native_effect_geometry.h"
namespace th155 {
//4f1840 type4/5:three independently scaled UV layers. Keep the retail
// middle-band subtraction/multiply/add ordering and per-update UV offsets.
inline void native_masked_ring_vertices(const EffectRing& ring,std::vector<NativeEffectVertex>& output){
    float scales[3][3][2];const float inner=ring.inner*.01f,outer=ring.outer*.01f;
    for(unsigned layer=0;layer<3;++layer)for(unsigned axis=0;axis<2;++axis){
        scales[layer][0][axis]=inner*ring.textureSize[layer][axis];
        scales[layer][2][axis]=outer*ring.textureSize[layer][axis];
        float value=scales[layer][2][axis]-scales[layer][0][axis];value=value*ring.softness;
        scales[layer][1][axis]=value+scales[layer][0][axis];
    }
    std::vector<NativeEffectVertex> polar(3*(ring.segments+1));
    for(unsigned segment=0;segment<=ring.segments;++segment){
        float raw[15];ring.vertices(segment,raw);const float sine=float(::sin(double(raw[3]))),cosine=float(::cos(double(raw[3])));
        for(unsigned band=0;band<3;++band){const unsigned b=band==0?1:band==1?2:0;auto& v=polar[3*segment+band];v={};memcpy(v.position,raw+5*band,16);memcpy(&v.color,raw+5*band+4,4);
            for(unsigned layer=0;layer<3;++layer){
                v.uv[2*layer]=ring.textureOffset[layer][0]+scales[layer][b][0]*sine;
                v.uv[2*layer+1]=ring.textureOffset[layer][1]+scales[layer][b][1]*cosine;
            }
        }
    }
    output.clear();output.reserve(12*ring.segments);
    for(unsigned sector=0;sector<ring.segments;++sector){const unsigned a=3*sector;for(unsigned i:{a+1,a+4,a+3,a+1,a+3,a,a,a+3,a+5,a,a+5,a+2})output.push_back(polar[i]);}
}
//4f1840 type5 primary UVs;secondary/flow textures remain a separate material.
inline void native_cartesian_ring_vertices(const EffectRing& ring,std::vector<NativeEffectVertex>& output){
    output.clear();if(!ring.phase || ring.phase==4)return;
    float uvScale[3][2];const float inner=ring.inner*.01f,outer=ring.outer*.01f;
    const float dimensions[2]={ring.uvWidth,ring.uvHeight};
    for(unsigned axis=0;axis<2;++axis){uvScale[0][axis]=inner*dimensions[axis];uvScale[2][axis]=outer*dimensions[axis];
        float difference=uvScale[2][axis]-uvScale[0][axis];difference=difference*ring.softness;uvScale[1][axis]=difference+uvScale[0][axis];}
    std::vector<NativeEffectVertex> polar(3*(ring.segments+1));
    for(unsigned segment=0;segment<=ring.segments;++segment){
        const float angle=((360.f/ring.segments)*segment)*0.01745329238474369f;
        const float sine=float(::sin(double(angle))),cosine=float(::cos(double(angle)));
        for(unsigned band=0;band<3;++band){const unsigned b=band==0?1:band==1?2:0;auto& vertex=polar[3*segment+band];vertex={};
            for(unsigned i=0;i<3;++i)vertex.position[i]=ring.geometry[3*b+i];vertex.position[3]=angle;
            vertex.color=render_argb(ring.colors[b],ring.opacity);
            vertex.uv[0]=ring.uOffset+uvScale[b][0]*sine;vertex.uv[1]=ring.vOffset+uvScale[b][1]*cosine;
        }
    }
    output.reserve(12*ring.segments);
    for(unsigned sector=0;sector<ring.segments;++sector){const unsigned a=3*sector;for(unsigned i:{a+1,a+4,a+3,a+1,a+3,a,a,a+3,a+5,a,a+5,a+2})output.push_back(polar[i]);}
}
}
#endif
