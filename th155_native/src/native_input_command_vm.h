#ifndef TH155_NATIVE_INPUT_COMMAND_VM_H
#define TH155_NATIVE_INPUT_COMMAND_VM_H
#include "native_input_command.h"
#include "native_player_input_vm.h"
namespace NativeInputCommandVM {
static char tag;
inline std::vector<th155::NativeCommandPattern>& patterns(){static std::vector<th155::NativeCommandPattern> bank;return bank;}
inline th155::NativeInputCommand& get(HSQUIRRELVM v,SQInteger at=1){SQUserPointer p;
    if(SQ_FAILED(sq_getinstanceup(v,at,&p,&tag))||!p)throw std::runtime_error("expected initialized InputCommand");return *static_cast<th155::NativeInputCommand*>(p);}
inline SQInteger destroy(SQUserPointer p,SQInteger){delete static_cast<th155::NativeInputCommand*>(p);return 0;}
inline SQInteger construct(HSQUIRRELVM v){sq_setinstanceup(v,1,new th155::NativeInputCommand(patterns().size()));sq_setreleasehook(v,1,destroy);return 0;}
inline SQInteger register_pattern(HSQUIRRELVM v){const SQChar* text;SQInteger frames;sq_getstring(v,2,&text);sq_getinteger(v,3,&frames);
    const auto id=patterns().size();patterns().emplace_back(text,frames);sq_pushinteger(v,SQInteger(id));return 1;}
inline SQInteger set_device(HSQUIRRELVM v){if(NativePlayerInputVM::is_device(v,2))get(v).device=NativePlayerInputVM::handle(v,2).input;return 0;}
inline SQInteger update(HSQUIRRELVM v){SQInteger direction;sq_getinteger(v,2,&direction);get(v).update(direction,patterns());return 0;}
inline SQInteger clear(HSQUIRRELVM v){get(v).clear();return 0;}
inline SQInteger check(HSQUIRRELVM v){SQInteger id;sq_getinteger(v,2,&id);sq_pushinteger(v,get(v).check(id));return 1;}
inline SQInteger read(HSQUIRRELVM v){const SQChar* name;sq_getstring(v,2,&name);
    for(unsigned i=0;i<6;++i){char field[3]={'b',char('0'+i),0};if(!std::strcmp(name,field)){sq_pushinteger(v,get(v).pulses[i]);return 1;}}
    return NativePlayerInputVM::missing(v);}
inline SQInteger snapshot(HSQUIRRELVM v){auto& value=get(v,2);using NativeWorldVM::integer;sq_newtable(v);integer(v,"cursor",value.cursor);integer(v,"has_device",bool(value.device));
    sq_pushstring(v,"history",-1);sq_newarray(v,0);for(unsigned i=0;i<120;++i){sq_pushinteger(v,value.history[value.cursor+i]);sq_arrayappend(v,-2);}sq_newslot(v,-3,SQFalse);
    return 1;}
inline void shutdown(HSQUIRRELVM){patterns().clear();}
inline void register_api(HSQUIRRELVM v){using NativeWorldVM::method;using NativeWorldVM::invoke;
    sq_pushstring(v,"NativeInputCommandHost",-1);sq_newtable(v);sq_pushstring(v,"InputCommand",-1);sq_newclass(v,SQFalse);sq_settypetag(v,-1,&tag);
    method(v,"constructor",invoke<construct>,1,".");method(v,"SetDevice",invoke<set_device>,2,"..");method(v,"Update",invoke<update>,2,".n");method(v,"Clear",invoke<clear>,1,".");method(v,"Check",invoke<check>,2,".i");method(v,"_get",invoke<read>,2,".s");
    sq_pushstring(v,"Register",-1);sq_newclosure(v,invoke<register_pattern>,0);sq_setparamscheck(v,3,".si");sq_newslot(v,-3,SQTrue);
    sq_newslot(v,-3,SQFalse);method(v,"Snapshot",invoke<snapshot>,2,".x");sq_newslot(v,-3,SQFalse);
}
}
#endif
