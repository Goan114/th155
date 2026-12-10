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
inline SQInteger capture(HSQUIRRELVM v){
    HSQOBJECT raw;sq_getstackobj(v,2,&raw);if(sq_type(raw)!=OT_INSTANCE)return sq_throwerror(v,"audit expects an instance");
    SQInteger count,side,role;sq_getinteger(v,3,&count);sq_getinteger(v,4,&side);sq_getinteger(v,5,&role);
    auto instance=_instance(raw);auto cls=instance->_class;auto found=schemas().find(cls);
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
