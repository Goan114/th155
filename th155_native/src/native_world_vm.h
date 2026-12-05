// Native Squirrel instance ownership for manbow.World2D.
#ifndef TH155_NATIVE_WORLD_VM_H
#define TH155_NATIVE_WORLD_VM_H
#include <squirrel.h>
#include <stdexcept>
#include <cstring>
#include "native_world.h"
namespace NativeWorldVM {
static char tag;
struct Handle {std::shared_ptr<th155::NativeWorld> world=std::make_shared<th155::NativeWorld>();};
inline std::shared_ptr<th155::NativeWorld>& shared(HSQUIRRELVM v,SQInteger at=1) {
    SQUserPointer p;
    if(SQ_FAILED(sq_getinstanceup(v,at,&p,&tag)) || !p)throw std::runtime_error("expected initialized World2D instance");
    return static_cast<Handle*>(p)->world;
}
inline th155::NativeWorld& get(HSQUIRRELVM v,SQInteger at=1){return *shared(v,at);}
inline SQInteger destroy(SQUserPointer p,SQInteger){delete static_cast<Handle*>(p);return 0;}
inline SQInteger construct(HSQUIRRELVM v){sq_setinstanceup(v,1,new Handle());sq_setreleasehook(v,1,destroy);return 0;}
inline SQInteger init(HSQUIRRELVM v){float a[6];for(unsigned i=0;i<6;++i)sq_getfloat(v,i+2,a+i);get(v).init(a[0],a[1],a[2],a[3],a[4],a[5]);return 0;}
inline SQInteger clear(HSQUIRRELVM v){get(v).clear();return 0;}
inline SQInteger release(HSQUIRRELVM v){get(v).release();return 0;}
inline SQInteger update(HSQUIRRELVM v){auto& w=get(v);if(!w.initialized())return sq_throwerror(v,"World2D.Update requires Init");w.update();return 0;}
inline void integer(HSQUIRRELVM v,const char* name,int n){sq_pushstring(v,name,-1);sq_pushinteger(v,n);sq_newslot(v,-3,SQFalse);}
inline void scalar(HSQUIRRELVM v,const char* name,float n){sq_pushstring(v,name,-1);sq_pushfloat(v,n);sq_newslot(v,-3,SQFalse);}
inline void vector(HSQUIRRELVM v,const char* name,const btVector3& p){sq_pushstring(v,name,-1);sq_newarray(v,0);for(unsigned i=0;i<3;++i){sq_pushfloat(v,p[i]);sq_arrayappend(v,-2);}sq_newslot(v,-3,SQFalse);}
inline SQInteger snapshot(HSQUIRRELVM v){
    auto& w=get(v,2);sq_newtable(v);integer(v,"initialized",w.initialized()?1:0);if(!w.initialized())return 1;
    btVector3 lo,hi;w.sweep().getBroadphaseAabb(lo,hi);vector(v,"aabb_min",lo);vector(v,"aabb_max",hi);vector(v,"gravity",w.dynamics().getGravity());
    integer(v,"max_handles",w.sweep().capacity());integer(v,"num_handles",w.sweep().getNumHandles());integer(v,"collision_objects",w.dynamics().getNumCollisionObjects());
    scalar(v,"local_time",w.dynamics().local_time());scalar(v,"fixed_step",w.dynamics().fixed_step());
    sq_pushstring(v,"solver_info_words",-1);sq_newarray(v,0);unsigned words[21];static_assert(sizeof(btContactSolverInfo)==84,"solver ABI differs");std::memcpy(words,&w.dynamics().getSolverInfo(),84);
    for(unsigned n:words){sq_pushinteger(v,SQInteger(n));sq_arrayappend(v,-2);}sq_newslot(v,-3,SQFalse);return 1;
}
template<SQFUNCTION F> SQInteger invoke(HSQUIRRELVM v){try{return F(v);}catch(const std::exception& e){return sq_throwerror(v,e.what());}}
inline void method(HSQUIRRELVM v,const char* name,SQFUNCTION f,SQInteger count,const char* types){
    sq_pushstring(v,name,-1);sq_newclosure(v,f,0);sq_setparamscheck(v,count,types);sq_setnativeclosurename(v,-1,name);sq_newslot(v,-3,SQFalse);
}
inline void register_api(HSQUIRRELVM v) {
    sq_pushstring(v,"NativeWorldHost",-1);sq_newtable(v);sq_pushstring(v,"World2D",-1);sq_newclass(v,SQFalse);sq_settypetag(v,-1,&tag);
    method(v,"constructor",invoke<construct>,1,".");method(v,"Init",invoke<init>,7,".nnnnnn");
    method(v,"Update",invoke<update>,1,".");method(v,"Clear",invoke<clear>,1,".");method(v,"Release",invoke<release>,1,".");
    sq_newslot(v,-3,SQFalse);method(v,"Snapshot",invoke<snapshot>,2,".x");sq_newslot(v,-3,SQFalse);
}
}
#endif
