#ifndef TH155_NATIVE_STAGE_MATERIAL_H
#define TH155_NATIVE_STAGE_MATERIAL_H
#include <cstdint>
#include <cstring>
namespace th155 {
//560550 strips one leading ./ then uses432d70's signed-byte resource hash.
inline std::uint32_t native_stage_material_span(const unsigned char* p,unsigned length,std::uint32_t seed) {
    if(!length || length>=260)return 0;
    if(p[0]=='?' && length>=9){
        std::uint32_t value=0;for(unsigned i=1;i<9;++i)value=(value<<4)|std::uint32_t(int(p[i])-'g');
        return length>9?native_stage_material_span(p+9,length-9,value):value;
    }
    auto hash=seed;
    for(unsigned i=0;i<length;){
        auto c=p[i++];
        if((c>=0x81 && c<=0x9f) || c>=0xe0){
            hash=(hash^std::uint32_t(std::int32_t(std::int8_t(c))))*0x1000193u;
            if(i<length)c=p[i++];else break;
        }else if(c=='/' || c=='\\'){
            if(i<length && (p[i]=='/' || p[i]=='\\'))++i;c='\\';
        }else if(c>='A' && c<='Z')c+=32;
        hash=(hash^std::uint32_t(std::int32_t(std::int8_t(c))))*0x1000193u;
    }
    return hash;
}
inline std::uint32_t native_stage_material_key(const char* name) {
    if(!name)return 0;
    unsigned size=unsigned(std::strlen(name));
    if(size>=2 && name[0]=='.' && (name[1]=='/' || name[1]=='\\')){name+=2;size-=2;}
    return native_stage_material_span(reinterpret_cast<const unsigned char*>(name),size,0x811c9dc5u);
}
}
#endif
