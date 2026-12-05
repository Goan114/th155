// Vector3.GetRadian441d90/GetDegree441da0;keep both degree multiplies in x87.
#ifndef TH155_NATIVE_VECTOR_H
#define TH155_NATIVE_VECTOR_H
#include <cmath>
#include <xmmintrin.h>
namespace th155 {
// Registered4419a0/4419e0 return a new vector. Addition loads the right
// operand first,which also determines the original NaN payload propagation.
inline float native_vector_binary(float left,float right,bool subtract){
#if defined(_MSC_VER) && defined(_M_IX86)
    float result;
    if(subtract){__asm {movss xmm0,left
                       subss xmm0,right
                       movss result,xmm0}}
    else {__asm {movss xmm0,right
                 addss xmm0,left
                 movss result,xmm0}}
    return result;
#else
    return _mm_cvtss_f32(subtract?_mm_sub_ss(_mm_set_ss(left),_mm_set_ss(right)):
        _mm_add_ss(_mm_set_ss(right),_mm_set_ss(left)));
#endif
}
// Registered441a20/441ac0:retain scalar SSE operand order and the
// original zero-vector result (NaNs),without a synthetic fallback axis.
inline void native_vector_multiply(float& x,float& y,float& z,float scale){
    const auto factor=_mm_set_ss(scale);
    x=_mm_cvtss_f32(_mm_mul_ss(_mm_set_ss(x),factor));
    y=_mm_cvtss_f32(_mm_mul_ss(_mm_set_ss(y),factor));
    z=_mm_cvtss_f32(_mm_mul_ss(_mm_set_ss(z),factor));
}
inline void native_vector_normalize(float& x,float& y,float& z){
    const auto vx=_mm_set_ss(x),vy=_mm_set_ss(y),vz=_mm_set_ss(z);
    const auto square=_mm_add_ss(_mm_add_ss(_mm_mul_ss(vx,vx),_mm_mul_ss(vy,vy)),_mm_mul_ss(vz,vz));
    const auto inverse=_mm_div_ss(_mm_set_ss(1.f),_mm_sqrt_ss(square));
    x=_mm_cvtss_f32(_mm_mul_ss(inverse,vx));
    y=_mm_cvtss_f32(_mm_mul_ss(inverse,vy));
    z=_mm_cvtss_f32(_mm_mul_ss(inverse,vz));
}
// Registered441cc0/441d20 rotate XY in place;Z is unchanged.
inline void native_vector_rotate(float& x,float& y,float angle,bool degrees){
    if(degrees)angle=angle*0.01745329238474369f;
    const float sine=float(::sin(double(angle))),cosine=float(::cos(double(angle)));
    const float next_y=x*sine+y*cosine;
    x=x*cosine-y*sine;y=next_y;
}
inline float native_vector_angle(float x,float y,bool degrees){float result;
#if defined(_MSC_VER) && defined(_M_IX86)
    const float half_turn=180.f,inverse_pi=0.31830987334251404f;
    __asm {fld y
           fld x
           fpatan}
    if(degrees){__asm {fmul half_turn
                      fmul inverse_pi}}
    __asm {fstp result}
#else
    long double angle=std::atan2(static_cast<long double>(y),static_cast<long double>(x));
    if(degrees)angle=angle*180.f*0.31830987334251404f;
    result=float(angle);
#endif
    return result;
}
}
#endif
