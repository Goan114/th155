// PAT6 controllers for the owned local VS fighters. The general actor path
// uses these same tracks,resources,worker phases and renderer materials.
#ifndef TH155_NATIVE_REPLAY_EFFECTS_H
#define TH155_NATIVE_REPLAY_EFFECTS_H
#include "native_embedded_world.h"
#include "native_actor_draw.h"
namespace th155 {
struct NativeReplayEffects {
    struct Actor {
        NativeEmbeddedTracks tracks;
        bool visible=false;
    };
    std::shared_ptr<const NativeActorTimelineBank> banks[2];
    std::map<unsigned,std::unique_ptr<Actor>> actors;
    std::shared_ptr<const NativeActorTimelineBank> commonBank;
    std::map<unsigned,std::unique_ptr<Actor>> common;
    unsigned commonSerial=0;
    void reset(){actors.clear();common.clear();commonBank.reset();commonSerial=0;for(auto& bank:banks)bank.reset();}
    void select(unsigned id,unsigned character,unsigned motion,unsigned take){
        auto& bank=banks[character];
        if(!bank)bank=std::make_shared<NativeActorTimelineBank>(std::make_shared<ActorPattern>(character==0?"actor-pattern-1.bin":"actor-pattern-0.bin"));
        auto& actor=actors[id];if(!actor)actor.reset(new Actor);
        actor->tracks.select(bank->motions.at(motion).at(take));
    }
    void update(unsigned id,unsigned key){actors.at(id)->tracks.update(key);}
    static void commit_actor(Actor& actor,float x,float y,float direction,bool visible){
        float matrix[16];memcpy(matrix,native_embedded_identity(),64);
        matrix[0]=direction;matrix[12]=x;matrix[13]=y;
        actor.tracks.commit(matrix);actor.visible=visible;
    }
    void commit(unsigned id,float x,float y,float direction,bool visible){commit_actor(*actors.at(id),x,y,direction,visible);}
    unsigned create_common(unsigned motion,unsigned take){
        if(!commonBank)commonBank=std::make_shared<NativeActorTimelineBank>(std::make_shared<ActorPattern>("actor-pattern-5.bin"));
        std::unique_ptr<Actor> actor(new Actor);actor->tracks.select(commonBank->motions.at(motion).at(take));
        const unsigned handle=++commonSerial;common.emplace(handle,std::move(actor));return handle;
    }
    void update_common(unsigned id,unsigned key){common.at(id)->tracks.update(key);}
    void commit_common(unsigned id,float x,float y,float direction,bool visible){commit_actor(*common.at(id),x,y,direction,visible);}
    void release_common(unsigned id){common.erase(id);}
    void collect(NativeActorFrame& frame){
        for(const auto& item:actors)if(item.second->visible){
            NativeActorFrame::ReplayEffects draw;draw.side=item.first/2;draw.roots=item.second->tracks.draws();
            if(!draw.roots.empty())frame.replay_effects.push_back(std::move(draw));
        }
        for(const auto& item:common)if(item.second->visible){
            NativeActorFrame::CommonEffects draw;draw.handle=item.first;draw.roots=item.second->tracks.draws();
            if(!draw.roots.empty())frame.common_effects.push_back(std::move(draw));
        }
    }
};
inline NativeReplayEffects& native_replay_effects(){static NativeReplayEffects value;return value;}
}
#endif
