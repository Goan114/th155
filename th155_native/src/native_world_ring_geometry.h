#ifndef TH155_NATIVE_WORLD_RING_GEOMETRY_H
#define TH155_NATIVE_WORLD_RING_GEOMETRY_H
#include "effect_ring.h"
#include "native_effect_geometry.h"
#include "native_font_transform.h"
namespace th155 {
inline void native_world_ring_matrix(const EffectRing& ring,const float* attachment,float* output){
    float basis[9];EffectMath::eulerMatrix(ring.rotation,basis);float local[16]={};
    for(unsigned row=0;row<3;++row)for(unsigned col=0;col<3;++col)local[4*row+col]=basis[3*row+col];local[15]=1;
    native_font_multiply(local,attachment,output);
    memcpy(output+12,attachment+12,16); //4f2466/4efe50 copies the live root row.
}
inline void native_world_ring_vertices(const EffectRing& ring,std::vector<NativeEffectVertex>& output){
    output.clear();if(!ring.phase || ring.phase==4)return;
    output.reserve(12*ring.segments);
    for(unsigned sector=0;sector<ring.segments;++sector){float rows[2][15];ring.vertices(sector,rows[0]);ring.vertices(sector+1,rows[1]);
        for(unsigned index:{1u,4u,3u,1u,3u,0u,0u,3u,5u,0u,5u,2u}){NativeEffectVertex vertex={};const float* row=rows[index/3]+5*(index%3);memcpy(vertex.position,row,16);memcpy(&vertex.color,row+4,4);output.push_back(vertex);}
    }
}
}
#endif
