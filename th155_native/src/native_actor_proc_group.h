// Retail4a22d0/4a2560:weak native Actors,duplicates and reverse insertion order.
#ifndef TH155_NATIVE_ACTOR_PROC_GROUP_H
#define TH155_NATIVE_ACTOR_PROC_GROUP_H
#include <list>
#include <memory>
namespace th155 {
template<class Actor> struct NativeActorProcGroup {
    std::list<std::weak_ptr<Actor>> members;
    void add(const std::shared_ptr<Actor>& actor){members.push_back(actor);}
    void clear(){members.clear();}
    template<class Function> void foreach_actor(Function function){
        // Retail dereferences the previous link again after the callback. Add
        // during the first callback changes sentinel.prev:the former last Actor
        // is consequently visited twice,without visiting the newly added Actor.
        auto anchor=members.end();while(anchor!=members.begin()){
            auto current=anchor;--current;
            if(auto actor=current->lock())function(actor);
            --anchor;
        }
    }
};
}
#endif
