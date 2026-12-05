// Actor2DManager49e140 keeps native group ownership independently of the
// group's script instance. PAT loading supplies the future actor controllers.
#ifndef TH155_NATIVE_ACTOR_MANAGER_VM_H
#define TH155_NATIVE_ACTOR_MANAGER_VM_H
#include "native_actor_group_vm.h"
#include "native_actor_pattern.h"
#include "native_actor_timeline.h"
#include "native_actor_vm.h"
#include "native_actor_images.h"
namespace NativeActorManagerVM {
static char tag;
using Manager=NativeActorVM::Factory;
struct Handle{std::shared_ptr<Manager> factory=std::make_shared<Manager>();};
inline std::shared_ptr<Manager>& shared(HSQUIRRELVM v,SQInteger at=1){SQUserPointer p;
    if(SQ_FAILED(sq_getinstanceup(v,at,&p,&tag))||!p)throw std::runtime_error("expected Actor2DManager instance");return static_cast<Handle*>(p)->factory;}
inline Manager& get(HSQUIRRELVM v,SQInteger at=1){return *shared(v,at);}
inline SQInteger destroy(SQUserPointer p,SQInteger){delete static_cast<Handle*>(p);return 0;}
inline SQInteger construct(HSQUIRRELVM v){sq_setinstanceup(v,1,new Handle());sq_setreleasehook(v,1,destroy);return 0;}
inline SQInteger set_group(HSQUIRRELVM v){auto& m=get(v);if(sq_gettype(v,2)==OT_INSTANCE)m.group=NativeActorGroupVM::shared(v,2);else m.group.reset();return 0;}
inline SQInteger create_actor(HSQUIRRELVM v){return NativeActorVM::create(v,shared(v));}
inline SQInteger create_dynamic_actor(HSQUIRRELVM v){return NativeActorVM::create(v,shared(v),true);}
inline SQInteger create_stencil_actor(HSQUIRRELVM v){return NativeActorVM::create(v,shared(v),false,true);}
inline SQInteger get_animation_set(HSQUIRRELVM v){NativeAnimationSetVM::push(v,get(v).bank);return 1;}
inline SQInteger global_animation(HSQUIRRELVM v){SQInteger index;NativeActorGroupVM::check(v,sq_getinteger(v,2,&index));
    auto controller=get(v).global_animations.at(size_t(index));if(controller)NativeAnimationControllerVM::push(v,controller);else sq_pushnull(v);return 1;
}
inline SQInteger update(HSQUIRRELVM v){for(auto& c:get(v).global_animations)if(c)NativeAnimationControllerVM::advance(*c);return 0;}
inline SQInteger load_animation(HSQUIRRELVM v){
    const SQChar* path;sq_getstring(v,2,&path);const std::string pattern_path=path;
    std::vector<unsigned char> palette;if(sq_gettype(v,3)!=OT_NULL){NativeActorGroupVM::check(v,sq_getstring(v,3,&path));palette=th155::actor_file(path);}
    auto& m=get(v);NativeAnimationSetVM::load_bank(*m.bank,pattern_path.c_str(),palette);
    auto& registered=NativeAnimationControllerVM::instances();
    registered.erase(std::remove_if(registered.begin(),registered.end(),[](const std::weak_ptr<NativeAnimationControllerVM::Instance>& c){return c.expired();}),registered.end());
    //49ec31 resizes without clearing existing slots;49ec64 skips disabled
    //entries. Appending Shion's PAT must retain Jyoon's controllers0/1.
    m.global_animations.resize(m.bank->pattern->global_motions.size());
    for(unsigned i=0;i<m.global_animations.size();++i){const int motion=m.bank->pattern->global_motions[i];if(motion==-1)continue;
        auto c=std::make_shared<NativeAnimationControllerVM::Instance>(++NativeAnimationControllerVM::next_id(),false);
        NativeAnimationControllerVM::initialize(*c,m.bank);
        if(!c->timeline->set_motion(unsigned(motion),0)){m.global_animations[i].reset();continue;}
        m.global_animations[i]=c;NativeAnimationControllerVM::instances().push_back(c);
    }
    sq_pushbool(v,SQTrue);return 1;
}
inline SQInteger snapshot(HSQUIRRELVM v){auto& m=get(v,2);sq_newtable(v);using NativeWorldVM::integer;
    integer(v,"has_group",bool(m.group));integer(v,"group_size",m.group?m.group->group.size():0);integer(v,"has_world",m.group&&m.group->group.world);
    const auto& bank=*m.bank;
    integer(v,"has_camera",m.group&&m.group->group.camera);integer(v,"has_pattern",bool(bank.pattern));integer(v,"palette_bytes",int(bank.palette.size()));
    integer(v,"has_image_bank",bool(bank.images));integer(v,"decoded_image_sources",bank.images?bank.images->source_count():0);
    unsigned timing_takes=0,timing_keys=0;if(bank.timeline)for(const auto& motion:bank.timeline->motions)for(const auto& take:motion.second){++timing_takes;timing_keys+=unsigned(take.ends.size());}
    integer(v,"has_timeline",bool(bank.timeline));integer(v,"timeline_takes",timing_takes);integer(v,"timeline_keys",timing_keys);
    std::uint32_t palette_digest=2166136261u;for(auto b:bank.palette){palette_digest^=b;palette_digest*=16777619u;}integer(v,"palette_digest",palette_digest);
    if(bank.pattern){auto s=bank.pattern->summarize();integer(v,"motions",s.motions);integer(v,"takes",s.takes);integer(v,"keys",s.keys);integer(v,"boxes",s.boxes);integer(v,"points",s.points);integer(v,"metadata_digest",s.digest);integer(v,"raw_bytes",int(bank.pattern->raw.size()));
        unsigned textures=0,layers=0,records=0;for(const auto& textures_bank:bank.pattern->texture_banks)textures+=unsigned(textures_bank.textures.size());
        for(const auto& motion:bank.pattern->motions)for(const auto& take:motion.second)for(const auto& layer:take.layers){++layers;records+=unsigned(layer.keys.size());}
        integer(v,"texture_banks",int(bank.pattern->texture_banks.size()));integer(v,"textures",textures);integer(v,"graphics_layers",layers);integer(v,"graphics_key_records",records);
    }
    return 1;
}
inline void register_api(HSQUIRRELVM v){using NativeWorldVM::method;using NativeWorldVM::invoke;
    sq_pushstring(v,"NativeActorManagerHost",-1);sq_newtable(v);sq_pushstring(v,"Actor2DManager",-1);sq_newclass(v,SQFalse);sq_settypetag(v,-1,&tag);
    method(v,"constructor",invoke<construct>,1,".");method(v,"SetGroup",invoke<set_group>,2,"..");method(v,"LoadAnimationData",invoke<load_animation>,3,".s.");method(v,"GetAnimationSet2D",invoke<get_animation_set>,1,".");method(v,"GetGlobalAnimation",invoke<global_animation>,2,".i");method(v,"Update",invoke<update>,1,".");method(v,"CreateActor2D",invoke<create_actor>,7,".ynnn..");method(v,"CreateActor2DDynamic",invoke<create_dynamic_actor>,7,".ynnn..");method(v,"CreateActor2DStencil",invoke<create_stencil_actor>,7,".ynnn..");sq_newslot(v,-3,SQFalse);
    method(v,"Snapshot",invoke<snapshot>,2,".x");sq_newslot(v,-3,SQFalse);
}
}
#endif
