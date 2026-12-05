// Script-facing group ownership,camera and captured callback environment.
#ifndef TH155_NATIVE_ACTOR_GROUP_VM_H
#define TH155_NATIVE_ACTOR_GROUP_VM_H
#include <squirrel.h>
#include <string>
#include <algorithm>
#include "native_actor_group.h"
#include "native_actor_contacts.h"
#include "native_world_vm.h"
namespace NativeActorGroupVM {
static char tag;
struct Stack {
    HSQUIRRELVM vm;SQInteger top;
    explicit Stack(HSQUIRRELVM v):vm(v),top(sq_gettop(v)){}
    ~Stack(){sq_settop(vm,top);}
};
inline void check(HSQUIRRELVM v,SQRESULT result){
    if(SQ_SUCCEEDED(result))return;
    sq_getlasterror(v);const SQChar* error=nullptr;sq_getstring(v,-1,&error);
    std::string text=error?error:"Actor2DGroup script callback failed";sq_pop(v,1);throw std::runtime_error(text);
}
struct Object {
    HSQUIRRELVM vm;HSQOBJECT object;
    Object(HSQUIRRELVM v,SQInteger i):vm(v){sq_getstackobj(vm,i,&object);sq_addref(vm,&object);}
    ~Object(){sq_release(vm,&object);}
    Object(const Object&)=delete;Object& operator=(const Object&)=delete;
    void push()const{sq_pushobject(vm,object);}
};
struct Callback {
    Object environment,function;
    explicit Callback(HSQUIRRELVM v):environment(v,2),function(v,3){}
    void call(){auto v=function.vm;Stack stack(v);function.push();environment.push();check(v,sq_call(v,1,SQFalse,SQTrue));}
};
struct Camera:th155::NativeGroupCamera {
    Object object;
    Camera(HSQUIRRELVM v,SQInteger i):object(v,i){}
    float get(const char* name){auto v=object.vm;Stack stack(v);object.push();sq_pushstring(v,name,-1);check(v,sq_get(v,-2));SQFloat result;check(v,sq_getfloat(v,-1,&result));return result;}
    void set(const char* name,float value){auto v=object.vm;Stack stack(v);object.push();sq_pushstring(v,name,-1);sq_pushfloat(v,value);check(v,sq_set(v,-3));}
    void offset(float x,float y){
        set("left",get("left")+x);set("right",get("right")+x);set("top",get("top")+y);set("bottom",get("bottom")+y);
        auto v=object.vm;Stack stack(v);object.push();sq_pushstring(v,"UpdateViewProjectionMatrix",-1);check(v,sq_get(v,-2));object.push();check(v,sq_call(v,1,SQFalse,SQTrue));
    }
    float top()override{return get("top");}float bottom()override{return get("bottom");}
};
struct Instance {
    th155::NativeActorGroup group;
    th155::NativeActorContacts<th155::NativeGroupActor> contacts;
    std::shared_ptr<Callback> on_hit_actor,on_hit_collision;
    void unbind(){contacts.entries.clear();group.release_members();group.on_move=nullptr;on_hit_actor.reset();on_hit_collision.reset();group.camera.reset();group.world.reset();}
};
struct Handle {std::shared_ptr<Instance> instance=std::make_shared<Instance>();};
inline std::vector<std::weak_ptr<Instance>>& instances(){static std::vector<std::weak_ptr<Instance>> list;return list;}
inline std::shared_ptr<Instance>& shared(HSQUIRRELVM v,SQInteger at=1){SQUserPointer p;
    if(SQ_FAILED(sq_getinstanceup(v,at,&p,&tag))||!p)throw std::runtime_error("expected Actor2DGroup instance");return static_cast<Handle*>(p)->instance;}
inline Instance& get(HSQUIRRELVM v,SQInteger at=1){return *shared(v,at);}
inline SQInteger destroy(SQUserPointer p,SQInteger){delete static_cast<Handle*>(p);return 0;}
inline SQInteger construct(HSQUIRRELVM v){auto handle=new Handle();auto& list=instances();list.erase(std::remove_if(list.begin(),list.end(),[](const std::weak_ptr<Instance>& p){return p.expired();}),list.end());list.push_back(handle->instance);sq_setinstanceup(v,1,handle);sq_setreleasehook(v,1,destroy);return 0;}
inline void shutdown(HSQUIRRELVM v){
    // The runtime owns one VM. Drop every native-held script reference before
    // SQSharedState finalizes RefTable. Pin native ownership while releasing
    // environments:managers can retain the group after its script handle dies.
    auto& list=instances();while(!list.empty()){
        auto instance=list.back().lock();list.pop_back();if(instance)instance->unbind();
    }
}
inline SQInteger update(HSQUIRRELVM v){get(v).group.update();return 0;}
inline SQInteger refresh(HSQUIRRELVM v){get(v).group.refresh();return 0;}
inline SQInteger size(HSQUIRRELVM v){sq_pushinteger(v,get(v).group.size());return 1;}
inline SQInteger clear(HSQUIRRELVM v){SQInteger mask;sq_getinteger(v,2,&mask);get(v).group.clear(unsigned(mask));return 0;}
inline SQInteger clear_all(HSQUIRRELVM v){get(v).group.clear(~0u);return 0;}
inline SQInteger set_world(HSQUIRRELVM v){auto& g=get(v).group;if(sq_gettype(v,2)==OT_NULL)g.world.reset();else g.world=NativeWorldVM::shared(v,2);return 0;}
inline SQInteger set_camera(HSQUIRRELVM v){auto& g=get(v).group;if(sq_gettype(v,2)==OT_NULL)g.camera.reset();else g.camera=std::make_shared<Camera>(v,2);return 0;}
inline SQInteger set_type(HSQUIRRELVM v){SQInteger type;sq_getinteger(v,2,&type);get(v).group.update_type=int(type);return 0;}
inline SQInteger set_mask(HSQUIRRELVM v){SQInteger mask;sq_getinteger(v,2,&mask);get(v).group.update_mask=unsigned(mask);return 0;}
inline SQInteger set_move(HSQUIRRELVM v){auto& g=get(v).group;if(sq_gettype(v,3)==OT_NULL)g.on_move=nullptr;
    else{auto callback=std::make_shared<Callback>(v);g.on_move=[callback](){callback->call();};}return 0;}
inline SQInteger set_hit_actor(HSQUIRRELVM v){get(v).on_hit_actor=sq_gettype(v,3)==OT_NULL?nullptr:std::make_shared<Callback>(v);return 0;}
inline SQInteger set_hit_collision(HSQUIRRELVM v){get(v).on_hit_collision=sq_gettype(v,3)==OT_NULL?nullptr:std::make_shared<Callback>(v);return 0;}
inline SQInteger move(HSQUIRRELVM v){SQFloat x,y;sq_getfloat(v,2,&x);sq_getfloat(v,3,&y);get(v).group.move(x,y);return 0;}
inline SQInteger loop_vertical(HSQUIRRELVM v){SQFloat period;sq_getfloat(v,2,&period);get(v).group.loop_vertical(period);return 0;}
inline SQInteger snapshot(HSQUIRRELVM v){auto& g=get(v,2).group;sq_newtable(v);
    NativeWorldVM::integer(v,"cached_size",g.size());NativeWorldVM::integer(v,"pending_size",g.pending_size());NativeWorldVM::integer(v,"update_type",g.update_type);
    NativeWorldVM::integer(v,"update_mask",g.update_mask);NativeWorldVM::integer(v,"has_camera",bool(g.camera));NativeWorldVM::integer(v,"has_world",bool(g.world));NativeWorldVM::integer(v,"world_initialized",g.world&&g.world->initialized());return 1;}
inline void register_api(HSQUIRRELVM v){
    using NativeWorldVM::method;using NativeWorldVM::invoke;
    sq_pushstring(v,"NativeActorGroupHost",-1);sq_newtable(v);sq_pushstring(v,"Actor2DGroup",-1);sq_newclass(v,SQFalse);sq_settypetag(v,-1,&tag);
    method(v,"constructor",invoke<construct>,1,".");method(v,"Update",invoke<update>,1,".");method(v,"Refresh",invoke<refresh>,1,".");method(v,"GetSize",invoke<size>,1,".");
    method(v,"Clear",invoke<clear>,2,".i");method(v,"ClearAll",invoke<clear_all>,1,".");method(v,"SetWorld",invoke<set_world>,2,"..");method(v,"SetCamera",invoke<set_camera>,2,"..");
    method(v,"SetUpdateType",invoke<set_type>,2,".i");method(v,"SetUpdateMask",invoke<set_mask>,2,".i");
    method(v,"SetOnMoveCallbackFunction",invoke<set_move>,3,"...");method(v,"SetOnHitActorCallbackFunction",invoke<set_hit_actor>,3,"...");method(v,"SetOnHitCollisionCallbackFunction",invoke<set_hit_collision>,3,"...");
    method(v,"Move",invoke<move>,3,".nn");method(v,"LoopVertical",invoke<loop_vertical>,2,".n");sq_newslot(v,-3,SQFalse);
    method(v,"Snapshot",invoke<snapshot>,2,".x");sq_newslot(v,-3,SQFalse);
}
}
#endif
