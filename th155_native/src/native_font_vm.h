// VM boundary for the calibrated native font and String layout components.
#ifndef TH155_NATIVE_FONT_VM_H
#define TH155_NATIVE_FONT_VM_H
#include <squirrel.h>
#include <cstdio>
#include <memory>
#include "native_text.h"
#include "effect_math.h"
#include "native_ui_matrix.h"
namespace NativeFontVM {
inline void matrix_result(HSQUIRRELVM vm,const float* matrix) {
    sq_newarray(vm,0);for(unsigned i=0;i<16;++i){sq_pushfloat(vm,matrix[i]);sq_arrayappend(vm,-2);}
}
inline SQInteger rotation3d(HSQUIRRELVM vm) {
    float angles[3],matrix[16];for(unsigned i=0;i<3;++i)sq_getfloat(vm,i+2,angles+i);
    th155::native_ui_rotation(angles[0],angles[1],angles[2],matrix);matrix_result(vm,matrix);return 1;
}
inline SQInteger multiply_matrix(HSQUIRRELVM vm) {
    float left[16],right[16],matrix[16];
    for(unsigned i=0;i<16;++i) {
        sq_pushinteger(vm,i);sq_get(vm,2);sq_getfloat(vm,-1,left+i);sq_pop(vm,1);
        sq_pushinteger(vm,i);sq_get(vm,3);sq_getfloat(vm,-1,right+i);sq_pop(vm,1);
    }
    th155::native_font_multiply(left,right,matrix);matrix_result(vm,matrix);return 1;
}
inline SQInteger rotate2d(HSQUIRRELVM vm) {
    float m[7];for(int i=0;i<7;++i)sq_getfloat(vm,i+2,m+i);
    float angle=m[6],turn=angle*.15915493667125702f,bias=turn<0?-8388608.f:8388608.f;
    float nearest=turn+bias;nearest=nearest-bias;
    float reduced=nearest*6.2831854820251465f;reduced=angle-reduced;
    bool central=::fabs(double(reduced))<=1.5707963705062866f;
    if(!central)reduced=(reduced<0?-3.1415927410125732f:3.1415927410125732f)-reduced;
    float s,c;EffectMath::quaternionSinCos(reduced,s,c);if(!central)c=-c;
    float result[]={m[0]*c-m[1]*s,m[0]*s+m[1]*c,m[2]*c-m[3]*s,m[2]*s+m[3]*c,m[4]*c-m[5]*s,m[4]*s+m[5]*c};
    sq_newarray(vm,0);for(float v:result){sq_pushfloat(vm,v);sq_arrayappend(vm,-2);}return 1;
}
using Font=std::shared_ptr<const NativeFont::Font>;
struct Text {Font font;NativeText::String layout;explicit Text(Font f):font(f),layout(*font){}};
static char fontTag,textTag;
template<class T> T& get(HSQUIRRELVM vm,SQInteger slot,void* expected) {
    SQUserPointer memory,tag;
    if(SQ_FAILED(sq_getuserdata(vm,slot,&memory,&tag)) || tag!=expected)
        throw std::runtime_error("incorrect native font handle");
    return *static_cast<T*>(memory);
}
template<class T> SQInteger release(SQUserPointer p,SQInteger){static_cast<T*>(p)->~T();return 0;}
inline SQInteger load(HSQUIRRELVM vm) {
    const SQChar* path;sq_getstring(vm,2,&path);
    FILE* file=fopen(path,"rb");if(!file)throw std::runtime_error("missing prepared font");
    fseek(file,0,SEEK_END);long size=ftell(file);rewind(file);
    std::vector<unsigned char> data(size>0?size:0);
    bool ok=size>0 && fread(data.data(),1,data.size(),file)==data.size();fclose(file);
    if(!ok)throw std::runtime_error("incomplete prepared font");
    Font value=std::make_shared<NativeFont::Font>(NativeFont::read(data));
    new(sq_newuserdata(vm,sizeof(Font)))Font(value);
    sq_settypetag(vm,-1,&fontTag);sq_setreleasehook(vm,-1,release<Font>);return 1;
}
inline SQInteger info(HSQUIRRELVM vm) {
    const auto& f=*get<Font>(vm,2,&fontTag);sq_newarray(vm,0);
    for(unsigned value:{f.width,f.height,f.size,f.spacing}){sq_pushinteger(vm,value);sq_arrayappend(vm,-2);}
    return 1;
}
inline SQInteger create(HSQUIRRELVM vm) {
    Font font=get<Font>(vm,2,&fontTag);
    new(sq_newuserdata(vm,sizeof(Text)))Text(font);
    sq_settypetag(vm,-1,&textTag);sq_setreleasehook(vm,-1,release<Text>);return 1;
}
inline SQInteger space(HSQUIRRELVM vm) {
    auto& text=get<Text>(vm,2,&textTag).layout;
    sq_getfloat(vm,3,&text.spacing);sq_getfloat(vm,4,&text.lineSpacing);return 0;
}
inline SQInteger flags(HSQUIRRELVM vm) {
    auto& text=get<Text>(vm,2,&textTag).layout;SQBool vertical,line;
    sq_getbool(vm,3,&vertical);sq_getbool(vm,4,&line);
    text.verticalBounds=vertical!=0;text.normalizedLine=line!=0;return 0;
}
template<bool Append> SQInteger set(HSQUIRRELVM vm) {
    auto& text=get<Text>(vm,2,&textTag).layout;const SQChar* bytes;SQInteger length;
    sq_getstring(vm,3,&bytes);length=sq_getsize(vm,3);std::string value(bytes,size_t(length));
    if(Append)text.append(value);else text.set(value);return 0;
}
inline SQInteger metrics(HSQUIRRELVM vm) {
    auto& text=get<Text>(vm,2,&textTag).layout;sq_newarray(vm,0);
    for(float value:{text.width,text.height,text.cursorX,text.cursorY}){sq_pushfloat(vm,value);sq_arrayappend(vm,-2);}
    return 1;
}
inline SQInteger vertices(HSQUIRRELVM vm) {
    const auto& data=get<Text>(vm,2,&textTag).layout.vertices;
    sq_pushstring(vm,data.empty()?"":reinterpret_cast<const char*>(data.data()),SQInteger(data.size()*sizeof(NativeFont::Vertex)));return 1;
}
inline SQInteger packet(HSQUIRRELVM vm) {
    const auto& data=get<Text>(vm,2,&textTag).layout.vertices;
    std::string text="[";char row[192];
    for(size_t i=0;i<data.size();++i) {
        const auto& v=data[i];std::snprintf(row,sizeof row,"%s[%.9g,%.9g,%.9g,%u,%.9g,%.9g,%.9g]",i?",":"",v.x,v.y,v.z,v.mask,v.u,v.v,v.line);text+=row;
    }
    text+=']';sq_pushstring(vm,text.data(),SQInteger(text.size()));return 1;
}
template<SQFUNCTION Function> SQInteger invoke(HSQUIRRELVM vm) {
    try{return Function(vm);}catch(const std::exception& error){return sq_throwerror(vm,error.what());}
}
inline void method(HSQUIRRELVM vm,const char* name,SQFUNCTION fn,SQInteger count,const char* types) {
    sq_pushstring(vm,name,-1);sq_newclosure(vm,fn,0);sq_setparamscheck(vm,count,types);
    sq_setnativeclosurename(vm,-1,name);sq_newslot(vm,-3,SQFalse);
}
inline void register_api(HSQUIRRELVM vm) {
    sq_pushstring(vm,"NativeFontHost",-1);sq_newtable(vm);
    method(vm,"Load",invoke<load>,2,".s");method(vm,"Info",invoke<info>,2,".u");
    method(vm,"Create",invoke<create>,2,".u");method(vm,"Space",invoke<space>,4,".unn");
    method(vm,"Flags",invoke<flags>,4,".ubb");method(vm,"Set",invoke<set<false>>,3,".us");
    method(vm,"Append",invoke<set<true>>,3,".us");method(vm,"Metrics",invoke<metrics>,2,".u");
    method(vm,"Rotate2D",invoke<rotate2d>,8,".nnnnnnn");
    method(vm,"Rotation3D",invoke<rotation3d>,4,".nnn");method(vm,"MatrixMultiply",invoke<multiply_matrix>,3,".aa");
    method(vm,"Vertices",invoke<vertices>,2,".u");method(vm,"Packet",invoke<packet>,2,".u");sq_newslot(vm,-3,SQFalse);
}
}
#endif
