// Actor2DGroup contact cache uses real attack shapes and world hurt proxies.
#ifndef TH155_NATIVE_ACTOR_CONTACT_VM_H
#define TH155_NATIVE_ACTOR_CONTACT_VM_H
#include "native_actor_vm.h"
#include "native_actor_direct_contacts.h"
namespace NativeActorContactVM {
using NativeActorGroupVM::Stack;
using NativeActorGroupVM::check;
using Cache=th155::NativeActorContacts<th155::NativeGroupActor>;
inline NativeActorVM::Instance& actor(th155::NativeGroupActor& a){return static_cast<NativeActorVM::Instance&>(a);}
inline std::shared_ptr<th155::NativeActorDirectContacts>& direct_buffer(){static auto value=std::make_shared<th155::NativeActorDirectContacts>();return value;}
static char point_tag;
struct PointView {std::shared_ptr<th155::NativeActorDirectContacts> buffer;unsigned row,index;};
inline th155::NativeDirectContactPoint& direct_point(HSQUIRRELVM v){SQUserPointer p=nullptr;check(v,sq_getinstanceup(v,1,&p,&point_tag));
    if(!p)throw std::runtime_error("uninitialized Actor2D contact point");const auto& view=*static_cast<PointView*>(p);return view.buffer->entries.at(view.row).points.at(view.index);}
inline SQInteger point_destroy(SQUserPointer p,SQInteger){delete static_cast<PointView*>(p);return 0;}
inline SQInteger point_read(HSQUIRRELVM v){const SQChar* name;sq_getstring(v,2,&name);auto& p=direct_point(v);
    if(!std::strcmp(name,"index")){sq_pushinteger(v,SQInteger(p.index));return 1;}
    const float* field=!std::strcmp(name,"x")?&p.x:!std::strcmp(name,"y")?&p.y:!std::strcmp(name,"z")?&p.z:nullptr;
    if(!field){sq_pushnull(v);return sq_throwobject(v);}sq_pushfloat(v,*field);return 1;}
inline SQInteger point_write(HSQUIRRELVM v){const SQChar* name;sq_getstring(v,2,&name);auto& p=direct_point(v);
    if(!std::strcmp(name,"index")){SQInteger n;check(v,sq_getinteger(v,3,&n));p.index=std::uint32_t(n);return 0;}
    float* field=!std::strcmp(name,"x")?&p.x:!std::strcmp(name,"y")?&p.y:!std::strcmp(name,"z")?&p.z:nullptr;
    if(!field){sq_pushnull(v);return sq_throwobject(v);}check(v,sq_getfloat(v,3,field));return 0;}
inline void push_direct_point(HSQUIRRELVM v,unsigned row,unsigned index){
    sq_pushroottable(v);NativeActorVM::field(v,-1,"NativeActorGroupHost");NativeActorVM::field(v,-1,"ContactPoint");check(v,sq_createinstance(v,-1));
    auto view=new PointView{direct_buffer(),row,index};sq_setinstanceup(v,-1,view);sq_setreleasehook(v,-1,point_destroy);
    sq_remove(v,-2);sq_remove(v,-2);sq_remove(v,-2);
}
struct DirectCollector:btCollisionWorld::ContactResultCallback {
    NativeActorVM::Instance& source;
    explicit DirectCollector(NativeActorVM::Instance& a):source(a){m_collisionFilterGroup=-1;m_collisionFilterMask=short(a.callbackMask);}
    btScalar addSingleResult(btManifoldPoint& p,const btCollisionObjectWrapper*,int,int,const btCollisionObjectWrapper* second,int,int)override{
        const auto target=second->getCollisionObject();const unsigned metadata=unsigned(target->getUserIndex());
        const auto& q=p.getPositionWorldOnB();return direct_buffer()->record(&source,target,target->getUserPointer(),metadata>>16,metadata&0xffff,q.x(),q.y(),q.z())?1.f:0.f;
    }
};
inline void direct(NativeActorVM::Instance& a){
    if(!(a.flags&2) || !a.group)return;
    auto source=a.group_source.lock();if(!source || !a.group->world)throw std::runtime_error("Actor2D direct contact requires its collision world");
    auto& buffer=*direct_buffer();buffer.reset();DirectCollector query(a);
    for(const auto& shape:a.collision.shapes[2])a.group->world->dynamics().contactTest(&shape->object,query);
    auto v=a.vm;Stack stack(v);sq_newarray(v,0);NativeActorGroupVM::Object points(v,-1);sq_pop(v,1);
    //4c3403..4c35da repeats the collected target list per source attack shape.
    for(unsigned pass=0;pass<a.collision.shapes[2].size();++pass)for(unsigned i=0;i<buffer.used;++i){
        const auto& row=buffer.entries[i];points.push();check(v,sq_arrayresize(v,-1,SQInteger(row.count)));
        for(unsigned j=0;j<row.count;++j){sq_pushinteger(v,j);push_direct_point(v,i,j);check(v,sq_rawset(v,-3));}sq_pop(v,1);
        const auto callback=row.kind==2?source->on_hit_actor:row.kind==8?source->on_hit_collision:nullptr;
        if(!callback)continue;
        callback->function.push();callback->environment.push();sq_pushobject(v,a.script);
        if(row.kind==2){auto target=static_cast<NativeActorVM::Instance*>(row.owner);sq_pushobject(v,target->script);}
        points.push();check(v,sq_call(v,row.kind==2?4:3,SQFalse,SQTrue));
    }
}
struct Collector:btCollisionWorld::ContactResultCallback {
    Cache& cache;Cache::Entry& entry;
    Collector(Cache& c,Cache::Entry& e):cache(c),entry(e){m_collisionFilterGroup=-1;m_collisionFilterMask=short(actor(*entry.actor).callbackMask);}
    btScalar addSingleResult(btManifoldPoint& p,const btCollisionObjectWrapper* first,int,int,const btCollisionObjectWrapper* second,int,int)override{
        auto a=first->getCollisionObject()->getUserPointer(),b=second->getCollisionObject()->getUserPointer();
        if(a==b)return 0;
        // Only PAT hurt shapes are registered in this native world path.
        auto target=static_cast<NativeActorVM::Instance*>(b);
        return cache.record(entry,*target,p.getPositionWorldOnB(),p.getDistance())?1.f:0.f;
    }
};
inline SQInteger cache(HSQUIRRELVM v){auto& instance=NativeActorGroupVM::get(v);auto& group=instance.group;if(!group.world)return 0;
    instance.contacts.build(group.cached(),group.update_mask,[&](Cache::Entry& entry){
        Collector callback(instance.contacts,entry);
        for(const auto& shape:actor(*entry.actor).collision.shapes[2])group.world->dynamics().contactTest(&shape->object,callback);
    },[](th155::NativeGroupActor& value){auto callback=actor(value).contact;if(callback)callback->call();});return 0;
}
inline void point(HSQUIRRELVM v,const btVector3& p){HSQOBJECT result;
    {Stack stack(v);sq_pushroottable(v);NativeActorVM::field(v,-1,"manbow");NativeActorVM::field(v,-1,"Vector3");sq_push(v,-2);check(v,sq_call(v,1,SQTrue,SQTrue));
        const auto at=sq_gettop(v);const char* names[]={"x","y","z"};for(unsigned i=0;i<3;++i){sq_pushstring(v,names[i],-1);sq_pushfloat(v,p[i]);check(v,sq_set(v,at));}
        sq_getstackobj(v,at,&result);sq_addref(v,&result);
    }sq_pushobject(v,result);sq_release(v,&result);
}
inline SQInteger consume(HSQUIRRELVM v){auto& instance=NativeActorGroupVM::get(v);if(!instance.group.world || sq_gettype(v,5)!=OT_CLOSURE)return 0;
    const auto source=unsigned(NativeActorVM::render_priority(v,2)),target=unsigned(NativeActorVM::render_priority(v,3));
    instance.contacts.consume(instance.group.cached(),source,target,[](const th155::NativeGroupActor& a){return static_cast<const NativeActorVM::Instance&>(a).callbackGroup;},
        [&](th155::NativeGroupActor& a,th155::NativeGroupActor& b,const btVector3& p){Stack stack(v);sq_push(v,5);sq_push(v,4);sq_pushobject(v,actor(a).script);sq_pushobject(v,actor(b).script);point(v,p);check(v,sq_call(v,4,SQFalse,SQTrue));});return 0;
}
inline SQInteger snapshot(HSQUIRRELVM v){const auto& cache=NativeActorGroupVM::get(v,2).contacts;sq_newarray(v,0);
    for(const auto& entry:cache.entries)for(const auto& hit:entry.hits){sq_newtable(v);NativeWorldVM::integer(v,"actor",actor(*entry.actor).id);NativeWorldVM::integer(v,"target_index",hit.first);sq_pushstring(v,"points",-1);sq_newarray(v,0);
        for(const auto& p:hit.second){sq_newarray(v,0);for(unsigned i=0;i<3;++i){sq_pushfloat(v,p[i]);sq_arrayappend(v,-2);}sq_arrayappend(v,-2);}sq_newslot(v,-3,SQFalse);sq_arrayappend(v,-2);
    }return 1;
}
inline void register_api(HSQUIRRELVM v){using NativeWorldVM::method;using NativeWorldVM::invoke;Stack stack(v);sq_pushroottable(v);NativeActorVM::field(v,-1,"NativeActorGroupHost");NativeActorVM::field(v,-1,"Actor2DGroup");
    method(v,"CacheContactTest",invoke<cache>,1,".");method(v,"ContactTest",invoke<consume>,5,".....");sq_pop(v,1);method(v,"ContactSnapshot",invoke<snapshot>,2,".x");
    direct_buffer()=std::make_shared<th155::NativeActorDirectContacts>();
    sq_pushstring(v,"ContactPoint",-1);sq_newclass(v,SQFalse);sq_settypetag(v,-1,&point_tag);
    method(v,"_get",invoke<point_read>,2,".s");method(v,"_set",invoke<point_write>,3,".s.");sq_newslot(v,-3,SQFalse);
}
}
inline void NativeActorVM::Instance::contact_actor(){NativeActorContactVM::direct(*this);}
#endif
