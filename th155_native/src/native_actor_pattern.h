// Native PAT17 timing/combat and graphics records. Resource names retain
// their original CP932 bytes; graphics parameters are not flattened to 2D.
#ifndef TH155_NATIVE_ACTOR_PATTERN_H
#define TH155_NATIVE_ACTOR_PATTERN_H
#include <array>
#include <cstdint>
#include <cstring>
#include <cstdio>
#include <map>
#include <vector>
#include <stdexcept>
#include <memory>
#include <string>
namespace th155 {
inline std::vector<unsigned char> actor_file(const char* path){
    std::unique_ptr<FILE,int(*)(FILE*)> file(::fopen(path,"rb"),std::fclose);
    if(!file)throw std::runtime_error("actor resource not found");
    std::fseek(file.get(),0,SEEK_END);long length=std::ftell(file.get());std::rewind(file.get());
    if(length<0)throw std::runtime_error("actor resource size failed");
    std::vector<unsigned char> bytes(static_cast<size_t>(length));
    if(std::fread(bytes.data(),1,bytes.size(),file.get())!=bytes.size())throw std::runtime_error("actor resource read failed");return bytes;
}
struct ActorPatternBox {unsigned kind,angle;float half_width,half_height,x,y;};
struct ActorPatternKey {
    unsigned duration;std::array<std::int16_t,24> combat;std::array<std::uint32_t,2> flags;
    std::array<std::vector<ActorPatternBox>,3> boxes;std::vector<std::array<std::int32_t,2>> points;
};
struct ActorPatternTexture {
    unsigned kind=0;
    std::string name;
    std::array<unsigned,4> clip={{0,0,0,0}};
    // Type4's16 bytes and type2's18 bytes are kept verbatim until their
    // material-specific interpretation is verified,along with type2 data.
    std::vector<unsigned char> parameters,payload;
};
struct ActorPatternTextureBank {unsigned kind;std::vector<ActorPatternTexture> textures;};
struct ActorPatternLayerKey {
    std::array<float,16> matrix={{0}};
    std::uint32_t color=0;
    std::int16_t texture=0,x=0,y=0,width=0,height=0;
    std::array<std::int16_t,4> parameters={{0}};
};
struct ActorPatternLayer {
    unsigned kind;
    std::array<unsigned char,8> header;
    std::vector<ActorPatternLayerKey> keys;
    std::array<float,16> effect_matrix={{0}};
    std::string effect_resource;
    std::uint32_t effect_parameters=0;
    unsigned trail_radius=0,trail_length=0;
    unsigned blend()const{return header[4];}
    unsigned parameter_count()const{return kind==1?3:kind==2?4:kind==3?2:0;}
};
struct ActorPatternTake {bool loop;std::uint32_t info;std::vector<ActorPatternKey> keys;size_t layers_begin,layers_end;std::vector<ActorPatternLayer> layers;};
class ActorPattern {
    struct Reader {
        const std::vector<unsigned char>& bytes;size_t pos=0;
        explicit Reader(const std::vector<unsigned char>& data):bytes(data){}
        const unsigned char* take(size_t n){if(n>bytes.size()-pos)throw std::runtime_error("truncated actor PAT");const auto p=bytes.data()+pos;pos+=n;return p;}
        unsigned u8(){return *take(1);}unsigned u16(){auto p=take(2);return unsigned(p[0])|(unsigned(p[1])<<8);}
        std::uint32_t u32(){auto p=take(4);return std::uint32_t(p[0])|(std::uint32_t(p[1])<<8)|(std::uint32_t(p[2])<<16)|(std::uint32_t(p[3])<<24);}
        std::int32_t i32(){return static_cast<std::int32_t>(u32());}
        float f32(){auto bits=u32();float result;std::memcpy(&result,&bits,4);return result;}
        std::string string(){auto size=u32();auto p=take(size);return std::string(reinterpret_cast<const char*>(p),size);}
        std::vector<unsigned char> blob(size_t size){auto p=take(size);return std::vector<unsigned char>(p,p+size);}
        std::vector<ActorPatternTextureBank> textures(){
            std::vector<ActorPatternTextureBank> banks;
            unsigned bank_count=u8();banks.reserve(bank_count);
            for(unsigned b=bank_count;b;--b){ActorPatternTextureBank bank;bank.kind=u8();unsigned count=u16();bank.textures.reserve(count);for(unsigned n=count;n;--n){ActorPatternTexture texture;texture.kind=u8();
                switch(texture.kind){case 0:case 1:case 4:case 128:{texture.name=string();
                    if(texture.kind==1)for(auto& v:texture.clip)v=u16();
                    if(texture.kind==4)texture.parameters=blob(16);break;}
                case 2:texture.parameters=blob(18);{auto size=u32();texture.payload=blob(size);}break;
                case 7:texture.parameters=blob(1);break;
                default:throw std::runtime_error("unsupported actor PAT texture");}
                bank.textures.push_back(std::move(texture));
            }banks.push_back(std::move(bank));}return banks;
        }
        std::vector<ActorPatternLayer> layers(){
            std::vector<ActorPatternLayer> result;
            unsigned layer_count=u8();result.reserve(layer_count);
            for(unsigned n=layer_count;n;--n){ActorPatternLayer layer;layer.kind=u8();std::memcpy(layer.header.data(),take(8),8);
                if(layer.kind==6){for(auto& value:layer.effect_matrix)value=f32();layer.effect_resource=string();layer.effect_parameters=u32();}
                else{
                    switch(layer.kind){case 0:case 128:case 1:case 2:case 3:break;
                    case 7:layer.trail_radius=u16();layer.trail_length=u16();break;default:throw std::runtime_error("unsupported actor PAT layer");}
                    const unsigned extra=layer.parameter_count(),key_count=u16();layer.keys.reserve(key_count);
                    for(unsigned count=key_count;count;--count){ActorPatternLayerKey key;
                        if(layer.kind!=7)for(auto& value:key.matrix)value=f32();
                        key.color=u32();key.texture=static_cast<std::int16_t>(u16());key.x=static_cast<std::int16_t>(u16());key.y=static_cast<std::int16_t>(u16());
                        key.width=static_cast<std::int16_t>(u16());key.height=static_cast<std::int16_t>(u16());
                        for(unsigned i=0;i<extra;++i)key.parameters[i]=static_cast<std::int16_t>(u16());layer.keys.push_back(std::move(key));
                    }
                }result.push_back(std::move(layer));
            }return result;
        }
    };
public:
    std::vector<unsigned char> raw;
    std::map<int,std::vector<ActorPatternTake>> motions;
    std::vector<ActorPatternTextureBank> texture_banks;
    std::vector<int> global_motions;
    std::vector<std::pair<int,int>> motion_aliases;
    size_t textures_begin=0,textures_end=0;
    explicit ActorPattern(const char* path):raw(actor_file(path)){
        Reader r{raw};if(r.u8()!=17)throw std::runtime_error("actor PAT version must be17");
        for(auto header=r.u8();header;--header){const bool enabled=r.u8()!=0;const int motion=r.i32();global_motions.push_back(enabled?motion:-1);}
        textures_begin=r.pos;texture_banks=r.textures();textures_end=r.pos;
        std::vector<ActorPatternTake>* current=nullptr;
        for(auto count=r.u32();count;--count){
            auto motion=r.i32();ActorPatternTake t;t.info=r.u32();auto loop=r.u8();if(loop>1)throw std::runtime_error("invalid actor PAT loop flag");t.loop=loop!=0;
            for(auto n=r.u32();n;--n){ActorPatternKey k;k.duration=r.u16();for(auto& value:k.combat)value=static_cast<std::int16_t>(r.u16());for(auto& value:k.flags)value=r.u32();r.take(1);
                for(auto& boxes:k.boxes)for(unsigned b=r.u8();b;--b){ActorPatternBox box;box.kind=r.u8();box.half_width=r.f32();box.half_height=r.f32();box.x=r.f32();box.y=r.f32();box.angle=r.u16();boxes.push_back(box);}
                for(unsigned p=r.u8();p;--p){auto x=r.i32(),y=r.i32();k.points.push_back({{x,y}});}t.keys.push_back(std::move(k));
            }
            t.layers_begin=r.pos;t.layers=r.layers();t.layers_end=r.pos;
            if(motion!=-2){if(motion<0||motions.count(motion))throw std::runtime_error("invalid actor PAT motion");current=&motions[motion];}
            if(!current)throw std::runtime_error("actor PAT continuation without motion");current->push_back(std::move(t));
        }
        for(auto count=r.u32();count;--count){const int alias=r.i32(),target=r.i32();motion_aliases.emplace_back(alias,target);}
        if(r.pos!=raw.size())throw std::runtime_error("unparsed actor PAT suffix");
        // PAT17 footer entries redirect a motion ID to an existing take list.
        // They can replace a concrete entry (Jyoon2001), so apply wire order.
        for(const auto& alias:motion_aliases){auto target=motions.find(alias.second);
            if(alias.first<0 || target==motions.end())throw std::runtime_error("invalid actor PAT motion alias");
            motions[alias.first]=target->second;
        }
    }
    struct Summary {unsigned motions=0,takes=0,keys=0,boxes=0,points=0;std::uint32_t digest=2166136261u;};
    Summary summarize(std::vector<std::uint32_t>* words=nullptr)const{
        Summary s;s.motions=unsigned(motions.size());
        auto word=[&s,words](std::uint32_t w){if(words)words->push_back(w);for(unsigned n=0;n<4;++n){s.digest^=(w>>(8*n))&255;s.digest*=16777619u;}};
        auto scalar=[&word](float v){std::uint32_t bits;std::memcpy(&bits,&v,4);word(bits);};
        word(s.motions);
        for(auto& motion:motions){word(motion.first);word(unsigned(motion.second.size()));
            for(auto& t:motion.second){++s.takes;word(t.loop);word(t.info);word(unsigned(t.keys.size()));
                for(auto& k:t.keys){++s.keys;word(k.duration);for(auto f:k.flags)word(f);for(auto c:k.combat)word(static_cast<std::uint32_t>(c));
                    for(auto& boxes:k.boxes){word(unsigned(boxes.size()));for(auto& box:boxes){++s.boxes;word(box.kind);scalar(box.half_width);scalar(box.half_height);scalar(box.x);scalar(box.y);word(box.angle);}}
                    word(unsigned(k.points.size()));for(auto& p:k.points){++s.points;word(p[0]);word(p[1]);}
                }
            }
        }return s;
    }
};
}
#endif
