// Numeric adapters for script vector hosts;ordinary native Vector3 leaf math.
#ifndef TH155_NATIVE_VECTOR_VM_H
#define TH155_NATIVE_VECTOR_VM_H
#include "native_world_vm.h"
#include "native_vector.h"
namespace NativeVectorVM {
template<bool Subtract> SQInteger binary(HSQUIRRELVM v){
    SQFloat values[6];for(unsigned i=0;i<6;++i)sq_getfloat(v,i+2,values+i);
    sq_newarray(v,0);for(unsigned i=0;i<3;++i){sq_pushfloat(v,th155::native_vector_binary(values[i],values[i+3],Subtract));sq_arrayappend(v,-2);}return 1;
}
template<bool Degrees> SQInteger angle(HSQUIRRELVM v){SQFloat x,y;sq_getfloat(v,2,&x);sq_getfloat(v,3,&y);sq_pushfloat(v,th155::native_vector_angle(x,y,Degrees));return 1;}
template<bool Degrees> SQInteger rotate(HSQUIRRELVM v){SQFloat x,y,a;sq_getfloat(v,2,&x);sq_getfloat(v,3,&y);sq_getfloat(v,4,&a);th155::native_vector_rotate(x,y,a,Degrees);sq_newarray(v,0);sq_pushfloat(v,x);sq_arrayappend(v,-2);sq_pushfloat(v,y);sq_arrayappend(v,-2);return 1;}
template<bool Normalize> SQInteger mutate(HSQUIRRELVM v){
    SQFloat x,y,z;sq_getfloat(v,2,&x);sq_getfloat(v,3,&y);sq_getfloat(v,4,&z);
    if(Normalize)th155::native_vector_normalize(x,y,z);
    else {SQFloat scale;sq_getfloat(v,5,&scale);th155::native_vector_multiply(x,y,z,scale);}
    sq_newarray(v,0);for(float value:{x,y,z}){sq_pushfloat(v,value);sq_arrayappend(v,-2);}return 1;
}
inline void register_api(HSQUIRRELVM v){using NativeWorldVM::method;using NativeWorldVM::invoke;
    sq_pushstring(v,"NativeVectorHost",-1);sq_newtable(v);
    method(v,"Add",invoke<binary<false>>,7,".nnnnnn");method(v,"Subtract",invoke<binary<true>>,7,".nnnnnn");
    method(v,"Radian",invoke<angle<false>>,3,".nn");method(v,"Degree",invoke<angle<true>>,3,".nn");
    method(v,"RotateRadian",invoke<rotate<false>>,4,".nnn");method(v,"RotateDegree",invoke<rotate<true>>,4,".nnn");
    method(v,"Multiply",invoke<mutate<false>>,5,".nnnn");method(v,"Normalize",invoke<mutate<true>>,4,".nnn");sq_newslot(v,-3,SQFalse);
}
}
#endif
