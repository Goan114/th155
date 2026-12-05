// Actor2DManager+10 is a persistent animation bank. Retail49f460 creates
// a non-owning script wrapper for that bank;loading changes its contents.
#ifndef TH155_NATIVE_ANIMATION_SET_VM_H
#define TH155_NATIVE_ANIMATION_SET_VM_H
#include "native_actor_group_vm.h"
#include "native_actor_timeline.h"
#include "native_actor_images.h"
namespace NativeAnimationSetVM {
struct Bank {
    std::shared_ptr<th155::ActorPattern> pattern;
    std::shared_ptr<th155::NativeActorTimelineBank> timeline;
    std::vector<unsigned char> palette;
    std::shared_ptr<th155::NativeActorImages> images;
};
static char tag;
struct Handle {std::weak_ptr<Bank> bank;std::shared_ptr<Bank> owned;};
inline std::shared_ptr<Bank> shared(HSQUIRRELVM v,SQInteger at){SQUserPointer p;
    if(SQ_FAILED(sq_getinstanceup(v,at,&p,&tag))||!p)throw std::runtime_error("expected native AnimationSet2D");
    auto result=static_cast<Handle*>(p)->bank.lock();if(!result)throw std::runtime_error("AnimationSet2D owner is no longer available");return result;
}
inline SQInteger destroy(SQUserPointer p,SQInteger){delete static_cast<Handle*>(p);return 0;}
inline SQInteger construct(HSQUIRRELVM v){auto h=new Handle();h->owned=std::make_shared<Bank>();h->bank=h->owned;sq_setinstanceup(v,1,h);sq_setreleasehook(v,1,destroy);return 0;}
inline void load_bank(Bank& bank,const char* path,const std::vector<unsigned char>& palette){
    auto pattern=std::make_shared<th155::ActorPattern>(path);auto timeline=std::make_shared<th155::NativeActorTimelineBank>(pattern,bank.timeline.get());std::shared_ptr<th155::NativeActorImages> images;
    if(FILE* source=::fopen((std::string(path)+".textures").c_str(),"rb")){std::fclose(source);images=std::make_shared<th155::NativeActorImages>(pattern,palette,path);}
    if(images)images->inherit(bank.images);
    else images=bank.images;
    bank.pattern=std::move(pattern);bank.timeline=std::move(timeline);bank.palette=palette;bank.images=std::move(images);
}
inline SQInteger load(HSQUIRRELVM v){const SQChar* path;sq_getstring(v,2,&path);std::vector<unsigned char> palette;
    if(sq_gettype(v,3)!=OT_NULL){const SQChar* file;NativeActorGroupVM::check(v,sq_getstring(v,3,&file));palette=th155::actor_file(file);}
    load_bank(*shared(v,1),path,palette);sq_pushbool(v,SQTrue);return 1;
}
inline void push(HSQUIRRELVM v,const std::shared_ptr<Bank>& bank){
    sq_pushroottable(v);sq_pushstring(v,"NativeAnimationSetHost",-1);NativeActorGroupVM::check(v,sq_get(v,-2));
    sq_pushstring(v,"AnimationSet2D",-1);NativeActorGroupVM::check(v,sq_get(v,-2));NativeActorGroupVM::check(v,sq_createinstance(v,-1));
    auto handle=new Handle();handle->bank=bank;sq_setinstanceup(v,-1,handle);sq_setreleasehook(v,-1,destroy);
    sq_remove(v,-2);sq_remove(v,-2);sq_remove(v,-2);
}
inline SQInteger same(HSQUIRRELVM v){sq_pushbool(v,shared(v,2)==shared(v,3));return 1;}
inline SQInteger is_set(HSQUIRRELVM v){SQUserPointer value=nullptr;sq_pushbool(v,sq_gettype(v,2)==OT_INSTANCE && SQ_SUCCEEDED(sq_gettypetag(v,2,&value)) && value==&tag);return 1;}
inline SQInteger snapshot(HSQUIRRELVM v){auto bank=shared(v,2);sq_newtable(v);using NativeWorldVM::integer;
    integer(v,"has_pattern",bool(bank->pattern));integer(v,"has_timeline",bool(bank->timeline));integer(v,"has_image_bank",bool(bank->images));integer(v,"palette_bytes",int(bank->palette.size()));
    std::uint32_t digest=2166136261u;for(auto b:bank->palette){digest^=b;digest*=16777619u;}integer(v,"palette_digest",digest);
    if(bank->pattern){auto s=bank->pattern->summarize();integer(v,"motions",s.motions);integer(v,"takes",s.takes);integer(v,"keys",s.keys);integer(v,"metadata_digest",s.digest);integer(v,"raw_bytes",int(bank->pattern->raw.size()));}
    return 1;
}
inline void register_api(HSQUIRRELVM v){using NativeWorldVM::method;using NativeWorldVM::invoke;
    sq_pushstring(v,"NativeAnimationSetHost",-1);sq_newtable(v);sq_pushstring(v,"AnimationSet2D",-1);sq_newclass(v,SQFalse);sq_settypetag(v,-1,&tag);
    method(v,"constructor",invoke<construct>,1,".");method(v,"Load",invoke<load>,3,".s.");sq_newslot(v,-3,SQFalse);
    method(v,"Snapshot",invoke<snapshot>,2,".x");method(v,"SameBank",invoke<same>,3,".xx");method(v,"IsSet",invoke<is_set>,2,"..");sq_newslot(v,-3,SQFalse);
}
}
#endif
