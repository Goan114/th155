// GetKeyFrameData:48e180/48f4b0 creates a non-owning instance for one key.
// BindFrameVariable/Flag also register read-only getters on this shared class.
#ifndef TH155_NATIVE_ACTOR_FRAME_VM_H
#define TH155_NATIVE_ACTOR_FRAME_VM_H
#include "native_actor_timeline.h"
namespace NativeActorFrameVM {
static char tag;
struct Binding {int kind,index;};
inline std::map<std::string,Binding>& bindings(){static std::map<std::string,Binding> value;return value;}
inline void bind(const char* name,int kind,int index){
    if((kind==1 && unsigned(index)<24) || (kind==2 && unsigned(index)<2))bindings()[name]={kind,index};
}
struct View {std::weak_ptr<const th155::ActorPattern> owner;const th155::ActorPatternKey* key;};
inline SQInteger destroy(SQUserPointer p,SQInteger){delete static_cast<View*>(p);return 0;}
inline SQInteger read(HSQUIRRELVM v){
    const SQChar* name;sq_getstring(v,2,&name);const auto found=bindings().find(name);
    if(found==bindings().end()){sq_pushnull(v);return sq_throwobject(v);}
    SQUserPointer p;NativeActorGroupVM::check(v,sq_getinstanceup(v,1,&p,&tag));auto& view=*static_cast<View*>(p);
    auto owner=view.owner.lock();if(!owner)throw std::runtime_error("key frame data owner is no longer available");
    const auto binding=found->second;const auto value=binding.kind==1?SQInteger(view.key->combat[binding.index]):SQInteger(view.key->flags[binding.index]);
    sq_pushinteger(v,value);return 1;
}
inline void push(HSQUIRRELVM v,const th155::NativeActorTimeline& animation){
    if(!animation.active()){sq_pushnull(v);return;}
    sq_pushroottable(v);sq_pushstring(v,"NativeActorHost",-1);NativeActorGroupVM::check(v,sq_get(v,-2));
    sq_pushstring(v,"FrameData",-1);NativeActorGroupVM::check(v,sq_get(v,-2));NativeActorGroupVM::check(v,sq_createinstance(v,-1));
    const auto take=animation.selected();auto view=new View{take->owner,&take->data->keys.at(animation.key)};
    sq_setinstanceup(v,-1,view);sq_setreleasehook(v,-1,destroy);sq_remove(v,-2);sq_remove(v,-2);sq_remove(v,-2);
}
inline void register_class(HSQUIRRELVM v){
    sq_pushstring(v,"FrameData",-1);sq_newclass(v,SQFalse);sq_settypetag(v,-1,&tag);
    NativeWorldVM::method(v,"_get",NativeWorldVM::invoke<read>,2,".s");sq_newslot(v,-3,SQFalse);
}
}
#endif
