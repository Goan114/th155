#ifndef TH155_NATIVE_ACTOR_DRAW_H
#define TH155_NATIVE_ACTOR_DRAW_H
#include <memory>
#include <vector>
#include <cstdint>
#include <array>
#include "native_actor_stencil.h"
#include "native_trail_history.h"
namespace th155 {
class NativeActorImages;
struct NativeActorImage;
struct NativeEmbeddedRoot;
struct ActorPatternTake;
struct NativeCompositeSource {
    unsigned slot=0;
    std::shared_ptr<NativeActorImage> image;
    std::array<float,4> uv;
};
inline bool native_actor_draw_enabled(unsigned flags,bool visible){return (flags&1)!=0 && visible;}
struct NativeActorDraw {
    std::shared_ptr<NativeActorImages> images;
    const ActorPatternTake* take=nullptr; // images retains the owning PAT.
    unsigned actor_id=0,motion=0,take_index=0,key=0;
    int slot=0,priority=0;
    std::uint64_t sequence=0;
    bool dynamic=false;
    float rectangle[7]={};
    std::uint32_t vertex_colors[2]={0xffffffff,0xffffffff};
    std::shared_ptr<NativeActorStencil> stencil;
    float world[16],projection[16],color[4];
    std::vector<std::shared_ptr<NativeEmbeddedRoot>> embedded;
    std::vector<std::array<float,2>> trail;
    std::vector<NativeTrailHistory> pattern_trails;
    std::vector<NativeCompositeSource> composites;
};
struct NativeActorFrame {
    unsigned connections=0;
    bool has_stage_projection=false;
    float stage_projection[16]={};
    bool has_actor_projection=false;
    float actor_projection[16]={};
    std::vector<NativeActorDraw> draws;
    struct ReplayEffects {
        unsigned side;
        std::vector<std::shared_ptr<NativeEmbeddedRoot>> roots;
    };
    std::vector<ReplayEffects> replay_effects;
    struct CommonEffects {
        unsigned handle;
        std::vector<std::shared_ptr<NativeEmbeddedRoot>> roots;
    };
    std::vector<CommonEffects> common_effects;
    struct AnimationDraw {
        std::shared_ptr<NativeActorImages> images;
        const ActorPatternTake* take=nullptr;
        unsigned id=0,motion=0,take_index=0,key=0;
    };
    std::vector<AnimationDraw> animations;
};
}
#endif
