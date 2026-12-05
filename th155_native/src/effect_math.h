// Restricted EFT vector operations reconstructed from retail SSE paths.
#ifndef TH155_EFFECT_MATH_H
#define TH155_EFFECT_MATH_H
#include <math.h>
#if defined(_MSC_VER) && defined(_M_IX86)
extern "C" void __libm_sse2_acosf();
#endif
namespace EffectMath {
// Retail 4a8970 uses the v140 SSE acosf approximation. Its result can
// differ by one binary32 unit from rounding the double-precision acos.
inline float directionAngle(float dot) {
#if defined(_MSC_VER) && defined(_M_IX86)
    float result;
    __asm {movss xmm0,dot
           call __libm_sse2_acosf
           movss result,xmm0}
    return result;
#else
    return float(::acos(double(dot)));
#endif
}
inline void normalize(float& x,float& y,float& z) {
    float length=x*x;length=length+y*y;length=length+z*z;
    length=float(::sqrt(double(length)));
    if(length) {x=x/length;y=y/length;z=z/length;}
    else x=y=z=0;
}
// 448d70, limited to half-angles inside [-pi/2,pi/2]. The emitter's
// fixed -90 degree Y rotation uses this polynomial, not CRT sin/cos.
inline void quaternionSinCos(float angle,float& sine,float& cosine) {
    float square=angle*angle;
    float value=-2.388985897994189e-08f;
    value=value*square;value=value+2.7525561563379597e-06f;
    value=value*square;value=value-0.00019840874301735312f;
    value=value*square;value=value+0.008333330973982811f;
    value=value*square;value=value-0.1666666716337204f;
    value=value*square;value=value+1.0f;sine=value*angle;
    value=-2.605161455448979e-07f;
    value=value*square;value=value+2.47604948526714e-05f;
    value=value*square;value=value-0.0013888378161936998f;
    value=value*square;value=value+0.04166663810610771f;
    value=value*square;value=value-0.5f;
    value=value*square;cosine=value+1.0f;
}
// 448d70 range reduction and 448eb0/448fc0 Euler quaternion/matrix order.
inline void eulerMatrixRadians(const float* radians,float* matrix) {
    float s[3],c[3];
    for(unsigned axis=0;axis<3;++axis) {
        float angle=radians[axis]*0.5f;
        float turn=angle*0.15915493667125702f;
        float bias=turn<0?-8388608.0f:8388608.0f;
        float nearest=turn+bias;nearest=nearest-bias;
        float reduced=nearest*6.2831854820251465f;reduced=angle-reduced;
        bool central=::fabs(double(reduced))<=1.5707963705062866f;
        if(!central)reduced=(reduced<0?-3.1415927410125732f:3.1415927410125732f)-reduced;
        quaternionSinCos(reduced,s[axis],c[axis]);
        if(!central)c[axis]=-c[axis];
    }
    float q[4],a,b;
    // Each product follows the retail SIMD lane order.
    a=c[0]*s[1];a=a*s[2];b=s[0]*c[1];b=b*c[2];q[0]=a+b;
    a=-s[0];a=a*c[1];a=a*s[2];b=c[0]*s[1];b=b*c[2];q[1]=a+b;
    a=-s[0];a=a*s[1];a=a*c[2];b=c[0]*c[1];b=b*s[2];q[2]=a+b;
    a=s[0]*s[1];a=a*s[2];b=c[0]*c[1];b=b*c[2];q[3]=a+b;
    float twice[3]={q[0]+q[0],q[1]+q[1],q[2]+q[2]};
    matrix[0]=(1.0f-twice[1]*q[1])-twice[2]*q[2];
    matrix[4]=(1.0f-twice[0]*q[0])-twice[2]*q[2];
    matrix[8]=(1.0f-twice[0]*q[0])-twice[1]*q[1];
    a=twice[0]*q[1];b=q[3]*twice[2];matrix[1]=a+b;matrix[3]=a-b;
    a=twice[0]*q[2];b=q[3]*twice[1];matrix[2]=a-b;matrix[6]=a+b;
    a=twice[1]*q[2];b=q[3]*twice[0];matrix[5]=a+b;matrix[7]=a-b;
}
inline void eulerMatrix(const float* degrees,float* matrix) {
    float radians[3];for(unsigned axis=0;axis<3;++axis)radians[axis]=degrees[axis]*0.01745329238474369f;
    eulerMatrixRadians(radians,matrix);
}
inline void approachDirection(float& x,float& y,float& z,float tx,float ty,float tz) {
    float dot=x*tx;dot=dot+y*ty;dot=dot+z*tz;
    if(dot<-1)dot=-1;if(dot>1)dot=1;
    float angle=directionAngle(dot),sine=float(::sin(double(angle)));
    if(::fabs(double(sine))<0.00001) {x=tx;y=ty;z=tz;return;}
    float a=1.0f-0.1f;a=a*angle;a=float(::sin(double(a)));
    float b=angle*0.1f;b=float(::sin(double(b)));
    x=(x*a+tx*b)/sine;y=(y*a+ty*b)/sine;z=(z*a+tz*b)/sine;
    normalize(x,y,z);
}
}
#endif
