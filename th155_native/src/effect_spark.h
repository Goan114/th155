// EFT kind-7 trajectory state, from retail 4fe510 / 4fe9c0.
#ifndef TH155_EFFECT_SPARK_H
#define TH155_EFFECT_SPARK_H
#include "effect_point.h"
#include <vector>

struct EffectSpark {
    struct Vec3 {float x,y,z;Vec3(float a=0,float b=0,float c=0):x(a),y(b),z(c){}};
    unsigned char descriptor[320];
    unsigned age,phase,birth,hold,fade,total,capacity,cursor,length;
    float opacity,gravity,width0,width1;
    uint32_t color0,color1;
    Vec3 velocity,drift,acceleration;
    std::vector<Vec3> history;
    static bool supported(const unsigned char* p) {
        return EffectPoint::word(p)==320 && p[2]==7 && !p[0x118] &&
            (EffectPoint::dword(p+0xec)&~6u)==0 && EffectPoint::real(p+0xac)==0;
    }
    static bool texturedSupported(const unsigned char* p){
        return supported(p) && EffectPoint::dword(p+8)>2 && !p[0x26] &&
            EffectPoint::real(p+0x1c)==0 && EffectPoint::real(p+0x20)==0;
    }
    static Vec3 transform(const Vec3& v,const float* matrix){
        Vec3 out;for(unsigned i=0;i<3;++i){float value=v.y*matrix[4+i];value=value+v.x*matrix[i];value=value+v.z*matrix[8+i];(&out.x)[i]=value+0.0f;}return out;
    }
    EffectSpark(const unsigned char* p,EffectRandomPool& random,float scale,float x,float y,float direction,float z=0,const float* parent=nullptr):
        age(0),phase(1),capacity(1),cursor(0),opacity(1),color0(0xffffffff),color1(0xffffffff) {
        memcpy(descriptor,p,320);
        birth=random.integer(short(EffectPoint::word(p+0xf0)),short(EffectPoint::word(p+0xf2)));
        hold=random.integer(short(EffectPoint::word(p+0xf4)),short(EffectPoint::word(p+0xf6)));
        fade=random.integer(short(EffectPoint::word(p+0xf8)),short(EffectPoint::word(p+0xfa)));
        total=birth+hold+fade;
        float latitude=random.uniform(float(short(EffectPoint::word(p+0x104))),float(short(EffectPoint::word(p+0x106))));
        float longitude=random.uniform(0,360);
        latitude=latitude*0.01745329238474369f;
        float theta=longitude*0.01745329238474369f;
        float radius=float(::sin(double(latitude)));
        Vec3 unit(radius*float(::sin(double(theta))),-(radius*float(::cos(double(theta)))),float(::cos(double(latitude))));
        if(parent)unit=transform(unit,parent);else {unit.x=unit.x*direction;unit.z=unit.z*direction;}
        float multiplier=EffectPoint::real(p+0x110);
        drift=Vec3((unit.x*multiplier)*scale,(unit.y*multiplier)*scale,(unit.z*multiplier)*scale);
        multiplier=random.uniform(EffectPoint::real(p+0x108),EffectPoint::real(p+0x10c));multiplier=multiplier*scale;
        velocity=Vec3(unit.x*multiplier,unit.y*multiplier,unit.z*multiplier);
        gravity=EffectPoint::real(p+0x114)*scale;
        width0=random.uniform(EffectPoint::real(p+0x120),EffectPoint::real(p+0x124));
        width1=random.uniform(EffectPoint::real(p+0x128),EffectPoint::real(p+0x12c));
        length=random.integer(p[0xfc],p[0xfd]);while(capacity<p[0xfd])capacity*=2;
        theta=(longitude+180.0f)*0.01745329238474369f;
        float ox=-float(::sin(double(theta)))*EffectPoint::real(p+0x100);ox=ox*scale;
        float oy=float(::cos(double(theta)))*EffectPoint::real(p+0x100);oy=oy*scale;
        Vec3 origin(x+ox*direction,y+oy,z);
        if(parent){const auto offset=transform(Vec3(ox,oy,0),parent);origin=Vec3(x+offset.x,y+offset.y,z+offset.z);}
        history.assign(capacity,origin);
        acceleration=Vec3(0,1,0);
    }
    bool advance() {
        if(phase==255)return false;
        float weight=EffectCurve::evaluate(0,0,float(total),float(age),0,1);
        color0=EffectPoint::interpolate(EffectPoint::dword(descriptor+0x130),EffectPoint::dword(descriptor+0x134),weight);
        color1=EffectPoint::interpolate(EffectPoint::dword(descriptor+0x138),EffectPoint::dword(descriptor+0x13c),weight);
        Vec3 last=history[cursor];cursor=(cursor-1)&(capacity-1);
        history[cursor]=Vec3(last.x+velocity.x,last.y+velocity.y,last.z+velocity.z);
        velocity.x=velocity.x+drift.x;velocity.y=velocity.y+drift.y;velocity.z=velocity.z+drift.z;
        velocity.x=velocity.x+acceleration.x*gravity;
        velocity.y=velocity.y+acceleration.y*gravity;
        velocity.z=velocity.z+acceleration.z*gravity;
        gravity=gravity+EffectPoint::real(descriptor+0x11c);
        ++age;
        phase=age<birth?1:age<birth+hold?2:age<total?3:255;
        if(phase==1)opacity=float(age)*(1.0f/float(birth));
        else if(phase==2)opacity=1;
        else if(phase==3) {float elapsed=float(age)-float(birth);elapsed=elapsed-float(hold);opacity=1.0f-elapsed*(1.0f/float(fade));}
        return phase!=255;
    }
    static uint32_t vertexBits(float value){uint32_t b;memcpy(&b,&value,4);return b;}
    bool lineVertices(std::vector<uint32_t>& output) const {
        output.clear();
        if(::fabs(double(EffectPoint::real(descriptor+0x124)))+::fabs(double(EffectPoint::real(descriptor+0x12c)))>=0.00001f)return false;
        if(phase==255)return true;
        uint32_t colors[2]={color0,color1};
        for(unsigned i=0;i<2;++i) {
            float alpha=float(colors[i]>>24)*opacity;if(alpha<0)alpha=0;if(alpha>255)alpha=255;
            colors[i]=(colors[i]&0x00ffffff)|(uint32_t(alpha)<<24);
        }
        for(unsigned i=0;i<length;++i) {
            Vec3 p=history[(cursor+i)&(capacity-1)];
            uint32_t c=EffectPoint::interpolate(colors[1],colors[0],float(i)/float(length));
            // Native untextured streams store RGBA bytes, unlike PAT's ARGB word.
            c=(c&0xff00ff00)|((c&255)<<16)|((c>>16)&255);
            output.push_back(vertexBits(p.x));output.push_back(vertexBits(p.y));output.push_back(vertexBits(p.z));output.push_back(c);
        }
        return true;
    }
    bool vertices(std::vector<uint32_t>& output,float cameraX=0,float cameraY=0,float cameraZ=-1) const {
        if(lineVertices(output))return true;
        return wideVertices(output,cameraX,cameraY,cameraZ);
    }
    bool wideVertices(std::vector<uint32_t>& output,float cameraX=0,float cameraY=0,float cameraZ=-1) const {
        output.clear();
        // A wide take has no defined tangent before its first update.
        if(phase==255 || !age)return true;
        uint32_t colors[2]={color0,color1};
        for(unsigned i=0;i<2;++i) {
            float alpha=float(colors[i]>>24)*opacity;if(alpha<0)alpha=0;if(alpha>255)alpha=255;
            colors[i]=(colors[i]&0x00ffffff)|(uint32_t(alpha)<<24);
        }
        Vec3 offset;
        for(unsigned i=0;i<length;++i) {
            Vec3 p=history[(cursor+i)&(capacity-1)];
            Vec3 a=history[(cursor+(i?i:1))&(capacity-1)],b=history[(cursor+(i?i-1:0))&(capacity-1)];
            Vec3 tangent(b.x-a.x,b.y-a.y,b.z-a.z);
            float square=tangent.x*tangent.x;square=square+tangent.y*tangent.y;square=square+tangent.z*tangent.z;
            if(square>0.00001f) {
                offset=Vec3(cameraZ*tangent.y-cameraY*tangent.z,cameraX*tangent.z-cameraZ*tangent.x,cameraY*tangent.x-cameraX*tangent.y);
                EffectMath::normalize(offset.x,offset.y,offset.z);
                float width=width0;
                if(width0!=width1){
                    float t=float(i)/float(length);
                    if(EffectPoint::dword(descriptor+0xec)&2){
                        // Retail500440 mirrors the normalized position around
                        // the trail center,then samples its100-unit type3 curve.
                        t=t+t;if(t>1.f)t=1.f-(t-1.f);
                        width=EffectCurve::evaluate(3,0,100.f,t*100.f,width0,width1);
                    }else if(i)width=(width1-width0)*t+width0;
                }
                offset.x=offset.x*width;offset.y=offset.y*width;offset.z=offset.z*width;
            }
            uint32_t c=EffectPoint::interpolate(colors[1],colors[0],float(i)/float(length));
            c=(c&0xff00ff00)|((c&255)<<16)|((c>>16)&255);
            output.push_back(vertexBits(p.x+offset.x));output.push_back(vertexBits(p.y+offset.y));output.push_back(vertexBits(p.z+offset.z));output.push_back(c);
            output.push_back(vertexBits(p.x-offset.x));output.push_back(vertexBits(p.y-offset.y));output.push_back(vertexBits(p.z-offset.z));output.push_back(c);
        }
        return true;
    }
    // Original4ffd40:world-space textured strip,24 bytes per vertex.
    bool texturedVertices(std::vector<uint32_t>& output)const{
        if(!texturedSupported(descriptor))return false;
        wideVertices(output);const unsigned vertexCount=unsigned(output.size()/4);
        output.resize(vertexCount*6);
        for(unsigned i=vertexCount;i--;)std::memmove(output.data()+6*i,output.data()+4*i,16);
        float u=EffectPoint::real(descriptor+0xc);
        const float v=EffectPoint::real(descriptor+0x10),repeatU=EffectPoint::real(descriptor+0x14);
        for(unsigned i=0;i<vertexCount/2;++i){
            if(i){
                float increment;
                // 4ffe71 selects min(lifetime clock,trail length).
                if(EffectPoint::dword(descriptor+0xec)&4){increment=(1.f/float(age<length?age:length))*repeatU;}
                else {
                    const auto& a=history[(cursor+i-1)&(capacity-1)];const auto& b=history[(cursor+i)&(capacity-1)];
                    const float x=b.x-a.x,y=b.y-a.y,z=b.z-a.z;
                    // 50008d shuffle66 sums X,Z,Y in that order.
                    float distance=x*x;distance=distance+z*z;distance=distance+y*y;
                    distance=float(::sqrt(double(distance)));increment=repeatU*distance;increment=increment*0.01f;
                }
                u=u+increment;
            }
            output[12*i+4]=output[12*i+10]=vertexBits(u);
            output[12*i+5]=vertexBits(EffectPoint::real(descriptor+0x18)+v);
            output[12*i+11]=vertexBits(v);
        }
        return true;
    }
};
#endif
