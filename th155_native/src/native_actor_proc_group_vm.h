#ifndef TH155_NATIVE_ACTOR_PROC_GROUP_VM_H
#define TH155_NATIVE_ACTOR_PROC_GROUP_VM_H
#include "native_actor_vm.h"
#include "native_actor_proc_group.h"
#include <array>
namespace NativeActorProcGroupVM {
static char tag;
using Instance=th155::NativeActorProcGroup<NativeActorVM::Instance>;
inline Instance& get(HSQUIRRELVM v,SQInteger at=1){SQUserPointer p=nullptr;NativeActorGroupVM::check(v,sq_getinstanceup(v,at,&p,&tag));return *static_cast<Instance*>(p);}
inline SQInteger destroy(SQUserPointer p,SQInteger){delete static_cast<Instance*>(p);return 0;}
inline SQInteger construct(HSQUIRRELVM v){sq_setinstanceup(v,1,new Instance());sq_setreleasehook(v,1,destroy);return 0;}
inline SQInteger add(HSQUIRRELVM v){get(v).add(NativeActorVM::shared(v,2));return 0;}
inline SQInteger clear(HSQUIRRELVM v){get(v).clear();return 0;}
inline std::array<HSQOBJECT,10>& arguments(){static std::array<HSQOBJECT,10> values;return values;}
inline SQInteger foreach_actor(HSQUIRRELVM v){
    const auto count=std::min<SQInteger>(10,sq_gettop(v)-2);HSQOBJECT function;sq_getstackobj(v,2,&function);
    auto& args=arguments();for(SQInteger i=0;i<count;++i)sq_getstackobj(v,i+3,&args[i]);
    NativeActorGroupVM::Stack stack(v);sq_pushobject(v,function);
    get(v).foreach_actor([&](const std::shared_ptr<NativeActorVM::Instance>& actor){
        sq_pushobject(v,actor->script);for(SQInteger i=0;i<count;++i)sq_pushobject(v,args[i]);
        // Original calls sq_call with both retval and raiseerror false and
        // continues traversal regardless of the callback result.
        sq_call(v,count+1,SQFalse,SQFalse);
    });return 0;
}
// Primitive inspection only:do not call Foreach,prune weak links or retain scripts.
inline SQInteger members(HSQUIRRELVM v){
    sq_newarray(v,0);
    for(const auto& weak:get(v,2).members)if(auto actor=weak.lock()){
        sq_newtable(v);NativeWorldVM::integer(v,"id",actor->id);
        NativeWorldVM::integer(v,"motion",actor->animation?actor->animation->motion:0);
        NativeWorldVM::integer(v,"take",actor->animation?actor->animation->take:0);
        NativeWorldVM::scalar(v,"x",actor->x);NativeWorldVM::scalar(v,"y",actor->y);
        NativeWorldVM::integer(v,"group_attached",bool(actor->group));
        sq_arrayappend(v,-2);
    }
    return 1;
}
inline void register_api(HSQUIRRELVM v){
    using NativeWorldVM::method;using NativeWorldVM::invoke;
    sq_pushstring(v,"NativeActorProcGroupHost",-1);sq_newtable(v);sq_pushstring(v,"Actor2DProcGroup",-1);sq_newclass(v,SQFalse);sq_settypetag(v,-1,&tag);
    method(v,"constructor",invoke<construct>,1,".");method(v,"Add",invoke<add>,2,".x");method(v,"Clear",invoke<clear>,1,".");method(v,"Foreach",invoke<foreach_actor>,-2,"..");
    sq_newslot(v,-3,SQFalse);method(v,"Members",invoke<members>,2,".x");sq_newslot(v,-3,SQFalse);
}
}
#endif
