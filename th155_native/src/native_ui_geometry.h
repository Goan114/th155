#ifndef TH155_NATIVE_UI_GEOMETRY_H
#define TH155_NATIVE_UI_GEOMETRY_H
#include <xmmintrin.h>
// Clipping/interpolation arithmetic adapted from Mesa 22.3.6 draw_pipe_clip.c
// lp_state_setup.c and lp_setup_tri.c. See THIRD_PARTY_NOTICES.md for license.

namespace th155 {
struct NativeUiVertex {float x,y,u,v;bool clipped;};
struct NativeUiTriangle {NativeUiVertex vertex[3];float dx[2],dy[2],origin[2];};

// llvmpipe triangle setup snaps viewport coordinates after subtracting the
// half-pixel center. Preserve its nearest-even 8-bit subpixel rounding when
// submitting the same screen triangle to the Windows rasterizer.
inline void native_ui_snap_position(float x,float y,float& clipX,float& clipY) {
    const float px=float(double(x)*640.+640.),py=float(double(y)*-360.+360.);
    const float sx=float(_mm_cvtss_si32(_mm_set_ss((px-.5f)*256.f)))/256.f+.5f;
    const float sy=float(_mm_cvtss_si32(_mm_set_ss((py-.5f)*256.f)))/256.f+.5f;
    clipX=sx/640.f-1;clipY=1-sy/360.f;
}

// Match the capture backend's clip-then-interpolate order. A scaled title
// highlight crosses the client boundary: using the uncut quad changes its UVs.
inline unsigned native_ui_triangles(const NativeUiVertex quad[4],NativeUiTriangle out[14],bool strip=true,bool clip=true) {
    // Triangle-strip assembly preserves the first provoking vertex, including
    // the reversed winding of the second triangle (1,3,2).
    unsigned count=0;const unsigned indices[2][3]={{0,1,2},{strip?1u:0u,strip?3u:2u,strip?2u:3u}};
    for(unsigned triangle=0;triangle<2;++triangle) {
        NativeUiVertex polygon[10],next[10];unsigned n=3;
        for(unsigned i=0;i<3;++i)polygon[i]=quad[indices[triangle][i]];
        for(unsigned plane=0;plane<(clip?4u:0u);++plane) {
            // The reference backend flips Y. Clip the lower edge before the
            // upper edge when a rotating quad intersects both of them.
            const float sign=(plane==1 || plane==2)?1.f:-1.f;unsigned size=0;
            for(unsigned i=0;i<n;++i) {
                const auto& a=polygon[i];const auto& b=polygon[(i+1)%n];
                const float da=(plane<2?a.x:a.y)*sign+1.f,db=(plane<2?b.x:b.y)*sign+1.f;
                if(da>=0)next[size++]=a;
                if((da>=0)!=(db>=0)) {
                    // Interpolate from the nearer endpoint, as the original
                    // validation backend does when splitting a clipped edge.
                    const bool nearA=(da<0?-da:da)<(db<0?-db:db);
                    const auto& start=nearA?a:b;const auto& end=nearA?b:a;
                    const float t=nearA?-da/(db-da):db/(db-da);
                    // Keep the endpoint difference wide until interpolation ends.
                    // Early float rounding changes UV at doubly clipped corners.
                    next[size++]={float((double(end.x)-start.x)*t+start.x),float((double(end.y)-start.y)*t+start.y),
                                  float((double(end.u)-start.u)*t+start.u),float((double(end.v)-start.v)*t+start.v),true};
                }
            }
            n=size;for(unsigned i=0;i<n;++i)polygon[i]=next[i];
        }
        for(unsigned i=2;i<n;++i) {
            NativeUiTriangle t={};t.vertex[0]=polygon[0];t.vertex[1]=polygon[i-1];t.vertex[2]=polygon[i];
            float x[3],y[3];
            for(unsigned j=0;j<3;++j) {
                const auto& v=t.vertex[j];
                // The reference viewport retains product precision through
                // translation for clipped vertices as well. Round only once;
                // a clipped coordinate near -1 otherwise shifts the UV origin.
                x[j]=float(double(v.x)*640.+640.);
                y[j]=float(double(v.y)*-360.+360.);
            }
            int fixedX[3],fixedY[3];
            for(unsigned j=0;j<3;++j) {
                fixedX[j]=_mm_cvtss_si32(_mm_set_ss((x[j]-.5f)*256.f));
                fixedY[j]=_mm_cvtss_si32(_mm_set_ss((y[j]-.5f)*256.f));
            }
            const long long winding=static_cast<long long>(fixedX[0]-fixedX[1])*(fixedY[2]-fixedY[0])-
                                    static_cast<long long>(fixedX[2]-fixedX[0])*(fixedY[0]-fixedY[1]);
            if(winding<0) {
                const auto vertex=t.vertex[1];t.vertex[1]=t.vertex[2];t.vertex[2]=vertex;
                float value=x[1];x[1]=x[2];x[2]=value;value=y[1];y[1]=y[2];y[2]=value;
            }
            const float dx01=x[0]-x[1],dy01=y[0]-y[1],dx20=x[2]-x[0],dy20=y[2]-y[0];
            const float area=dx01*dy20-dy01*dx20;
            if(area==0)continue;
            const float inverse=1.f/area;
            const float ax=dx01*inverse,ay=dy01*inverse,bx=dx20*inverse,by=dy20*inverse;
            for(unsigned channel=0;channel<2;++channel) {
                const float a=channel?t.vertex[0].v:t.vertex[0].u;
                const float b=channel?t.vertex[1].v:t.vertex[1].u;
                const float c=channel?t.vertex[2].v:t.vertex[2].u;
                t.dx[channel]=(a-b)*by-(c-a)*ay;
                t.dy[channel]=(c-a)*ax-(a-b)*bx;
                t.origin[channel]=a-(t.dx[channel]*(x[0]-.5f)+t.dy[channel]*(y[0]-.5f));
            }
            out[count++]=t;
        }
    }
    return count;
}
}
#endif
