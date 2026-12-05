#ifndef TH155_NATIVE_ACTOR_STENCIL_H
#define TH155_NATIVE_ACTOR_STENCIL_H
#include <memory>
#include <cstdint>
namespace th155 {
struct NativeActorStencil {
    bool write=false,equal=false,bound=false;
    std::uint8_t reference=0;
    std::weak_ptr<NativeActorStencil> target;
};
struct NativeStencilPlan {
    enum Mode {None,Write,Equal,Unequal};
    bool draw=true;Mode mode=None;unsigned reference=0;
};
inline NativeStencilPlan native_actor_stencil_plan(NativeActorStencil& state,std::uint8_t& cursor){
    NativeStencilPlan plan;
    auto target=state.target.lock();
    if(state.write){
        if(state.bound){if(!target){plan.draw=false;return plan;}target->reference=cursor;}
        else {const auto next=std::uint8_t(cursor+1);cursor=next>250?1:next;state.reference=cursor;}
        plan.mode=NativeStencilPlan::Write;plan.reference=cursor;
    }else{
        if(state.bound && !target)return plan;
        plan.mode=state.equal?NativeStencilPlan::Equal:NativeStencilPlan::Unequal;
        plan.reference=target?target->reference:state.reference;
    }
    return plan;
}
}
#endif
