// Runtime actor texture/palette loading. Keep16-bit texels and BC blocks in
// their native format instead of expanding through an RGBA8 asset exporter.
#ifndef TH155_NATIVE_ACTOR_IMAGES_H
#define TH155_NATIVE_ACTOR_IMAGES_H
#include "native_actor_pattern.h"
#include <tuple>
namespace th155 {
struct NativeActorImage {
    struct Level {unsigned offset,pitch,bytes;};
    unsigned width=0,height=0,format=0,pitch=0;
    std::vector<unsigned char> pixels;
    std::vector<Level> levels;
};
std::vector<unsigned char> native_actor_palette(const std::vector<unsigned char>& raw);
std::shared_ptr<NativeActorImage> native_actor_image(const std::vector<unsigned char>& raw,const std::vector<unsigned char>& palette);
class NativeActorImages {
    std::shared_ptr<const ActorPattern> pattern;
    std::vector<unsigned char> palette;
    std::vector<std::vector<std::string>> files;
    std::map<std::string,std::shared_ptr<NativeActorImage>> sources;
    std::map<std::tuple<std::string,unsigned,unsigned,unsigned,unsigned>,std::shared_ptr<NativeActorImage>> clips;
    std::vector<std::vector<std::shared_ptr<NativeActorImage>>> images;
    // A loaded PAT contributes its own texture index space. Null denotes this
    // source;older takes retain their actual source image bank after append.
    std::map<const ActorPatternTake*,std::shared_ptr<NativeActorImages>> take_sources;
public:
    NativeActorImages(std::shared_ptr<const ActorPattern> pat,const std::vector<unsigned char>& colors,const char* pattern_path);
    std::shared_ptr<NativeActorImage> image(unsigned bank,unsigned index);
    void inherit(const std::shared_ptr<NativeActorImages>& previous){
        if(previous)for(const auto& source:previous->take_sources)
            take_sources.emplace(source.first,source.second?source.second:previous);
    }
    std::shared_ptr<NativeActorImage> image_for_take(const ActorPatternTake& take,unsigned bank,unsigned index){
        const auto& source=take_sources.at(&take);return source?source->image(bank,index):image(bank,index);
    }
    unsigned source_count()const{return unsigned(sources.size());}
};
}
#endif
