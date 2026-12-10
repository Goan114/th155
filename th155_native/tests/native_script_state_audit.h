// Diagnostic build only. Read class field slots directly, without getters or actor callbacks.
#ifndef TH155_NATIVE_SCRIPT_STATE_AUDIT_H
#define TH155_NATIVE_SCRIPT_STATE_AUDIT_H
#include "script_state_digest.h"
#include <map>
#pragma push_macro("Yield")
#undef Yield
#include "../reference/SQUIRREL3/squirrel/sqpcheader.h"
#include "../reference/SQUIRREL3/squirrel/sqstring.h"
#include "../reference/SQUIRREL3/squirrel/sqtable.h"
#include "../reference/SQUIRREL3/squirrel/sqclass.h"
#include "../reference/SQUIRREL3/squirrel/sqstate.h"
#include "../reference/SQUIRREL3/squirrel/sqvm.h"
#include "../reference/SQUIRREL3/squirrel/sqarray.h"
#pragma pop_macro("Yield")
namespace NativeScriptStateAudit {
static_assert(_MSC_FULL_VER==190024210 && sizeof(void*)==4,"pinned compiler and x86 required");
inline std::map<SQClass*,std::vector<ScriptStateAudit::Field>>& schemas(){static std::map<SQClass*,std::vector<ScriptStateAudit::Field>> value;return value;}
inline const SQObjectPtr* data_slot(SQInstance* instance,const char* name){
    SQObjectPtr pos,key,index;SQInteger next;
    while((next=instance->_class->_members->Next(false,pos,key,index))!=-1){pos=next;
        if(sq_type(key)==OT_STRING && !std::strcmp(_stringval(key),name) && sq_type(index)==OT_INTEGER && _member_type(index)==MEMBER_TYPE_FIELD)return &instance->_values[_member_idx(index)];
    }return nullptr;
}
#ifdef TH155_AUDIT_VALUE_ARRAYS
inline void value_arrays(SQInstance* owner,int count,unsigned side,unsigned role){
    const char* names[]=TH155_AUDIT_VALUE_ARRAYS;
    for(unsigned j=0;names[j];++j){const auto slot=data_slot(owner,names[j]);
        if(slot && sq_type(*slot)!=OT_ARRAY){std::fprintf(stderr,"AUDIT_ERROR value_array_not_array %s\n",names[j]);continue;}
        const unsigned size=slot?unsigned(_array(*slot)->Size()):0;
        if(size>256){std::fprintf(stderr,"AUDIT_ERROR value_array_bound\n");continue;}
        std::fprintf(stderr,"AUDIT_VALUES %d %u %u ",count,side,role);
        for(const char* p=names[j];*p;++p)std::fprintf(stderr,"%02x",unsigned(static_cast<unsigned char>(*p)));
        std::fprintf(stderr," %u %u",unsigned(slot!=nullptr),size);
        for(unsigned i=0;i<size;++i){const auto& value=_realval(_array(*slot)->_values[i]);unsigned type=unsigned(sq_type(value)),bits=unsigned(_rawval(value));
            if(type==0x01000001)bits=0;else if(!ScriptStateAudit::primitive(type)){type=0xffffffff;bits=0;}
            std::fprintf(stderr," %08x:%08x",type,bits);
        }std::fputc('\n',stderr);
    }
}
#endif
#if defined(TH155_AUDIT_ARRAY_WATCH) && TH155_AUDIT_ARRAY_WATCH
struct ArrayChild {unsigned serial;std::weak_ptr<NativeActorVM::Instance> actor;bool ended;};
inline std::map<SQInstance*,std::vector<ArrayChild>>& array_children(){static std::map<SQInstance*,std::vector<ArrayChild>> children;return children;}
inline std::pair<unsigned,unsigned> array_field(SQInstance* actor,const char* path){
    const char* dot=std::strchr(path,'.');const std::string name(path,dot?dot-path:std::strlen(path));const auto slot=data_slot(actor,name.c_str());
    if(!slot)return {0,0};
    if(!dot || sq_type(*slot)==OT_NULL)return {unsigned(sq_type(*slot)),sq_type(*slot)==OT_NULL?0:unsigned(_rawval(*slot))};
    if(sq_type(*slot)!=OT_TABLE)return {0,0};
    SQObjectPtr pos,key,value;SQInteger next;
    while((next=_table(*slot)->Next(false,pos,key,value))!=-1){pos=next;
        if(sq_type(key)==OT_STRING && !std::strcmp(_stringval(key),dot+1))return {unsigned(sq_type(value)),sq_type(value)==OT_NULL?0:unsigned(_rawval(value))};
    }return {0,0};
}
inline void array(HSQUIRRELVM v,SQInstance* owner,int count,unsigned side,unsigned role){
    const auto slot=data_slot(owner,TH155_AUDIT_ARRAY_MEMBER);std::vector<unsigned> ids;auto& children=array_children()[owner];
    if(slot && sq_type(*slot)!=OT_ARRAY){std::fprintf(stderr,"AUDIT_ERROR array_member_not_array\n");return;}
    if(slot)for(SQInteger index=0;index<_array(*slot)->Size();++index){
        const auto& entry=_array(*slot)->_values[index];
        const auto& value=_realval(entry);
        if(sq_type(value)==OT_NULL){ids.push_back(0);continue;}
        if(sq_type(value)!=OT_INSTANCE){std::fprintf(stderr,"AUDIT_ERROR array_member_not_actor\n");return;}
        const auto child=static_cast<NativeActorVM::Handle*>(_instance(value)->_userpointer)->instance;
        auto found=std::find_if(children.begin(),children.end(),[&](const ArrayChild& c){return c.serial==child->serial;});
        if(found==children.end()){children.push_back({child->serial,child,false});ids.push_back(unsigned(children.size()));}
        else ids.push_back(unsigned(found-children.begin())+1);
    }
    std::fprintf(stderr,"AUDIT_ARRAY %d %u %u %u %u",count,side,role,unsigned(slot!=nullptr),unsigned(ids.size()));
    for(unsigned id:ids)std::fprintf(stderr," %u",id);std::fputc('\n',stderr);
    const char* fields[]=TH155_AUDIT_ARRAY_FIELDS;
    for(unsigned i=0;i<children.size();++i){auto& tracked=children[i];ScriptStateAudit::ArrayChildState state;std::shared_ptr<NativeActorVM::Instance> actor;
        if(!tracked.ended){const auto child=tracked.actor.lock();
            if(child && child->group){state.attached=1;state.motion=child->animation->motion;state.take=child->animation->take;state.key=child->animation->key;
                std::memcpy(&state.x,&child->x,4);std::memcpy(&state.y,&child->y,4);actor=child;}
            else tracked.ended=true;
        }
        for(unsigned j=0;fields[j];++j){const auto value=actor?array_field(_instance(actor->script),fields[j]):std::make_pair(0x01000001u,0u);state.fields.push_back(value);
            if(!ScriptStateAudit::primitive(value.first))std::fprintf(stderr,"AUDIT_ERROR array_child_field_not_primitive %s\n",fields[j]);}
        ScriptStateAudit::print_array_child(stderr,count,side,role,i+1,state);
    }
}
#endif
#if defined(TH155_AUDIT_CHILD_MOTION) && TH155_AUDIT_CHILD_MOTION!=0
inline void child(HSQUIRRELVM v,SQInstance* owner,int count,unsigned side,unsigned role){
    auto& native=NativeActorVM::get(v,2);const bool eligible=native.animation && (TH155_AUDIT_CHILD_MOTION<0 || native.animation->motion==TH155_AUDIT_CHILD_MOTION);
    const auto parent=eligible?data_slot(owner,TH155_AUDIT_CHILD_MEMBER):nullptr;
    SQObject object;object._type=OT_NULL;if(parent)object=_realval(*parent);
    const auto instance=sq_type(object)==OT_INSTANCE?_instance(object):nullptr;
    std::fprintf(stderr,"AUDIT_CHILD %d %u %u %u %u",count,side,role,unsigned(eligible),unsigned(instance!=nullptr));
    const char* names[]=TH155_AUDIT_CHILD_FIELDS;
    for(unsigned i=0;names[i];++i){const auto value=instance?data_slot(instance,names[i]):nullptr;
        std::fprintf(stderr," %08x:%08x",value?unsigned(sq_type(*value)):0x01000001,value?unsigned(_rawval(*value)):0);
    }std::fputc('\n',stderr);
    unsigned present=0,motion=0,take=0,key=0,pose[4]={};
    if(instance){const auto handle=static_cast<NativeActorVM::Handle*>(instance->_userpointer);
        if(handle && handle->instance && handle->instance->animation){const auto& a=*handle->instance;present=1;motion=a.animation->motion;take=a.animation->take;key=a.animation->key;
            const float values[]={a.x,a.y,a.vx,a.vy};std::memcpy(pose,values,sizeof(pose));}}
    std::fprintf(stderr,"AUDIT_CHILD_POSE %d %u %u %u %u %u %u %08x %08x %08x %08x\n",count,side,role,present,motion,take,key,pose[0],pose[1],pose[2],pose[3]);
    if(instance)for(unsigned i=0;names[i];++i){const auto value=data_slot(instance,names[i]);if(!value || (sq_type(*value)!=OT_INTEGER && sq_type(*value)!=OT_BOOL && sq_type(*value)!=OT_FLOAT && sq_type(*value)!=OT_NULL))std::fprintf(stderr,"AUDIT_ERROR child_field_not_primitive %s\n",names[i]);}
}
#endif
#if defined(TH155_AUDIT_GROUP_MOTION) && TH155_AUDIT_GROUP_MOTION>0
inline void group(HSQUIRRELVM v,SQInstance* owner,int count,unsigned side,unsigned role){
    if(count<TH155_AUDIT_GROUP_BEGIN || count>TH155_AUDIT_GROUP_END)return;
    NativeActorGroupVM::Stack stack(v);sq_pushroottable(v);sq_pushstring(v,"battle",-1);NativeActorGroupVM::check(v,sq_rawget(v,-2));
    sq_pushstring(v,"group_player",-1);NativeActorGroupVM::check(v,sq_rawget(v,-2));
    const auto& container=NativeActorGroupVM::get(v,-1).group;unsigned index=0;
    for(const auto pointer:container.cached()){
        const auto& actor=static_cast<const NativeActorVM::Instance&>(*pointer);
        if(!actor.animation || actor.animation->motion!=TH155_AUDIT_GROUP_MOTION)continue;
        const auto script=_instance(actor.script);const auto slot=data_slot(script,"owner");
        if(!slot)continue;const auto& parent=_realval(*slot);
        if(sq_type(parent)!=OT_INSTANCE || _instance(parent)!=owner)continue;
        unsigned pose[4];const float raw[]={actor.x,actor.y,actor.vx,actor.vy};std::memcpy(pose,raw,sizeof(pose));
        std::fprintf(stderr,"AUDIT_GROUP %d %u %u %u %d %d %d %08x %08x %08x %08x",count,side,role,index++,actor.animation->motion,actor.animation->take,actor.animation->key,pose[0],pose[1],pose[2],pose[3]);
        for(const char* name:{"count","hitCount","cancelCount","flag2"}){
            const auto value=data_slot(script,name);unsigned type=value?unsigned(sq_type(*value)):0,bits=value?unsigned(_rawval(*value)):0;
            if(!ScriptStateAudit::primitive(type)){type=0xffffffff;bits=0;}else if(type==0x01000001)bits=0;
            std::fprintf(stderr," %08x:%08x",type,bits);
        }std::fputc('\n',stderr);
    }
    std::fprintf(stderr,"AUDIT_GROUP_SIZE %d %u %u %u\n",count,side,role,index);
}
#endif
inline SQInteger capture(HSQUIRRELVM v){
    HSQOBJECT raw;sq_getstackobj(v,2,&raw);if(sq_type(raw)!=OT_INSTANCE)return sq_throwerror(v,"audit expects an instance");
    SQInteger count,side,role;sq_getinteger(v,3,&count);sq_getinteger(v,4,&side);sq_getinteger(v,5,&role);
    auto instance=_instance(raw);auto cls=instance->_class;auto found=schemas().find(cls);
#ifdef TH155_AUDIT_VALUE_ARRAYS
      value_arrays(instance,int(count),unsigned(side),unsigned(role));
#endif
#if defined(TH155_AUDIT_GROUP_MOTION) && TH155_AUDIT_GROUP_MOTION>0
    group(v,instance,int(count),unsigned(side),unsigned(role));
#endif
#if defined(TH155_AUDIT_ARRAY_WATCH) && TH155_AUDIT_ARRAY_WATCH
    array(v,instance,int(count),unsigned(side),unsigned(role));
#endif
#if defined(TH155_AUDIT_CHILD_MOTION) && TH155_AUDIT_CHILD_MOTION!=0
    child(v,instance,int(count),unsigned(side),unsigned(role));
#endif
    if(found==schemas().end()){
        std::vector<ScriptStateAudit::Field> fields;SQObjectPtr pos,key,index;SQInteger next;
        while((next=cls->_members->Next(false,pos,key,index))!=-1){
            pos=next;
            if(sq_type(key)==OT_STRING && sq_type(index)==OT_INTEGER && _member_type(index)==MEMBER_TYPE_FIELD)
                fields.push_back({std::string(_stringval(key),_string(key)->_len),unsigned(_member_idx(index))});
        }
        ScriptStateAudit::sort(fields);found=schemas().emplace(cls,std::move(fields)).first;ScriptStateAudit::print_schema(stderr,found->second);
    }
    ScriptStateAudit::Values values(stderr,int(count),unsigned(side),unsigned(role));
    for(const auto& f:found->second){const auto& value=instance->_values[f.index];values.field(f.name,unsigned(sq_type(value)),unsigned(_rawval(value)));}
    values.print(stderr,int(count),unsigned(side),unsigned(role),found->second);return 0;
}
inline void register_api(HSQUIRRELVM v){
    sq_pushroottable(v);sq_pushstring(v,"NativeScriptStateAudit",-1);sq_newtable(v);
    sq_pushstring(v,"Capture",-1);sq_newclosure(v,capture,0);sq_setparamscheck(v,5,".xiii");sq_newslot(v,-3,SQFalse);
    sq_newslot(v,-3,SQFalse);sq_pop(v,1);
}
}
#endif
