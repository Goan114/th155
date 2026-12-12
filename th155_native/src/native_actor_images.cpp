#include "native_actor_images.h"
#include <zlib.h>
#include <algorithm>
namespace th155 {
namespace {
unsigned word(const unsigned char* p){return unsigned(p[0])|(unsigned(p[1])<<8)|(unsigned(p[2])<<16)|(unsigned(p[3])<<24);}
std::vector<unsigned char> unpack(const unsigned char* p,size_t bytes,size_t length){
    std::vector<unsigned char> result(length);uLongf size=static_cast<uLongf>(length);
    if(uncompress(result.data(),&size,p,static_cast<uLong>(bytes))!=Z_OK || size!=length)throw std::runtime_error("invalid actor image compression");return result;
}
}
std::vector<unsigned char> native_actor_palette(const std::vector<unsigned char>& raw){
    if(raw.empty())return {};
    if(raw.size()<9 || std::memcmp(raw.data(),"TFPA\0",5) || word(raw.data()+5)!=raw.size()-9)throw std::runtime_error("invalid actor palette header");
    return unpack(raw.data()+9,raw.size()-9,1536);
}
std::shared_ptr<NativeActorImage> native_actor_image(const std::vector<unsigned char>& raw,const std::vector<unsigned char>& palette){
    auto result=std::make_shared<NativeActorImage>();
    if(raw.size()>=128 && !std::memcmp(raw.data(),"DDS ",4)){
        if(word(raw.data()+4)!=124 || word(raw.data()+76)!=32)throw std::runtime_error("invalid actor DDS header");
        result->height=word(raw.data()+12);result->width=word(raw.data()+16);auto fourcc=word(raw.data()+84);
        if(fourcc==0x31545844)result->format=71;else if(fourcc==0x33545844)result->format=74;else if(fourcc==0x35545844)result->format=77;else throw std::runtime_error("unsupported actor DDS format");
        const unsigned levels=(std::max)(1u,word(raw.data()+28));unsigned width=result->width,height=result->height,offset=0;
        if(!width || !height || levels>15 || word(raw.data()+112))throw std::runtime_error("unsupported actor DDS dimensions or surface");
        for(unsigned i=0;i<levels;++i){const unsigned pitch=((width+3)/4)*(result->format==71?8:16),length=pitch*((height+3)/4);
            result->levels.push_back({offset,pitch,length});offset+=length;width=(std::max)(1u,width/2);height=(std::max)(1u,height/2);}
        if(raw.size()-128!=offset)throw std::runtime_error("actor DDS mip-chain size differs");
        result->pitch=result->levels[0].pitch;result->pixels.assign(raw.data()+128,raw.data()+raw.size());return result;
    }
    if(raw.size()<22 || std::memcmp(raw.data(),"TFBM\0",5))throw std::runtime_error("unsupported actor image header");
    const unsigned bpp=raw[5],width=word(raw.data()+6),height=word(raw.data()+10),stride=word(raw.data()+14),packed=word(raw.data()+18);
    if((bpp!=8 && bpp!=16 && bpp!=24 && bpp!=32) || !width || !height || width>stride || packed!=raw.size()-22)throw std::runtime_error("invalid actor bitmap layout");
    const unsigned bytes=bpp>=24?4:bpp/8;auto data=unpack(raw.data()+22,packed,size_t(stride)*height*bytes);
    result->width=width;result->height=height;result->format=bpp<=16?86:87;result->pitch=width*(bpp<=16?2:4);result->pixels.resize(size_t(result->pitch)*height);
    if(bpp==8){
        if(palette.size()!=1536)throw std::runtime_error("indexed actor image requires a palette");
        for(unsigned y=0;y<height;++y)for(unsigned x=0;x<width;++x){const auto entry=data[size_t(y)*stride+x];std::memcpy(result->pixels.data()+size_t(y)*result->pitch+2*x,palette.data()+2*entry,2);}
    }else for(unsigned y=0;y<height;++y)std::memcpy(result->pixels.data()+size_t(y)*result->pitch,data.data()+size_t(y)*stride*bytes,result->pitch);
    result->levels.push_back({0,result->pitch,unsigned(result->pixels.size())});return result;
}
NativeActorImages::NativeActorImages(std::shared_ptr<const ActorPattern> pat,const std::vector<unsigned char>& colors,const char* pattern_path):pattern(std::move(pat)),palette(native_actor_palette(colors)){
    const std::string path=std::string(pattern_path)+".textures";auto raw=actor_file(path.c_str());size_t pos=0;
    auto take=[&](size_t bytes){if(bytes>raw.size()-pos)throw std::runtime_error("truncated actor texture source table");auto p=raw.data()+pos;pos+=bytes;return p;};
    auto number=[&](){return word(take(4));};
    if(std::memcmp(take(8),"TH155A01",8))throw std::runtime_error("invalid actor texture source table");
    const auto banks=number();if(banks!=pattern->texture_banks.size())throw std::runtime_error("actor texture source banks differ from PAT");
    files.resize(banks);images.resize(banks);const std::string directory=path.substr(0,path.find_last_of("/\\")+1);
    for(unsigned b=0;b<banks;++b){const auto count=number();if(count!=pattern->texture_banks[b].textures.size())throw std::runtime_error("actor texture source count differs from PAT");
        images[b].resize(count);files[b].reserve(count);
        for(unsigned i=0;i<count;++i){auto size=number();auto p=take(size);files[b].push_back(directory+std::string(reinterpret_cast<const char*>(p),size));}
    }
    if(pos!=raw.size())throw std::runtime_error("unparsed actor texture source table");
    for(const auto& motion:pattern->motions)for(const auto& take:motion.second)take_sources.emplace(&take,nullptr);
}
std::shared_ptr<NativeActorImage> NativeActorImages::image(unsigned bank,unsigned index){
    auto& result=images.at(bank).at(index);if(result)return result;
    const auto& texture=pattern->texture_banks.at(bank).textures.at(index);
    if(texture.kind!=0 && texture.kind!=1 && texture.kind!=128)throw std::runtime_error("actor texture material is not implemented");
    const auto& file=files[bank][index];auto& source=sources[file];if(!source)source=native_actor_image(actor_file(file.c_str()),palette);
    if(texture.kind!=1){result=source;return result;}
    if(source->format!=86 && source->format!=87)throw std::runtime_error("compressed actor texture cropping is not implemented");
    const auto& c=texture.clip;
    // Identical clips of the same source share CPU/GPU storage. The source
    // table can repeat one file at several PAT indices.
    const auto identity=std::make_tuple(file,c[0],c[1],c[2],c[3]);auto& clipped=clips[identity];
    if(!clipped){clipped=std::make_shared<NativeActorImage>();
        // A PAT clip includes its end texel only inside the source. At the
        // right or bottom edge the UV reaches 1 without a synthetic border.
        clipped->width=c[2]+unsigned(c[0]+c[2]<source->width);
        clipped->height=c[3]+unsigned(c[1]+c[3]<source->height);
        clipped->format=source->format;
        const unsigned bytes=source->format==86?2:4;clipped->pitch=clipped->width*bytes;clipped->pixels.resize(size_t(clipped->pitch)*clipped->height);
        clipped->levels.push_back({0,clipped->pitch,unsigned(clipped->pixels.size())});
        for(unsigned y=0;y<clipped->height;++y){unsigned sy=y+c[1];if(sy>=source->height || c[0]>=source->width)continue;const unsigned width=(std::min)(clipped->width,source->width-c[0]);
            std::memcpy(clipped->pixels.data()+size_t(y)*clipped->pitch,source->pixels.data()+size_t(sy)*source->pitch+size_t(c[0])*bytes,size_t(width)*bytes);}
    }
    result=clipped;return result;
}
}
