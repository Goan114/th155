// PAT kind6 attachment task:4cd6c0/4cd7d0/4cd750/4cd990/4cda10.
// World owns the EFT root;this task retains its handle and committed matrix.
#ifndef TH155_NATIVE_EMBEDDED_EFFECT_H
#define TH155_NATIVE_EMBEDDED_EFFECT_H
#include <cstdint>
#include "native_font_transform.h"
namespace th155 {
struct NativeEmbeddedEffect {
    std::uint16_t begin_key,end_key;
    unsigned handle=0;
    float matrix[16];
    NativeEmbeddedEffect(unsigned parameters,const float* local,const float* parent):
        begin_key(std::uint16_t(parameters)),end_key(std::uint16_t(parameters>>16)){
        commit(local,parent);
    }
    void commit(const float* local,const float* parent){native_font_multiply(local,parent,matrix);}
    template<class World> void initialize(World& world){if(!begin_key)handle=world.create(*this);}
    template<class World> void update(unsigned key,World& world){
        if(handle){
            if(auto root=world.find(handle)){
                root->flags&=~1u;if(key>=end_key)world.stop(*root);
            }
        }else if(key>=begin_key)handle=world.create(*this);
    }
    template<class World> void release(World& world){if(handle)if(auto root=world.find(handle))world.terminate(*root);}
    template<class World> void draw(World& world){if(handle)if(auto root=world.find(handle))world.draw(*root);}
};
}
#endif
