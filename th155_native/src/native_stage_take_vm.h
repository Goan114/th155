#ifndef TH155_NATIVE_STAGE_TAKE_VM_H
#define TH155_NATIVE_STAGE_TAKE_VM_H
#include <squirrel.h>
#include <memory>
#include "native_stage_model.h"
namespace NativeStageTakeVM {
struct Cache {
    std::map<unsigned,th155::NativeStageModel> models;
    std::map<std::string,std::shared_ptr<th155::NativeTakeResource>> resources;
    unsigned live=0;
};
using CacheHandle=std::shared_ptr<Cache>;
struct State {
    CacheHandle cache;std::shared_ptr<th155::NativeTakeResource> resource;
    th155::NativeStageTakeBinding binding;
    unsigned take,time=0,updates=0;float frame=0;
    std::vector<th155::NativeTakePose> pose;
    std::vector<std::pair<unsigned,std::array<float,16>>> matrices;
    State(CacheHandle c,std::shared_ptr<th155::NativeTakeResource> r,unsigned model,unsigned selected):cache(c),resource(r),binding(c->models.at(model),*r),take(selected){
        if(selected>=r->takes.size())throw std::runtime_error("Stage TAK take index is outside prepared resource");
        // Every skinned mesh used by the5 original stage TAKs is rigidly bound
        // to one bone. Validate once at creation,not on each update or draw.
        for(const auto& mesh:binding.model->meshes)if(!mesh.bones.empty() && (mesh.bones.size()!=1 || !std::all_of(mesh.weights.begin(),mesh.weights.end(),[](unsigned char b){return b==0;})))
            throw std::runtime_error("Stage TAK contains an unconnected weighted skin");
        ++cache->live;
    }
    ~State(){--cache->live;}
    void advance(int speed,const float* world){
        time=th155::native_take_advance(time,speed,resource->takes[take].duration);frame=frame+float(speed)*.01f;++updates;
        th155::native_take_pose(*resource,take,time,pose);matrices.clear();std::vector<std::array<float,16>> palette;
        for(unsigned mesh=0;mesh<binding.model->meshes.size();++mesh)if(!binding.model->meshes[mesh].bones.empty()){
            binding.palette(mesh,pose,world,palette);matrices.push_back({mesh,palette[0]});
        }
    }
};
using Handle=std::shared_ptr<State>;
static char cacheTag,stateTag;
template<class T>inline T& get(HSQUIRRELVM vm,SQInteger at,void* expected){
    SQUserPointer value,tag;
    if(SQ_FAILED(sq_getuserdata(vm,at,&value,&tag)) || tag!=expected)throw std::runtime_error("Incorrect native stage TAK handle");
    return *static_cast<T*>(value);
}
template<class T>inline SQInteger release(SQUserPointer value,SQInteger){static_cast<T*>(value)->~T();return 0;}
inline CacheHandle cache(HSQUIRRELVM vm){sq_pushstring(vm,"_take_cache",-1);sq_get(vm,1);auto value=get<CacheHandle>(vm,-1,&cacheTag);sq_pop(vm,1);return value;}
inline SQInteger create(HSQUIRRELVM vm){try{
    SQInteger model,take;const SQChar* file;sq_getinteger(vm,2,&model);sq_getstring(vm,3,&file);sq_getinteger(vm,4,&take);auto context=cache(vm);
    if(context->models.empty())context->models=th155::native_stage_model_load("stage-model-bindings.bin");
    auto& resource=context->resources[file];if(!resource)resource=std::make_shared<th155::NativeTakeResource>(th155::native_take_load(file));
    auto state=std::make_shared<State>(context,resource,unsigned(model),unsigned(take));
    new(sq_newuserdata(vm,sizeof(Handle)))Handle(std::move(state));sq_settypetag(vm,-1,&stateTag);sq_setreleasehook(vm,-1,release<Handle>);return 1;
}catch(const std::exception& e){return sq_throwerror(vm,e.what());}}
inline SQInteger advance(HSQUIRRELVM vm){try{
    auto& state=*get<Handle>(vm,2,&stateTag);SQInteger speed;sq_getinteger(vm,3,&speed);float matrix[16];
    for(unsigned i=0;i<16;++i){sq_pushinteger(vm,i);sq_get(vm,4);sq_getfloat(vm,-1,matrix+i);sq_pop(vm,1);}state.advance(int(speed),matrix);return 0;
}catch(const std::exception& e){return sq_throwerror(vm,e.what());}}
inline SQInteger matrices(HSQUIRRELVM vm){try{
    const auto& state=*get<Handle>(vm,2,&stateTag);sq_newarray(vm,0);
    for(const auto& row:state.matrices){sq_newarray(vm,0);sq_pushinteger(vm,row.first);sq_arrayappend(vm,-2);for(float value:row.second){sq_pushfloat(vm,value);sq_arrayappend(vm,-2);}sq_arrayappend(vm,-2);}return 1;
}catch(const std::exception& e){return sq_throwerror(vm,e.what());}}
inline SQInteger info(HSQUIRRELVM vm){try{
    const auto& state=*get<Handle>(vm,2,&stateTag);sq_newarray(vm,0);
    for(auto value:{state.time,state.updates,unsigned(state.matrices.size()),state.resource->takes[state.take].duration}){sq_pushinteger(vm,value);sq_arrayappend(vm,-2);}sq_pushfloat(vm,state.frame);sq_arrayappend(vm,-2);return 1;
}catch(const std::exception& e){return sq_throwerror(vm,e.what());}}
inline SQInteger stats(HSQUIRRELVM vm){auto context=cache(vm);sq_newarray(vm,0);for(auto value:{context->live,unsigned(context->resources.size()),unsigned(context->models.size())}){sq_pushinteger(vm,value);sq_arrayappend(vm,-2);}return 1;}
inline void register_api(HSQUIRRELVM vm){
    sq_pushstring(vm,"_take_cache",-1);new(sq_newuserdata(vm,sizeof(CacheHandle)))CacheHandle(std::make_shared<Cache>());sq_settypetag(vm,-1,&cacheTag);sq_setreleasehook(vm,-1,release<CacheHandle>);sq_newslot(vm,-3,SQFalse);
    struct Function{const char* name;SQFUNCTION function;unsigned count;const char* types;};
    for(const auto& f:{Function{"CreateTake",create,4,".isi"},Function{"AdvanceTake",advance,4,".uia"},Function{"TakeMatrices",matrices,2,".u"},Function{"TakeInfo",info,2,".u"},Function{"TakeStats",stats,1,"."}}){
        sq_pushstring(vm,f.name,-1);sq_newclosure(vm,f.function,0);sq_setparamscheck(vm,f.count,f.types);sq_newslot(vm,-3,SQFalse);
    }
}
}
#endif
