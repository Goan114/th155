#ifndef TH155_NATIVE_AUXILIARY_POINT_GEOMETRY_H
#define TH155_NATIVE_AUXILIARY_POINT_GEOMETRY_H
#include "effect_point.h"
#include "native_effect_geometry.h"
namespace th155 {
//50f650 emits current primary coordinates plus separate mask/flow UV pairs.
//The three-texture branch does not use the basic three-frame sheet blend.
inline bool native_auxiliary_point_quad(const EffectPoint& point,const RenderRow& row,const NativePointMaterial& material,NativeEffectVertex(&quad)[4]){
    auto primary=material;primary.animated=0;
    if(!native_point_quad(row,primary,quad))return false;
    for(unsigned layer=0;layer<2;++layer){
        const float width=EffectPoint::real(point.descriptor+0x48+52*layer),height=EffectPoint::real(point.descriptor+0x4c+52*layer);
        for(unsigned corner=0;corner<4;++corner){
            quad[corner].uv[2+2*layer]=point.auxiliaryU[layer]+(corner==1 || corner==2?width:0);
            quad[corner].uv[3+2*layer]=point.auxiliaryV[layer]+(corner>=2?height:0);
        }
    }
    return true;
}
}
#endif
