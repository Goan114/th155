#ifndef TH155_NATIVE_PATTERN_TRAILS_H
#define TH155_NATIVE_PATTERN_TRAILS_H
#include <algorithm>
#include "native_actor_pattern.h"
#include "native_trail_history.h"
namespace th155 {
//Ordinary PAT7 layers own histories too;they do not require a dynamic
//rectangle controller. Preserve a separate capacity/history for each layer.
struct NativePatternTrails {
    std::vector<NativeTrailHistory> layers;
    std::vector<unsigned> capacities;
    void select(const ActorPatternTake& take){
        layers.clear();capacities.clear();
        if(std::none_of(take.layers.begin(),take.layers.end(),[](const ActorPatternLayer& layer){return layer.kind==7;}))return;
        layers.resize(take.layers.size());capacities.resize(take.layers.size());
        for(size_t i=0;i<take.layers.size();++i)if(take.layers[i].kind==7)capacities[i]=take.layers[i].trail_length;
    }
    void commit(float x,float y){for(size_t i=0;i<layers.size();++i)if(capacities[i])layers[i].commit(x,y,capacities[i]);}
};
}
#endif
