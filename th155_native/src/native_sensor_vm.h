// Script Sensor bindings for the ordinary native Actor2D instances.
#ifndef TH155_NATIVE_SENSOR_VM_H
#define TH155_NATIVE_SENSOR_VM_H
#include "native_actor_vm.h"
#include "native_sensor.h"
namespace NativeSensorVM {
static char tag;
using Sensor=th155::NativeSensor<NativeActorVM::Instance>;
inline Sensor& get(HSQUIRRELVM v,SQInteger at=1){SQUserPointer p;
    if(SQ_FAILED(sq_getinstanceup(v,at,&p,&tag))||!p)throw std::runtime_error("expected initialized Sensor instance");return *static_cast<Sensor*>(p);}
inline SQInteger destroy(SQUserPointer p,SQInteger){delete static_cast<Sensor*>(p);return 0;}
inline SQInteger construct(HSQUIRRELVM v){sq_setinstanceup(v,1,new Sensor());sq_setreleasehook(v,1,destroy);return 0;}
inline SQInteger init(HSQUIRRELVM v){const int c=NativeActorVM::render_priority(v,3),i=NativeActorVM::render_priority(v,4),o=NativeActorVM::render_priority(v,5);
    if(sq_gettype(v,2)==OT_INSTANCE)get(v).init(NativeActorVM::shared(v,2),c,i,o);return 0;}
inline SQInteger add(HSQUIRRELVM v){const int x=NativeActorVM::render_priority(v,3),y=NativeActorVM::render_priority(v,4),r=NativeActorVM::render_priority(v,5),weight=NativeActorVM::render_priority(v,6);
    if(sq_gettype(v,2)==OT_INSTANCE)get(v).add(NativeActorVM::shared(v,2),x,y,r,weight);return 0;}
inline SQInteger update(HSQUIRRELVM v){get(v).update();return 0;}
inline SQInteger center(HSQUIRRELVM v){sq_pushinteger(v,SQInteger(get(v).center));return 1;}
template<bool Outer> SQInteger ring(HSQUIRRELVM v){const int n=NativeActorVM::render_priority(v,2);auto& sensor=get(v);sq_pushinteger(v,SQInteger(Outer?sensor.outer[unsigned(n)]:sensor.inner[unsigned(n)]));return 1;}
inline SQInteger snapshot(HSQUIRRELVM v){auto& sensor=get(v,2);sq_newtable(v);using NativeWorldVM::integer;using NativeWorldVM::scalar;
    integer(v,"entries",int(sensor.entries.size()));integer(v,"owner_alive",!sensor.owner.expired());integer(v,"center",int(sensor.center));
    scalar(v,"center_radius",sensor.center_radius);scalar(v,"inner_radius",sensor.inner_radius);scalar(v,"outer_radius",sensor.outer_radius);
    for(bool outer:{false,true}){sq_pushstring(v,outer?"outer":"inner",-1);sq_newarray(v,0);for(auto n:outer?sensor.outer:sensor.inner){sq_pushinteger(v,SQInteger(n));sq_arrayappend(v,-2);}sq_newslot(v,-3,SQFalse);}return 1;
}
inline void register_api(HSQUIRRELVM v){using NativeWorldVM::method;using NativeWorldVM::invoke;
    sq_pushstring(v,"NativeSensorHost",-1);sq_newtable(v);sq_pushstring(v,"Sensor",-1);sq_newclass(v,SQFalse);sq_settypetag(v,-1,&tag);
    method(v,"constructor",invoke<construct>,1,".");method(v,"Init",invoke<init>,5,".....");method(v,"Add",invoke<add>,6,"......");method(v,"Update",invoke<update>,1,".");
    method(v,"GetCenter",invoke<center>,1,".");method(v,"GetInner",invoke<ring<false>>,2,"..");method(v,"GetOuter",invoke<ring<true>>,2,"..");sq_newslot(v,-3,SQFalse);
    method(v,"Snapshot",invoke<snapshot>,2,".x");sq_newslot(v,-3,SQFalse);
}
}
#endif
