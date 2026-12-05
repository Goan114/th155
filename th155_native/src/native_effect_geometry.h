#ifndef TH155_NATIVE_EFFECT_GEOMETRY_H
#define TH155_NATIVE_EFFECT_GEOMETRY_H
#include <vector>
#include <cstdint>
#include <cstring>
#include <cmath>
#include <algorithm>

namespace th155 {
using RenderRow=std::vector<double>;
struct NativePointMaterial {
    unsigned atlas,emitter,texture,blend,geometry,animated,anchor;
    float uv[4];
};
struct NativeTrailLayer {unsigned texture;float uv[4];unsigned color;};
struct NativeEffectVertex {
    float position[4];std::uint32_t color;float uv[6],fraction;
};
inline std::uint32_t render_word(double number){return std::uint32_t(std::int64_t(number));}
inline std::uint32_t render_argb(std::uint32_t argb,float opacity) {
    const float value=float(argb>>24)*opacity;
    const unsigned alpha=unsigned((std::min)(255.f,(std::max)(0.f,value)));
    return (alpha<<24)|((argb&255)<<16)|(argb&0xff00)|((argb>>16)&255);
}
inline void effect_quad(std::vector<NativeEffectVertex>& output,const NativeEffectVertex* quad) {
    for(int index:{0,1,2,0,2,3})output.push_back(quad[index]);
}
//50f9a0 type2,centered X/Y anchors:the untextured primitive is a triangle.
//Geometry4 metadata admits only the six measured type02/32 anchor11 records.
inline bool native_point_triangle(const RenderRow& row,NativeEffectVertex (&vertices)[3]){
    const auto color=render_argb(render_word(row[12]),float(row[11]));
    if(!(color>>24) || !row[9] || !row[10])return false;
    for(auto& vertex:vertices){vertex={};vertex.color=color;}
    for(unsigned axis=0;axis<3;++axis){
        const float center=float(row[3+axis]),a=float(row[15+axis]),b=float(row[18+axis]);
        vertices[0].position[axis]=center+b;
        vertices[1].position[axis]=(center+a)-b;
        vertices[2].position[axis]=(center-a)-b;
    }
    return true;
}
inline bool native_point_quad(const RenderRow& row,const NativePointMaterial& material,NativeEffectVertex (&quad)[4]) {
    const float x=float(row[3]),y=float(row[4]),z=float(row[5]),dx=float(row[6]);
    const float width=float(row[9]),height=float(row[10]);
    const std::uint32_t color=render_argb(render_word(row[12]),float(row[11]));
    if(!(color>>24) || !width || !height)return false;
    for(auto& v:quad){v={};v.color=color;}
    if(material.geometry==2 || (material.geometry==3 && row.size()>=21)) {
        const int corners[4][2]={{-1,1},{1,1},{1,-1},{-1,-1}};
        for(int i=0;i<4;++i)for(int axis=0;axis<3;++axis) {
            const float center=float(row[3+axis]),a=float(row[15+axis]),b=float(row[18+axis]);
            // 510886:the trailing anchor subtracts the doubled first axis
            // on corners0/3. Legacy geometry3 metadata already encodes it.
            const bool trailing=(material.anchor&32) || material.geometry==3;
            const float first=trailing?((i==0 || i==3)?center-(a+a):center):
                (material.anchor&16)?((i==1 || i==2)?center+(a+a):center):center+corners[i][0]*a;
            const int along=(material.anchor&15)==2?(i<2?2:0):corners[i][1];
            quad[i].position[axis]=first+along*b;
        }
    } else if(material.geometry==1) {
        const float positions[4][2]={{x-width,y-height},{x+width,y-height},{x+width,y+height},{x-width,y+height}};
        for(int i=0;i<4;++i){quad[i].position[0]=positions[i][0];quad[i].position[1]=positions[i][1];quad[i].position[2]=z;}
    } else {
        const float wx=dx*width,hy=(dx<0?-1.f:1.f)*height;
        const float first=y+hy,last=y-hy,start=material.geometry==3?x-(wx+wx):x,end=material.geometry==3?x:x+(wx+wx);
        const float positions[4][2]={{start,first},{end,first},{end,last},{start,last}};
        for(int i=0;i<4;++i){quad[i].position[0]=positions[i][0];quad[i].position[1]=positions[i][1];quad[i].position[2]=z;}
    }
    if(material.animated && row.size()>=28) {
        const float corners[4][2]={{0,0},{material.uv[2],0},{material.uv[2],material.uv[3]},{0,material.uv[3]}};
        for(int i=0;i<4;++i){
            quad[i].fraction=float(row[27]);
            for(int cell=0;cell<3;++cell){quad[i].uv[2*cell]=float(row[21+2*cell])+corners[i][0];quad[i].uv[2*cell+1]=float(row[22+2*cell])+corners[i][1];}
        }
    } else if(material.animated) {
        const int frame=int(std::floor(float(row[13])*2+.5f))+2*int(std::floor(float(row[14])*2+.5f));
        const int cells[3]={frame,int(row[1])<2?frame:(frame+3)%4,(frame+1)%4};
        const float corners[4][2]={{0,0},{.5f,0},{.5f,.5f},{0,.5f}};
        for(int i=0;i<4;++i) {
            quad[i].fraction=(int(row[1])%2)*.5f;
            for(int cell=0;cell<3;++cell) {
                quad[i].uv[2*cell]=(cells[cell]%2)*.5f+corners[i][0];
                quad[i].uv[2*cell+1]=(cells[cell]/2)*.5f+corners[i][1];
            }
        }
    } else {
        const float u=row.size()>=15?float(row[13]):material.uv[0],v=row.size()>=15?float(row[14]):material.uv[1];
        const float uv[4][2]={{u,v},{u+material.uv[2],v},{u+material.uv[2],v+material.uv[3]},{u,v+material.uv[3]}};
        for(int i=0;i<4;++i)for(int cell=0;cell<3;++cell){quad[i].uv[2*cell]=uv[i][0];quad[i].uv[2*cell+1]=uv[i][1];}
    }
    return true;
}
inline void native_trail_vertices(const RenderRow& row,const NativeTrailLayer& layer,unsigned width,unsigned height,
                                  std::vector<NativeEffectVertex>& output) {
    const unsigned count=unsigned((row.size()-6)/2);if(count<2)return;
    const float half=float(row[5]),du=layer.uv[2]/width,dv=layer.uv[3]/height,step=dv/(count-1);
    for(unsigned i=0;i<count;++i) {
        const unsigned before=i?i-1:0,after=i+1<count?i+1:count-1;
        const float dx=float(row[6+2*before])-float(row[6+2*after]),dy=float(row[7+2*before])-float(row[7+2*after]);
        const float length=std::sqrt(dx*dx+dy*dy);
        const float nx=length?(dy/length)*half:0,ny=length?(-dx/length)*half:0;
        const float x=float(row[6+2*i]),y=float(row[7+2*i]),tv=(layer.uv[1]+layer.uv[3])/height-i*step;
        NativeEffectVertex a={},b={};a.color=b.color=0xffffffff;
        a.position[0]=x+nx;a.position[1]=y+ny;b.position[0]=x-nx;b.position[1]=y-ny;
        a.uv[0]=layer.uv[0]/width;a.uv[1]=b.uv[1]=tv;b.uv[0]=layer.uv[0]/width+du;
        output.push_back(a);output.push_back(b);
    }
}
inline void native_ring_vertices(const RenderRow& row,std::vector<NativeEffectVertex>& output,bool textured,bool dash=false) {
    const unsigned segments=dash?unsigned(row[3]):64;
    std::vector<NativeEffectVertex> polar((segments+1)*3);
    float u=dash?float(row[4]):0,step=dash?(8.f/segments)*float(row[6]):0;
    for(unsigned segment=0;segment<=segments;++segment) {
        const float angle=((360.f/segments)*segment)*0.01745329238474369f;
        for(unsigned band=0;band<3;++band) {
            auto& v=polar[segment*3+band];v.position[3]=angle;
            if(dash) {
                const unsigned b=band==0?1:band==1?2:0;
                for(int axis=0;axis<3;++axis)v.position[axis]=float(row[8+3*b+axis]);
                v.color=render_argb(render_word(row[17+b]),float(row[2]));
                v.uv[0]=u;v.uv[1]=(band==0?.5f:band==1?0.f:1.f)*float(row[7])+float(row[5]);
            } else {
                const unsigned radii[]={5,4,3},colors[]={7,8,6};
                v.position[0]=v.position[2]=float(row[radii[band]]);
                v.color=render_argb(render_word(row[colors[band]]),float(row[2]));
                if(textured){v.uv[0]=segment*(8.f/64);v.uv[1]=band==0?.5f:band==1?0.f:1.f;}
            }
        }
        u+=step;
    }
    for(unsigned sector=0;sector<segments;++sector) {
        unsigned a=3*sector;
        for(unsigned index:{a+1,a+4,a+3,a+1,a+3,a,a,a+3,a+5,a,a+5,a+2})output.push_back(polar[index]);
    }
}
inline NativeEffectVertex native_raw_vertex(const RenderRow& row,size_t offset) {
    NativeEffectVertex vertex={};
    for(int axis=0;axis<3;++axis){const std::uint32_t word=render_word(row[offset+axis]);std::memcpy(vertex.position+axis,&word,4);}
    vertex.color=render_word(row[offset+3]);return vertex;
}
}
#endif
