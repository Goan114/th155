#ifndef TH155_NATIVE_SPRITE_GEOMETRY_H
#define TH155_NATIVE_SPRITE_GEOMETRY_H
#include "effect_math.h"

namespace th155 {
struct NativeSpriteTransform {float a,b,c,d,x,y,z;};
inline NativeSpriteTransform native_sprite_world(float x,float y,float direction,float sx,float sy,float radians) {
    // Retail 448d70 / 448fc0. CRT sin/cos and preprojected double vertices
    // differ from the matrix actually submitted by 43704e.
    float angle=radians*.5f,turn=angle*.15915493667125702f;
    float bias=turn<0?-8388608.f:8388608.f;
    float nearest=turn+bias;nearest=nearest-bias;
    float reduced=nearest*6.2831854820251465f;reduced=angle-reduced;
    const bool central=::fabs(double(reduced))<=1.5707963705062866f;
    if(!central)reduced=(reduced<0?-3.1415927410125732f:3.1415927410125732f)-reduced;
    float sine,cosine;EffectMath::quaternionSinCos(reduced,sine,cosine);
    if(!central)cosine=-cosine;
    float twice=sine+sine,diagonal=1.f-twice*sine,off=twice*cosine;
    NativeSpriteTransform result={direction*sx*diagonal,sy*off,-direction*sx*off,sy*diagonal,x,y,direction};
    return result;
}
inline void native_camera_projection(float left,float top,float right,float bottom,float (&matrix)[16],float offsetX=0,float offsetY=0) {
    // The original script rounds bounds independently. Zoom/360 loses a bit
    // when bottom-top differs from the unrounded viewport height.
    // Camera2D first builds viewport scale,then multiplies by its orthographic
    // reciprocal. Combining those divides changes rounding at moving views.
    const float px=(1280.f/(right-left))*((1.f/1280)+(1.f/1280));
    const float py=(720.f/(bottom-top))*((-1.f/720)+(-1.f/720));
    for(int i=0;i<16;++i)matrix[i]=0;
    matrix[0]=px;matrix[5]=py;matrix[10]=1.f/32768;
    // Retail applies the screen-space shake to projection before view*projection.
    const float shiftX=offsetX/1280.f,shiftY=offsetY/720.f;
    matrix[12]=-left*px+(-1.f+(shiftX+shiftX));matrix[13]=-top*py+(1.f+shiftY*-2.f);matrix[14]=.5f;matrix[15]=1;
}
inline void native_screen_effect_projection(float (&matrix)[16]) {
    native_camera_projection(0,0,1280,720,matrix);
    matrix[10]=1.f/1280;
}
inline void native_sprite_matrix(const NativeSpriteTransform& world,const NativeSpriteTransform& local,
                                 const float* projection,float (&matrix)[16]) {
    NativeSpriteTransform m;
    m.a=local.a*world.a+local.b*world.c;m.b=local.a*world.b+local.b*world.d;
    m.c=local.c*world.a+local.d*world.c;m.d=local.c*world.b+local.d*world.d;
    // The retail SIMD matrix multiply adds x/z and y/w lane pairs.
    m.x=local.x*world.a+(local.y*world.c+world.x);
    m.y=local.x*world.b+(local.y*world.d+world.y);
    const float px=projection[0],py=projection[5];
    for(int i=0;i<16;++i)matrix[i]=0;
    matrix[0]=m.a*px+0.f;matrix[1]=m.b*py+0.f;matrix[4]=m.c*px+0.f;matrix[5]=m.d*py+0.f;
    matrix[10]=world.z*projection[10];matrix[12]=m.x*px+projection[12];matrix[13]=m.y*py+projection[13];
    matrix[14]=.5f;matrix[15]=1;
}
}
#endif
