#include "native_fade_vm.h"
#include <cstring>
#include <stdexcept>
#include "../reference/SQUIRREL3/squirrel/sqpcheader.h"
#include "../reference/SQUIRREL3/squirrel/sqtable.h"
#include "../reference/SQUIRREL3/squirrel/sqclass.h"

namespace NativeFadeVM {
namespace {
char tag;
struct Rectangle {
    // Retail Rectangle4609e0: white/opaque/visible,zero local endpoints.
    State state={1.f,1.f,1.f,1.f,true};
    float x0=0,y0=0,x1=0,y1=0;
};
void check(SQRESULT result){if(SQ_FAILED(result))throw std::runtime_error("native fade Rectangle VM operation");}
struct Stack {
    HSQUIRRELVM vm;SQInteger top;
    explicit Stack(HSQUIRRELVM v):vm(v),top(sq_gettop(v)){}
    ~Stack(){sq_settop(vm,top);}
};
Rectangle& get(HSQUIRRELVM vm){
    SQUserPointer pointer=nullptr;
    check(sq_getinstanceup(vm,1,&pointer,&tag));
    if(!pointer)throw std::runtime_error("uninitialized native fade Rectangle");
    return *static_cast<Rectangle*>(pointer);
}
SQInteger destroy(SQUserPointer pointer,SQInteger){delete static_cast<Rectangle*>(pointer);return 0;}
SQInteger construct(HSQUIRRELVM vm){
    SQUserPointer previous=nullptr;check(sq_getinstanceup(vm,1,&previous,&tag));
    if(previous)return sq_throwerror(vm,"native fade Rectangle already initialized");
    Rectangle* rectangle=new Rectangle();
    if(SQ_FAILED(sq_setinstanceup(vm,1,rectangle))){delete rectangle;return sq_throwerror(vm,"native fade Rectangle instance binding");}
    sq_setreleasehook(vm,1,destroy);return 0;
}
float* numeric(Rectangle& rectangle,const char* name){
    if(!std::strcmp(name,"alpha"))return &rectangle.state.alpha;
    if(!std::strcmp(name,"red"))return &rectangle.state.red;
    if(!std::strcmp(name,"green"))return &rectangle.state.green;
    if(!std::strcmp(name,"blue"))return &rectangle.state.blue;
    if(!std::strcmp(name,"x0"))return &rectangle.x0;
    if(!std::strcmp(name,"y0"))return &rectangle.y0;
    if(!std::strcmp(name,"x1"))return &rectangle.x1;
    if(!std::strcmp(name,"y1"))return &rectangle.y1;
    return nullptr;
}
SQInteger missing(HSQUIRRELVM vm){sq_pushnull(vm);return sq_throwobject(vm);}
SQFloat number(HSQUIRRELVM vm,SQInteger index){
    // Retail448500 accepts BOOL,INTEGER,FLOAT;BOOL becomes numeric0/1.
    if(sq_gettype(vm,index)==OT_BOOL){SQBool value;check(sq_getbool(vm,index,&value));return value?1.f:0.f;}
    SQFloat value;check(sq_getfloat(vm,index,&value));return value;
}
SQInteger read(HSQUIRRELVM vm){
    const SQChar* name;check(sq_getstring(vm,2,&name));auto& rectangle=get(vm);
    if(!std::strcmp(name,"visible")){sq_pushbool(vm,rectangle.state.visible?SQTrue:SQFalse);return 1;}
    if(float* value=numeric(rectangle,name)){sq_pushfloat(vm,*value);return 1;}
    return missing(vm);
}
SQInteger write(HSQUIRRELVM vm){
    const SQChar* name;check(sq_getstring(vm,2,&name));auto& rectangle=get(vm);
    if(!std::strcmp(name,"visible")){SQBool value;sq_tobool(vm,3,&value);rectangle.state.visible=value!=SQFalse;return 0;}
    if(float* value=numeric(rectangle,name)){*value=number(vm,3);return 0;}
    return missing(vm);
}
SQInteger set_color(HSQUIRRELVM vm){
    SQFloat values[4];for(unsigned i=0;i<4;++i)values[i]=number(vm,i+2);
    auto& state=get(vm).state;state.alpha=values[0];state.red=values[1];state.green=values[2];state.blue=values[3];return 0;
}
SQInteger set_position(HSQUIRRELVM vm){
    SQFloat values[4];for(unsigned i=0;i<4;++i)values[i]=number(vm,i+2);
    auto& rectangle=get(vm);rectangle.x0=values[0];rectangle.y0=values[1];rectangle.x1=values[2];rectangle.y1=values[3];return 0;
}
template<SQFUNCTION Function>SQInteger invoke(HSQUIRRELVM vm){try{return Function(vm);}catch(const std::exception& error){return sq_throwerror(vm,error.what());}}
void method(HSQUIRRELVM vm,const char* name,SQFUNCTION function,SQInteger count,const char* types){
    sq_pushstring(vm,name,-1);sq_newclosure(vm,function,0);check(sq_setparamscheck(vm,count,types));
    check(sq_setnativeclosurename(vm,-1,name));check(sq_newslot(vm,-3,SQFalse));
}
}
void register_api(HSQUIRRELVM vm){
    static_assert(sizeof(SQFloat)==4,"Fade Rectangle requires float32 Squirrel properties");
    Stack stack(vm);sq_pushroottable(vm);sq_pushstring(vm,"NativeFadeRectHost",-1);sq_newtable(vm);
    sq_pushstring(vm,"Rectangle",-1);check(sq_newclass(vm,SQFalse));check(sq_settypetag(vm,-1,&tag));
    method(vm,"constructor",invoke<construct>,1,".");method(vm,"_get",invoke<read>,2,".s");method(vm,"_set",invoke<write>,3,".s.");
    // Retail's float argument reader also accepts BOOL; validate in number().
    method(vm,"SetColor",invoke<set_color>,5,".....");method(vm,"SetPosition",invoke<set_position>,5,".....");
    check(sq_newslot(vm,-3,SQFalse));check(sq_newslot(vm,-3,SQFalse));
}
bool snapshot(const HSQOBJECT& object,State& output){
    if(object._type!=OT_INSTANCE || !object._unVal.pInstance)return false;
    const SQInstance* instance=object._unVal.pInstance;
    const SQClass* cls=instance->_class;
    while(cls && cls->_typetag!=&tag)cls=cls->_base;
    if(!cls || !instance->_userpointer)return false;
    output=static_cast<const Rectangle*>(instance->_userpointer)->state;return true;
}
}
