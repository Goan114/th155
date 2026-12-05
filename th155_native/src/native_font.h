// FontTexture trailer and String glyph geometry, calibrated against retail
// 0x45d260 and 0x466310. Keys are CP932 byte pairs, not Unicode code points.
#ifndef TH155_NATIVE_FONT_H
#define TH155_NATIVE_FONT_H
#include <cstdint>
#include <cstring>
#include <stdexcept>
#include <vector>

namespace NativeFont {
struct Glyph {int16_t x,y;uint8_t width,height,bearing,channel;};
struct Vertex {float x,y,z;uint32_t mask;float u,v,line;};
static_assert(sizeof(Glyph)==8,"font record width");
static_assert(sizeof(Vertex)==28,"font vertex stride");
struct Font {
    unsigned width=0,height=0,size=0,spacing=0;
    std::vector<uint16_t> keys;
    std::vector<Glyph> glyphs;
    std::vector<int> lookup;
    const Glyph* find(uint16_t key) const {
        int index=lookup[key];return index<0?nullptr:&glyphs[index];
    }
};
inline uint16_t u16(const unsigned char* p){return uint16_t(p[0]|(unsigned(p[1])<<8));}
inline uint32_t u32(const unsigned char* p){return p[0]|(uint32_t(p[1])<<8)|(uint32_t(p[2])<<16)|(uint32_t(p[3])<<24);}
inline Font read(const std::vector<unsigned char>& data) {
    if(data.size()<54 || data[0]!='B' || data[1]!='M' || u32(data.data()+14)!=40 ||
       u16(data.data()+26)!=1 || u16(data.data()+28)!=32 || u32(data.data()+30)!=0)
        throw std::runtime_error("unsupported font bitmap");
    Font f;f.width=u32(data.data()+18);f.height=u32(data.data()+22);
    size_t end=u32(data.data()+2),pixels=u32(data.data()+10);
    if(!f.width || !f.height || f.width>65535 || f.height>65535 || pixels>end ||
       uint64_t(pixels)+uint64_t(f.width)*f.height*4!=end || end>data.size() || data.size()-end<4)
        throw std::runtime_error("invalid font bitmap extent");
    const unsigned char* p=data.data()+end;
    f.size=p[0];f.spacing=p[1];unsigned count=u16(p+2);
    if(!f.size || !count || data.size()-end!=4+size_t(count)*10)
        throw std::runtime_error("invalid font trailer extent");
    f.lookup.assign(65536,-1);f.keys.resize(count);f.glyphs.resize(count);
    for(unsigned i=0;i<count;++i) {
        uint16_t key=u16(p+4+2*i);
        if(f.lookup[key]>=0)throw std::runtime_error("duplicate font key");
        f.lookup[key]=int(i);f.keys[i]=key;
        const unsigned char* record=p+4+2*count+8*i;
        Glyph& g=f.glyphs[i];g.x=int16_t(u16(record));g.y=int16_t(u16(record+2));
        g.width=record[4];g.height=record[5];g.bearing=record[6];g.channel=record[7];
        if(g.channel>3)throw std::runtime_error("invalid font mask channel");
    }
    return f;
}
// z and optional line values belong to the caller and remain untouched when
// the retail leaf does not write them. Vertex order is its original strip.
inline float quad(const Font& f,const Glyph& g,float x,float y,float scale,
                  bool vertical,bool normalizedLine,Vertex* v) {
    if(vertical) {
        float left=float(g.bearing)*scale+x,right=float(g.height)*scale+left;
        float bottom=y-float(g.width)*scale;
        v[0].x=v[1].x=left;v[2].x=v[3].x=right;
        v[0].y=v[2].y=y;v[1].y=v[3].y=bottom;
    } else {
        float right=float(g.width)*scale+x,top=float(g.bearing)*scale+y;
        float bottom=float(g.height)*scale+top;
        v[0].x=v[2].x=x;v[1].x=v[3].x=right;
        v[0].y=v[1].y=top;v[2].y=v[3].y=bottom;
    }
    float inverseWidth=1.0f/float(f.width),inverseHeight=1.0f/float(f.height);
    v[0].u=v[2].u=inverseWidth*float(g.x);
    v[1].u=v[3].u=float(int(g.x)+g.width)*inverseWidth;
    v[0].v=v[1].v=inverseHeight*float(g.y);
    v[2].v=v[3].v=float(int(g.y)+g.height)*inverseHeight;
    const uint32_t masks[]={0x00ff0000,0x0000ff00,0x000000ff,0xff000000};
    for(unsigned i=0;i<4;++i)v[i].mask=masks[g.channel];
    if(normalizedLine) {
        v[0].line=v[1].line=(float(g.bearing)-float(f.spacing))/float(f.size);
        v[2].line=v[3].line=(float(unsigned(g.bearing)+g.height)-float(f.spacing))/float(f.size);
    }
    return float(g.width)*scale;
}
}
#endif
