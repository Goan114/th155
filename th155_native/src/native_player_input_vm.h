// Native player devices. UI input is migrated separately from the STORY path.
#ifndef TH155_NATIVE_PLAYER_INPUT_VM_H
#define TH155_NATIVE_PLAYER_INPUT_VM_H
#include "native_player_input.h"
#include "native_actor_group_vm.h"
namespace NativePlayerInputVM {
static char device_tag,mapping_tag;
static const th155::NativeRawInput* raw;
inline SQInteger missing(HSQUIRRELVM v){sq_pushnull(v);return sq_throwobject(v);}
struct Handle{std::shared_ptr<th155::NativePlayerInput> input;};
inline Handle& handle(HSQUIRRELVM v,SQInteger at=1){SQUserPointer p;
    if(SQ_FAILED(sq_getinstanceup(v,at,&p,&device_tag)) || !p)throw std::runtime_error("expected native input device");return *static_cast<Handle*>(p);}
inline th155::NativeDeviceMapping& mapping(HSQUIRRELVM v,SQInteger at=1){SQUserPointer p;
    if(SQ_FAILED(sq_getinstanceup(v,at,&p,&mapping_tag)) || !p)throw std::runtime_error("expected DeviceMapping");return *static_cast<th155::NativeDeviceMapping*>(p);}
inline bool is_device(HSQUIRRELVM v,SQInteger at){SQUserPointer p=nullptr;return SQ_SUCCEEDED(sq_gettypetag(v,at,&p))&&p==&device_tag;}
inline SQInteger destroy_device(SQUserPointer p,SQInteger){delete static_cast<Handle*>(p);return 0;}
inline SQInteger destroy_mapping(SQUserPointer p,SQInteger){delete static_cast<th155::NativeDeviceMapping*>(p);return 0;}
inline SQInteger construct_mapping(HSQUIRRELVM v){sq_setinstanceup(v,1,new th155::NativeDeviceMapping());sq_setreleasehook(v,1,destroy_mapping);return 0;}
template<class T> SQInteger construct(HSQUIRRELVM v){auto h=new Handle();h->input=std::make_shared<T>();sq_setinstanceup(v,1,h);sq_setreleasehook(v,1,destroy_device);return 0;}
inline int mapping_index(const char* name){
    static const char* names[]={"device","up","down","left","right","analog_x","analog_y","rotate_x","rotate_y","b0","b1","b2","b3","b4","b5","b6","b7","b8","b9","b10","b11"};
    for(unsigned i=0;i<21;++i)if(!std::strcmp(name,names[i]))return i;
    if(!std::strcmp(name,"axis_digital")||!std::strcmp(name,"axis_analog")||!std::strcmp(name,"rotate"))return 20;
    return -1;
}
inline int data_index(const char* name){
    if(!std::strcmp(name,"x"))return 0;if(!std::strcmp(name,"y"))return 1;
    if(!std::strcmp(name,"xr"))return 14;if(!std::strcmp(name,"yr"))return 15;
    if(!std::strcmp(name,"ax"))return 28;if(!std::strcmp(name,"ay"))return 29;
    if(!std::strcmp(name,"direction"))return 34;if(!std::strcmp(name,"power"))return 35;
    for(unsigned i=0;i<12;++i){char key[8];std::sprintf(key,"b%u",i);if(!std::strcmp(name,key))return 2+i;
        std::sprintf(key,"b%ur",i);if(!std::strcmp(name,key))return 16+i;}
    return -1;
}
inline SQInteger mapping_get(HSQUIRRELVM v){const SQChar* name;sq_getstring(v,2,&name);const int n=mapping_index(name);
    if(n<0)return missing(v);sq_pushinteger(v,mapping(v).value[n]);return 1;}
inline SQInteger mapping_set(HSQUIRRELVM v){const SQChar* name;sq_getstring(v,2,&name);const int n=mapping_index(name);if(n<0)return missing(v);
    SQInteger value;NativeActorGroupVM::check(v,sq_getinteger(v,3,&value));mapping(v).value[n]=value;return 0;}
inline SQInteger data_get(HSQUIRRELVM v){const SQChar* name;sq_getstring(v,2,&name);const int n=data_index(name);if(n<0)return missing(v);
    auto& data=handle(v).input->data;if(n<28){int value;std::memcpy(&value,reinterpret_cast<const unsigned char*>(&data)+4*n,4);sq_pushinteger(v,value);}
    else{float value;std::memcpy(&value,reinterpret_cast<const unsigned char*>(&data)+4*n,4);sq_pushfloat(v,value);}return 1;}
inline SQInteger data_set(HSQUIRRELVM v){const SQChar* name;sq_getstring(v,2,&name);const int n=data_index(name);if(n<0)return missing(v);
    auto out=reinterpret_cast<unsigned char*>(&handle(v).input->data)+4*n;
    if(sq_gettype(v,3)==OT_BOOL){SQBool value;sq_getbool(v,3,&value);if(n<28){const int number=value?1:0;std::memcpy(out,&number,4);}else{const float number=value?1.f:0.f;std::memcpy(out,&number,4);}}
    else if(n<28){SQInteger value;NativeActorGroupVM::check(v,sq_getinteger(v,3,&value));std::memcpy(out,&value,4);}
    else{SQFloat value;NativeActorGroupVM::check(v,sq_getfloat(v,3,&value));std::memcpy(out,&value,4);}return 0;
}
inline SQInteger update(HSQUIRRELVM v){handle(v).input->update(*raw);return 0;}
inline SQInteger clear(HSQUIRRELVM v){handle(v).input->clear();return 0;}
inline SQInteger lock(HSQUIRRELVM v){handle(v).input->lock();return 0;}
inline SQInteger last_device(HSQUIRRELVM v){sq_pushinteger(v,handle(v).input->last_device());return 1;}
inline SQInteger assign(HSQUIRRELVM v){auto single=dynamic_cast<th155::NativeSingleInput*>(handle(v).input.get());
    if(!single)throw std::runtime_error("SetDeviceAssign requires InputSingle");single->assign(mapping(v,2),unsigned(raw->pads.size()));return 0;}
inline th155::NativeMultiInput& multi(HSQUIRRELVM v){auto p=dynamic_cast<th155::NativeMultiInput*>(handle(v).input.get());if(!p)throw std::runtime_error("expected InputMulti");return *p;}
inline SQInteger append(HSQUIRRELVM v){if(is_device(v,2))multi(v).append(handle(v,2).input);return 0;}
inline SQInteger release(HSQUIRRELVM v){multi(v).release();return 0;}
inline SQInteger detect(HSQUIRRELVM v){sq_pushbool(v,is_device(v,2));return 1;}
inline SQInteger call(HSQUIRRELVM v){
    // This Squirrel version has a VM-wide root table. Scope the original
    // factory's engine namespace to this synchronous call; restore on errors.
    using NativeActorGroupVM::Object;
    sq_pushroottable(v);Object previous(v,-1);sq_pop(v,1);
    sq_push(v,2);NativeActorGroupVM::check(v,sq_setroottable(v));
    sq_push(v,3);sq_push(v,4);const SQInteger size=sq_getsize(v,5);
    for(SQInteger i=0;i<size;++i){sq_pushinteger(v,i);sq_get(v,5);}
    const SQRESULT result=sq_call(v,1+size,SQTrue,SQFalse);
    if(SQ_FAILED(result)){
        sq_getlasterror(v);Object error(v,-1);sq_pop(v,1);previous.push();sq_setroottable(v);error.push();return sq_throwobject(v);
    }
    previous.push();sq_setroottable(v);return 1;
}
inline SQInteger snapshot(HSQUIRRELVM v){auto& input=*handle(v,2).input;using NativeWorldVM::integer;
    sq_newtable(v);integer(v,"last_device",input.last_device());
    if(auto p=dynamic_cast<th155::NativeMultiInput*>(&input))integer(v,"sources",int(p->sources.size()));
    if(auto p=dynamic_cast<th155::NativeSingleInput*>(&input))integer(v,"lock_mask",p->lock_mask);
    sq_pushstring(v,"words",-1);sq_newarray(v,0);unsigned words[36];std::memcpy(words,&input.data,144);
    for(auto value:words){sq_pushinteger(v,SQInteger(value));sq_arrayappend(v,-2);}sq_newslot(v,-3,SQFalse);return 1;
}
inline void register_api(HSQUIRRELVM v,const th155::NativeRawInput* source){
    using NativeWorldVM::method;using NativeWorldVM::invoke;raw=source;
    sq_pushstring(v,"NativePlayerInputHost",-1);sq_newtable(v);
    sq_pushstring(v,"DeviceMapping",-1);sq_newclass(v,SQFalse);sq_settypetag(v,-1,&mapping_tag);
    method(v,"constructor",invoke<construct_mapping>,1,".");method(v,"_get",invoke<mapping_get>,2,".s");method(v,"_set",invoke<mapping_set>,3,".si");sq_newslot(v,-3,SQFalse);
    for(unsigned i=0;i<2;++i){sq_pushstring(v,i?"InputMulti":"InputSingle",-1);sq_newclass(v,SQFalse);sq_settypetag(v,-1,&device_tag);
        method(v,"constructor",i?invoke<construct<th155::NativeMultiInput>>:invoke<construct<th155::NativeSingleInput>>,1,".");
        method(v,"_get",invoke<data_get>,2,".s");method(v,"_set",invoke<data_set>,3,".s.");method(v,"Update",invoke<update>,1,".");method(v,"Clear",invoke<clear>,1,".");method(v,"Lock",invoke<lock>,1,".");
        method(v,"GetLastDevice",invoke<last_device>,1,".");
        if(i){method(v,"Append",invoke<append>,2,"..");method(v,"Release",invoke<release>,1,".");}
        else method(v,"SetDeviceAssign",invoke<assign>,2,".x");
        sq_newslot(v,-3,SQFalse);
    }
    method(v,"IsDevice",invoke<detect>,2,"..");method(v,"Call",invoke<call>,5,".tcta");method(v,"Snapshot",invoke<snapshot>,2,".x");sq_newslot(v,-3,SQFalse);
}
}
#endif
