//553de0:dynamic sprite positions and texture rectangle use binary32 steps.
#ifndef TH155_NATIVE_DYNAMIC_RECTANGLE_H
#define TH155_NATIVE_DYNAMIC_RECTANGLE_H
#include <array>
namespace th155 {
struct NativeDynamicVertex {float x,y,z,u,v;};
inline std::array<NativeDynamicVertex,4> native_dynamic_rectangle(unsigned width,unsigned height,float left,float top,float span_x,float span_y){
    const float du=1.f/float(width),dv=1.f/float(height);
    const float u0=du*left,v0=dv*top,u1=(left+span_x)*du,v1=(top+span_y)*dv;
    return {{{0,0,0,u0,v0},{span_x,0,0,u1,v0},{0,span_y,0,u0,v1},{span_x,span_y,0,u1,v1}}};
}
}
#endif
