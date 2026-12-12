#ifndef TH155_NATIVE_STAGE_VM_H
#define TH155_NATIVE_STAGE_VM_H
#include <squirrel.h>
#include "native_stage_material.h"
#include "native_font_transform.h"
#include "native_stage_take_vm.h"
#include <vector>
#include <algorithm>
namespace NativeStageVM {
inline SQInteger material_key(HSQUIRRELVM vm){const SQChar* name;sq_getstring(vm,2,&name);sq_pushinteger(vm,SQInteger(th155::native_stage_material_key(name)));return 1;}
inline void floats(HSQUIRRELVM vm,SQInteger at,float* data,unsigned count){for(unsigned i=0;i<count;++i){sq_pushinteger(vm,i);sq_get(vm,at);sq_getfloat(vm,-1,data+i);sq_pop(vm,1);}}
// Visual packages use name order for stable material and pose indices.
// A controller without an explicit sort visits its model in node order.
inline SQInteger mesh_node_order(HSQUIRRELVM vm){try{
    SQInteger id;sq_getinteger(vm,2,&id);auto context=NativeStageTakeVM::cache(vm);
    if(context->models.empty())context->models=th155::native_stage_model_load("stage-model-bindings.bin");
    const auto& meshes=context->models.at(unsigned(id)).meshes;
    auto earlier=[](const th155::NativeStageModel::Mesh& a,const th155::NativeStageModel::Mesh& b){return a.node<b.node;};
    if(std::is_sorted(meshes.begin(),meshes.end(),earlier)){sq_pushnull(vm);return 1;}
    std::vector<unsigned> order;
    for(unsigned i=0;i<meshes.size();++i)order.push_back(i);
    std::sort(order.begin(),order.end(),[&](unsigned a,unsigned b){return earlier(meshes[a],meshes[b]);});
    sq_newarray(vm,0);for(auto i:order){sq_pushinteger(vm,i);sq_arrayappend(vm,-2);}return 1;
}catch(const std::exception& e){return sq_throwerror(vm,e.what());}}
template<bool Named> inline SQInteger mesh_order(HSQUIRRELVM vm){try{
    SQInteger id;sq_getinteger(vm,2,&id);auto context=NativeStageTakeVM::cache(vm);
    if(context->models.empty())context->models=th155::native_stage_model_load("stage-model-bindings.bin");
    const auto& model=context->models.at(unsigned(id));float world[16],sort[16];floats(vm,4,world,16);floats(vm,5,sort,16);
    std::vector<std::array<float,3>> centers;for(unsigned i=0;i<model.meshes.size();++i){sq_pushinteger(vm,i);sq_get(vm,3);std::array<float,3> center;floats(vm,sq_gettop(vm),center.data(),3);sq_pop(vm,1);centers.push_back(center);}
    auto order=th155::native_stage_matrix_name_order(model,centers,world,sort,Named);sq_newarray(vm,0);for(auto mesh:order){sq_pushinteger(vm,mesh);sq_arrayappend(vm,-2);}return 1;
}catch(const std::exception& e){return sq_throwerror(vm,e.what());}}
inline void register_api(HSQUIRRELVM vm){
    sq_pushstring(vm,"NativeStageHost",-1);sq_newtable(vm);
    sq_pushstring(vm,"MaterialKey",-1);sq_newclosure(vm,material_key,0);sq_setparamscheck(vm,2,".s");sq_newslot(vm,-3,SQFalse);
    sq_pushstring(vm,"MeshOrder",-1);sq_newclosure(vm,mesh_order<false>,0);sq_setparamscheck(vm,5,".iaaa");sq_newslot(vm,-3,SQFalse);
    NativeStageTakeVM::register_api(vm);
    sq_pushstring(vm,"MeshNodeOrder",-1);sq_newclosure(vm,mesh_node_order,0);sq_setparamscheck(vm,2,".i");sq_newslot(vm,-3,SQFalse);
    sq_pushstring(vm,"MeshOrderNamed",-1);sq_newclosure(vm,mesh_order<true>,0);sq_setparamscheck(vm,5,".iaaa");sq_newslot(vm,-3,SQFalse);
    sq_newslot(vm,-3,SQFalse);
}
}
#endif
