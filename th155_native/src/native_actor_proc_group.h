// Retail4a22d0 prepends weak Actors;4a2560 walks their previous links.
#ifndef TH155_NATIVE_ACTOR_PROC_GROUP_H
#define TH155_NATIVE_ACTOR_PROC_GROUP_H
#include <list>
#include <memory>
namespace th155 {
template<class Actor> struct NativeActorProcGroup {
    std::list<std::weak_ptr<Actor>> members;
    void add(const std::shared_ptr<Actor>& actor){members.push_front(actor);}
    void clear(){members.clear();}
    template<class Function> void foreach_actor(Function function){
        // Reread previous links after callbacks. Prepending during traversal
        // extends the remaining range,so the new Actor is visited last.
        auto anchor=members.end();while(anchor!=members.begin()){
            auto current=anchor;--current;
            if(auto actor=current->lock())function(actor);
            --anchor;
        }
    }
};
}
#endif
