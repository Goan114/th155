// Retail tEftOrb curves and CPU sphere stream:4f87e0,4f8950,4f96a0,4f9870.
#ifndef TH155_EFFECT_ORB_H
#define TH155_EFFECT_ORB_H
#include "effect_emitter_clock.h"
#include "native_effect_geometry.h"
#if defined(_MSC_VER) && defined(_M_IX86)
extern "C" void __libm_sse2_sinf();
extern "C" void __libm_sse2_cosf();
#endif
struct EffectOrb:EffectEmitterClock {
    const unsigned char* source;
    float scale,sizeWeight,colorWeight,height,u,v;
    EffectCurve::Clock sizeClock,colorClock,heightClock;
    static bool supported(const unsigned char* p){
        // The checked shion_vanish sphere uses one static texture and the
        // original CPU Cartesian stream. Other shader/layout modes stay gated.
        return EffectPoint::word(p)==288 && p[2]==4 && !p[4] &&
            !EffectPoint::dword(p+0xdc) && p[0xe0]==32 && p[0xe1]==32 &&
            !p[0x26] && !EffectPoint::dword(p+0x3c) && !EffectPoint::dword(p+0x70) &&
            p[0xb0]==4 && EffectPoint::dword(p+8)>2 && p[0xf6]==100 && p[0xf7]==8 &&
            EffectCurve::supported(p[0xf4]) && p[0x110]==1 && EffectCurve::supported(p[0x111]) &&
            EffectCurve::supported(p[0x11c]) && EffectPoint::real(p+0x114)==0 && EffectPoint::real(p+0x118)==0;
    }
    explicit EffectOrb(const unsigned char* p,float gameScale=1):EffectEmitterClock(p),source(p),scale(gameScale),
        sizeWeight(0),colorWeight(0),height(EffectPoint::real(p+0x114)),u(EffectPoint::real(p+0xc)),v(EffectPoint::real(p+0x10)),
        sizeClock(1,p[0xf4],p[0xf5],float(total),0,1),
        colorClock(p[0x110],p[0x111],p[0x112],float(total),0,1),
        heightClock(EffectPoint::real(p+0x114)==EffectPoint::real(p+0x118)?0:1,p[0x11c],p[0x11d],float(total),EffectPoint::real(p+0x114),EffectPoint::real(p+0x118)){}
    bool advance(){
        if(!advanceClock())return phase!=4;
        sizeWeight=sizeClock.advance(1);colorWeight=colorClock.advance(1);height=heightClock.advance(1);
        u=u+EffectPoint::real(source+0x1c);v=v+EffectPoint::real(source+0x20);sampleOpacity();return phase!=4;
    }
    // The CRT helper uses an internal SSE convention;keep its clobbers inside
    // a normal C++ call boundary,as with the existing actor-point helpers.
#if defined(_MSC_VER) && defined(_M_IX86)
    __declspec(noinline)
#endif
    static float sine(float angle){
#if defined(_MSC_VER) && defined(_M_IX86)
        float result;__asm {movss xmm0,angle
                           call __libm_sse2_sinf
                           movss result,xmm0}return result;
#else
        return ::sinf(angle);
#endif
    }
#if defined(_MSC_VER) && defined(_M_IX86)
    __declspec(noinline)
#endif
    static float cosine(float angle){
#if defined(_MSC_VER) && defined(_M_IX86)
        float result;__asm {movss xmm0,angle
                           call __libm_sse2_cosf
                           movss result,xmm0}return result;
#else
        return ::cosf(angle);
#endif
    }
    static uint32_t interpolate(uint32_t a,uint32_t b,float weight){
        uint32_t out=0;for(unsigned c=0;c<4;++c){const int low=(a>>(8*c))&255,high=(b>>(8*c))&255;
            const float delta=float(high-low)*weight;out|=(unsigned(int(delta+float(low)))&255)<<(8*c);}return out;
    }
    void parameters(float* p)const{
        for(unsigned i=0;i<3;++i){uint32_t color=interpolate(EffectPoint::dword(source+0xf8+8*i),EffectPoint::dword(source+0xfc+8*i),colorWeight);
            float alpha=float(color>>24)*opacity;alpha=(std::max)(0.f,(std::min)(255.f,alpha));color=(color&0xffffff)|(unsigned(int(alpha))<<24);memcpy(p+i,&color,4);}
        p[3]=((EffectPoint::real(source+0xe8)-EffectPoint::real(source+0xe4))*sizeWeight+EffectPoint::real(source+0xe4))*scale;
        p[4]=((EffectPoint::real(source+0xf0)-EffectPoint::real(source+0xec))*sizeWeight+EffectPoint::real(source+0xec))*scale;
    }
    void vertex(const float* p,const float* matrix,th155::NativeEffectVertex& out)const{
        const float latitude=p[7]*3.1415927410125732f;
        const float radial=sine(latitude);
        float x=sine(p[5])*p[3];x=x*radial;
        float y=cosine(p[5])*p[3];y=y*radial;
        float axial=sine(1.5707963705062866f-latitude);
        const unsigned flags=EffectPoint::dword(source+0xdc);
        if((flags&3)==1)axial=axial-1.f;else if((flags&3)==2)axial=axial+1.f;
        float z=p[4]*axial;z=z+height;
        out={};for(unsigned c=0;c<3;++c){float value=y*matrix[4+c];value=value+x*matrix[c];value=value+z*matrix[8+c];out.position[c]=value+matrix[12+c];}
        uint32_t colors[3];memcpy(colors,p,12);float weight=p[7]+p[7];unsigned start=0;
        if(weight>=1.f){weight=weight-1.f;start=1;}
        uint32_t color=interpolate(colors[start],colors[start+1],weight);
        out.color=(color&0xff00ff00)|((color&255)<<16)|((color>>16)&255);
        if(((flags&4) && p[7]<0.00001f) || ((flags&8) && p[7]>float(source[0xf6])*.01f-0.00001f))out.color&=0xffffff;
        out.uv[0]=EffectPoint::real(source+0x14)*p[6]+u;out.uv[1]=v+EffectPoint::real(source+0x18)*p[7];
    }
    void stream(const float* matrix,std::vector<th155::NativeEffectVertex>& vertices)const{
        const unsigned columns=source[0xe0],rows=source[0xe1];vertices.resize((columns+1)*rows);float p[8]={};parameters(p);
        for(unsigned row=0;row<rows;++row)for(unsigned col=0;col<=columns;++col){
            p[5]=(6.2831854820251465f/float(columns))*float(col);
            if(source[0xf7])p[5]=float(static_cast<signed char>(source[0xf7]))*.01745329238474369f*float(row)+p[5];
            p[6]=float(col)/float(columns);p[7]=(float(row)/float(rows-1))*(float(source[0xf6])*.009999999776482582f);
            vertex(p,matrix,vertices[row*(columns+1)+col]);}
    }
    void indices(std::vector<unsigned short>& out)const{
        out.clear();const unsigned stride=source[0xe0]+1;
        for(unsigned row=0;row<unsigned(source[0xe1])-1;++row)for(unsigned col=0;col<source[0xe0];++col){
            const unsigned a=row*stride+col;for(unsigned i:{a,a+1,a+stride,a+1,a+stride+1,a+stride})out.push_back(static_cast<unsigned short>(i));}
    }
};
#endif
