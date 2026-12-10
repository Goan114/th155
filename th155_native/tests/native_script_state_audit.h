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
#pragma pop_macro("Yield")
namespace NativeScriptStateAudit {
static_assert(_MSC_FULL_VER==190024210 && sizeof(void*)==4,"pinned compiler and x86 required");
inline std::map<SQClass*,std::vector<ScriptStateAudit::Field>>& schemas(){static std::map<SQClass*,std::vector<ScriptStateAudit::Field>> value;return value;}
#if defined(TH155_AUDIT_CHILD_MOTION) && TH155_AUDIT_CHILD_MOTION>0
inline const SQObjectPtr* data_slot(SQInstance* instance,const char* name){
    SQObjectPtr pos,key,index;SQInteger next;
    while((next=instance->_class->_members->Next(false,pos,key,index))!=-1){pos=next;
        if(sq_type(key)==OT_STRING && !std::strcmp(_stringval(key),name) && sq_type(index)==OT_INTEGER && _member_type(index)==MEMBER_TYPE_FIELD)return &instance->_values[_member_idx(index)];
    }return nullptr;
}
inline void child(HSQUIRRELVM v,SQInstance* owner,int count,unsigned side,unsigned role){
    auto& native=NativeActorVM::get(v,2);const bool eligible=native.animation && native.animation->motion==TH155_AUDIT_CHILD_MOTION;
    const auto parent=eligible?data_slot(owner,TH155_AUDIT_CHILD_MEMBER):nullptr;
    SQObject object;object._type=OT_NULL;if(parent)object=_realval(*parent);
    const auto instance=sq_type(object)==OT_INSTANCE?_instance(object):nullptr;
    std::fprintf(stderr,"AUDIT_CHILD %d %u %u %u %u",count,side,role,unsigned(eligible),unsigned(instance!=nullptr));
    const char* names[]=TH155_AUDIT_CHILD_FIELDS;
    for(unsigned i=0;names[i];++i){const auto value=instance?data_slot(instance,names[i]):nullptr;
        std::fprintf(stderr," %08x:%08x",value?unsigned(sq_type(*value)):0x01000001,value?unsigned(_rawval(*value)):0);
    }std::fputc('\n',stderr);
    if(instance)for(unsigned i=0;names[i];++i){const auto value=data_slot(instance,names[i]);if(!value || (sq_type(*value)!=OT_INTEGER && sq_type(*value)!=OT_BOOL && sq_type(*value)!=OT_FLOAT && sq_type(*value)!=OT_NULL))std::fprintf(stderr,"AUDIT_ERROR child_field_not_primitive %s\n",names[i]);}
}
#endif
inline SQInteger capture(HSQUIRRELVM v){
    HSQOBJECT raw;sq_getstackobj(v,2,&raw);if(sq_type(raw)!=OT_INSTANCE)return sq_throwerror(v,"audit expects an instance");
    SQInteger count,side,role;sq_getinteger(v,3,&count);sq_getinteger(v,4,&side);sq_getinteger(v,5,&role);
    auto instance=_instance(raw);auto cls=instance->_class;auto found=schemas().find(cls);
#if defined(TH155_AUDIT_CHILD_MOTION) && TH155_AUDIT_CHILD_MOTION>0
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
