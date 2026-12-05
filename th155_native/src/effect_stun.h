// EF_StanStar's two EFT records, in retail descriptor order.
#ifndef TH155_EFFECT_STUN_H
#define TH155_EFFECT_STUN_H
#include <string>
#include "effect_spiral.h"

struct EffectStun {
    EffectEmission stars;
    EffectSpiralEmitter spiral;
    std::vector<EffectPoint> points;
    std::string text;
    float x,y;
    EffectStun(const unsigned char* data,EffectRandomPool& random):
        stars(0,data+36,EffectPoint::real(data+20),random),spiral(data+508,random),x(0),y(0) {
        points.reserve(EffectPoint::word(stars.descriptor+0xdc));
    }
    void advance(float px,float py,float direction) {
        x=px;y=py;
        if(stars.advance()) {
            const unsigned char* p=stars.descriptor;
            for(unsigned n=0;n<p[0xe2] && points.size()<EffectPoint::word(p+0xdc);++n) {
                points.push_back(EffectPoint(0,p,*stars.random,stars.scale,0,0,direction,0,0,1,stars.shapePhase));
                stars.shapePhase=stars.shapePhase+EffectPoint::real(p+0x108);
            }
            stars.finish();
        }
        for(unsigned i=0;i<points.size();) {
            if(points[i].advance())++i;else points.erase(points.begin()+i);
        }
        // Motion 20 uses an identity PAT layer and no actor rotation. Facing mirrors X and Z.
        // Retail's unrotated spiral path retains each particle's birth matrix.
        const float parent[16]={direction,0,0,0,0,1,0,0,0,0,direction,0,x,y,0,1};
        spiral.advance(parent);
    }
};
#endif
