// Actor2D point0..2 coordinates496eb0/497030/497110..4973b0.
#ifndef TH155_NATIVE_ACTOR_POINTS_H
#define TH155_NATIVE_ACTOR_POINTS_H
#include <cmath>
#if defined(_MSC_VER) && defined(_M_IX86)
extern "C" void __libm_sse2_sinf();
extern "C" void __libm_sse2_cosf();
#endif
namespace th155 {
struct NativeActorPointPose {float x,y,direction,ox,oy,sx,sy,rz;};
template<bool Cosine>
#if defined(_MSC_VER) && defined(_M_IX86)
__declspec(noinline)
#endif
inline float native_actor_point_trig(float angle){float value;
#if defined(_MSC_VER) && defined(_M_IX86)
    if(Cosine){__asm {movss xmm0,angle
                     call __libm_sse2_cosf
                     movss value,xmm0}}
    else{__asm {movss xmm0,angle
                call __libm_sse2_sinf
                movss value,xmm0}}
#else
    value=Cosine ? ::cosf(angle) : ::sinf(angle);
#endif
    return value;
}
inline float native_actor_point(const NativeActorPointPose& p,int px,int py,bool vertical){
    float dx=float(px)-p.ox;dx=dx*p.sx;dx=dx*p.direction;
    float dy=float(py)-p.oy;dy=dy*p.sy;
    if(p.rz!=0.f){
        // Original rotated branch subtracts the origin again after scaling.
        // Keep this behavior rather than reusing the sprite transform matrix.
        const float sine=native_actor_point_trig<false>(p.direction*p.rz),cosine=native_actor_point_trig<true>(p.rz);
        dx=dx-p.ox;dy=dy-p.oy;
        if(vertical){float out=sine*dx;const float base=p.y+p.oy;out=out+base;return out+cosine*dy;}
        float out=cosine*dx;const float base=p.x+p.ox;out=out+base;return out-sine*dy;
    }
    const float position=vertical?p.y:p.x,delta=vertical?dy:dx,origin=vertical?p.oy:p.ox;float out;
#if defined(_MSC_VER) && defined(_M_IX86)
    __asm {fld position
           fadd delta
           fadd origin
           fstp out}
#else
    out=float(static_cast<long double>(position)+delta+origin);
#endif
    return out;
}
inline void native_actor_get_point(const NativeActorPointPose& p,int px,int py,float* out){
    // Registered4942d0 differs from the scalar getters:its unrotated sums
    // round after each SSE add,and it preserves the destination's Z word.
    if(p.rz!=0.f){out[0]=native_actor_point(p,px,py,false);out[1]=native_actor_point(p,px,py,true);return;}
    float dx=(float(px)-p.ox)*p.sx;dx=dx*p.direction;
    const float dy=(float(py)-p.oy)*p.sy;
    out[0]=(p.x+dx)+p.ox;out[1]=(p.y+dy)+p.oy;
}
}
#endif
