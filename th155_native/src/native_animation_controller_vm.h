// Standalone48db70/48dd20 controllers using real PAT/timing/image banks.
#ifndef TH155_NATIVE_ANIMATION_CONTROLLER_VM_H
#define TH155_NATIVE_ANIMATION_CONTROLLER_VM_H
#include "native_animation_set_vm.h"
#include "native_actor_draw.h"
#include "native_tube_geometry.h"
#include "native_actor_stencil.h"
#include "native_embedded_world.h"
#include "native_trail_history.h"
namespace NativeAnimationControllerVM {
static char tag;
struct Instance {
    unsigned id;
    bool dynamic=false,stencil=false,reset_rectangle=false;
    std::shared_ptr<th155::NativeActorStencil> mask=std::make_shared<th155::NativeActorStencil>();
    unsigned rectangle_generation=0;
    float left=0,top=0,width=0,height=0,center_x=0,center_y=0,length=0;
    std::uint32_t vertex_colors[2]={0xffffffff,0xffffffff};
    static int color_channel(const char* name){
        static const char* names[]={"vertex_red0","vertex_green0","vertex_blue0","vertex_alpha0","vertex_red1","vertex_green1","vertex_blue1","vertex_alpha1"};
        for(unsigned i=0;i<8;++i)if(!std::strcmp(name,names[i]))return int(i);return -1;
    }
    float* scalar(const char* name){return !std::strcmp(name,"left")?&left:!std::strcmp(name,"top")?&top:!std::strcmp(name,"width")?&width:!std::strcmp(name,"height")?&height:
        (!std::strcmp(name,"center_x") || !std::strcmp(name,"radius0"))?&center_x:(!std::strcmp(name,"center_y") || !std::strcmp(name,"radius1"))?&center_y:!std::strcmp(name,"length")?&length:nullptr;}
    std::shared_ptr<NativeAnimationSetVM::Bank> bank;
    std::shared_ptr<th155::NativeActorImages> images;
    std::shared_ptr<th155::NativeActorTimeline> timeline;
    std::shared_ptr<th155::NativeEmbeddedTracks> effects=std::make_shared<th155::NativeEmbeddedTracks>();
    float world[16]={1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1};
    th155::NativeTrailHistory trail;
    explicit Instance(unsigned value,bool trim,bool masking=false):id(value),dynamic(trim),stencil(masking){}
    void select_rectangle(){
        if(!dynamic || !reset_rectangle)return;reset_rectangle=false;const auto& take=*timeline->selected()->data;
        trail.points.clear();
        if(take.layers.empty())return;const auto& layer=take.layers.front();if(layer.kind!=0 && layer.kind!=1 && layer.kind!=2 && layer.kind!=7)throw std::runtime_error("dynamic rectangle material is not implemented");
        const auto& frame=layer.keys.at(timeline->key);left=float(frame.x);top=float(frame.y);width=float(frame.width);height=float(frame.height);++rectangle_generation;
        if(layer.kind==1 || layer.kind==2){center_x=float(frame.parameters[1]);center_y=float(frame.parameters[2]);}
        if(layer.kind==2)length=float(frame.parameters[3]);
        if(layer.kind==7){center_x=float(layer.trail_radius);length=float(layer.trail_length);}
    }
    void commit_world(const float* value){
        std::memcpy(world,value,sizeof world);effects->commit(world);
        if(dynamic && timeline && timeline->active()){
            const auto& layers=timeline->selected()->data->layers;
            if(!layers.empty() && layers.front().kind==7)trail.commit(world[12],world[13],unsigned(int(length)));
        }
    }
};
struct Handle {std::shared_ptr<Instance> value;};
inline std::vector<std::weak_ptr<Instance>>& instances(){static std::vector<std::weak_ptr<Instance>> values;return values;}
inline unsigned& next_id(){static unsigned value=0;return value;}
inline Instance& get(HSQUIRRELVM v,SQInteger at=1){SQUserPointer p;
    if(SQ_FAILED(sq_getinstanceup(v,at,&p,&tag))||!p)throw std::runtime_error("expected native AnimationController2D");return *static_cast<Handle*>(p)->value;
}
using ActorStencilTarget=std::weak_ptr<th155::NativeActorStencil>(*)(HSQUIRRELVM,SQInteger);
inline ActorStencilTarget& actor_stencil_target(){static ActorStencilTarget resolve=nullptr;return resolve;}
inline std::weak_ptr<th155::NativeActorStencil> stencil_target(HSQUIRRELVM v,SQInteger at){
    // Retail4b8e30 accepts native animation controllers or an Actor's internal
    // controller. A raw weakref is not an instance;script table/field reads
    // already unwrap live weakrefs before reaching this native setter.
    if(sq_gettype(v,at)!=OT_INSTANCE)return {};
    SQUserPointer p=nullptr;if(SQ_SUCCEEDED(sq_getinstanceup(v,at,&p,&tag)) && p)return static_cast<Handle*>(p)->value->mask;
    const auto resolve=actor_stencil_target();return resolve?resolve(v,at):std::weak_ptr<th155::NativeActorStencil>();
}
inline th155::NativeActorTimeline& clock(HSQUIRRELVM v){auto& c=get(v);if(!c.timeline)throw std::runtime_error("AnimationController2D requires an initialized PAT bank");return *c.timeline;}
inline SQInteger destroy(SQUserPointer p,SQInteger){delete static_cast<Handle*>(p);return 0;}
inline void push(HSQUIRRELVM v,const std::shared_ptr<Instance>& controller){
    sq_pushroottable(v);sq_pushstring(v,"NativeAnimationControllerHost",-1);NativeActorGroupVM::check(v,sq_get(v,-2));
    sq_pushstring(v,controller->stencil?"StencilController":controller->dynamic?"DynamicController":"Controller",-1);NativeActorGroupVM::check(v,sq_get(v,-2));NativeActorGroupVM::check(v,sq_createinstance(v,-1));
    auto handle=new Handle();handle->value=controller;sq_setinstanceup(v,-1,handle);sq_setreleasehook(v,-1,destroy);sq_remove(v,-2);sq_remove(v,-2);sq_remove(v,-2);
}
template<bool Dynamic,bool Stencil=false> SQInteger construct(HSQUIRRELVM v){auto h=new Handle();h->value=std::make_shared<Instance>(++next_id(),Dynamic,Stencil);sq_setinstanceup(v,1,h);sq_setreleasehook(v,1,destroy);
    auto& list=instances();list.erase(std::remove_if(list.begin(),list.end(),[](const std::weak_ptr<Instance>& p){return p.expired();}),list.end());list.push_back(h->value);return 0;
}
inline void initialize(Instance& c,const std::shared_ptr<NativeAnimationSetVM::Bank>& source){if(source)c.bank=source;
    auto bank=c.bank?c.bank->timeline:nullptr;if(c.timeline)c.timeline->rebind(bank);else{c.timeline.reset(new th155::NativeActorTimeline(bank));auto ptr=&c;
        c.timeline->on_take=[ptr](){ptr->reset_rectangle=true;ptr->effects->select(*ptr->timeline->selected());};c.timeline->on_key=[ptr](){ptr->select_rectangle();};}
    if(c.timeline->active())c.effects->select(*c.timeline->selected());
    c.images=c.bank?c.bank->images:nullptr;
}
inline SQInteger init(HSQUIRRELVM v){initialize(get(v),sq_gettype(v,2)!=OT_NULL?NativeAnimationSetVM::shared(v,2):nullptr);return 0;}
inline void advance(Instance& c){c.timeline->update();c.effects->update(unsigned(c.timeline->key));}
inline SQInteger set_world(HSQUIRRELVM v){auto& c=get(v);float world[16];sq_pushstring(v,"raw",-1);NativeActorGroupVM::check(v,sq_get(v,2));
    for(unsigned i=0;i<16;++i){sq_pushinteger(v,i);NativeActorGroupVM::check(v,sq_get(v,-2));NativeActorGroupVM::check(v,sq_getfloat(v,-1,world+i));sq_pop(v,1);}
    sq_pop(v,1);c.commit_world(world);return 0;
}
inline int integer(HSQUIRRELVM v,SQInteger at){if(sq_gettype(v,at)==OT_BOOL){SQBool b;NativeActorGroupVM::check(v,sq_getbool(v,at,&b));return b?1:0;}SQInteger n;NativeActorGroupVM::check(v,sq_getinteger(v,at,&n));return n;}
inline SQInteger motion(HSQUIRRELVM v){auto& c=get(v);if(!c.bank || !c.bank->timeline)throw std::runtime_error("AnimationController2D requires a loaded PAT bank");sq_pushbool(v,clock(v).set_motion(unsigned(integer(v,2)),integer(v,3)));return 1;}
inline SQInteger take(HSQUIRRELVM v){sq_pushbool(v,clock(v).set_take(integer(v,2)));return 1;}
inline SQInteger key(HSQUIRRELVM v){sq_pushbool(v,clock(v).set_key(integer(v,2)));return 1;}
inline SQInteger update(HSQUIRRELVM v){clock(v);advance(get(v));return 0;}
template<unsigned Axis> SQInteger point(HSQUIRRELVM v){sq_pushinteger(v,clock(v).point(unsigned(integer(v,2)),Axis));return 1;}
inline SQInteger read(HSQUIRRELVM v){const SQChar* name;sq_getstring(v,2,&name);
    auto& c=get(v);if(c.stencil){if(!std::strcmp(name,"stencil")){sq_pushnull(v);return 1;}
        if(!std::strcmp(name,"is_write")){sq_pushbool(v,c.mask->write);return 1;}if(!std::strcmp(name,"is_equal")){sq_pushbool(v,c.mask->equal);return 1;}}
    if(c.dynamic)if(auto field=c.scalar(name)){sq_pushfloat(v,*field);return 1;}
    if(c.dynamic){const int channel=c.color_channel(name);if(channel>=0){sq_pushfloat(v,th155::native_vertex_channel(c.vertex_colors[channel/4],unsigned(channel)%4));return 1;}}
    auto& t=clock(v);
    if(!std::strcmp(name,"motion"))sq_pushinteger(v,t.motion);else if(!std::strcmp(name,"keyTake"))sq_pushinteger(v,t.take);else if(!std::strcmp(name,"keyFrame"))sq_pushinteger(v,t.key);
    else if(!std::strcmp(name,"frame"))sq_pushinteger(v,t.frame());else if(!std::strcmp(name,"speed"))sq_pushinteger(v,t.speed);else{sq_pushnull(v);return sq_throwobject(v);}return 1;
}
inline SQInteger write(HSQUIRRELVM v){const SQChar* name;sq_getstring(v,2,&name);auto& c=get(v);
    if(c.stencil){if(!std::strcmp(name,"stencil")){c.mask->target=stencil_target(v,3);c.mask->bound=sq_gettype(v,3)!=OT_NULL;return 0;}
        if(!std::strcmp(name,"is_write") || !std::strcmp(name,"is_equal")){SQBool b;NativeActorGroupVM::check(v,sq_getbool(v,3,&b));(!std::strcmp(name,"is_write")?c.mask->write:c.mask->equal)=b!=SQFalse;return 0;}}
    if(c.dynamic)if(auto field=c.scalar(name)){SQFloat n;NativeActorGroupVM::check(v,sq_getfloat(v,3,&n));*field=n;return 0;}
    if(c.dynamic){const int channel=c.color_channel(name);if(channel>=0){SQFloat n;NativeActorGroupVM::check(v,sq_getfloat(v,3,&n));th155::native_set_vertex_channel(c.vertex_colors[channel/4],unsigned(channel)%4,n);return 0;}}
    auto& t=clock(v);
    const auto n=integer(v,3);
    if(!std::strcmp(name,"speed"))t.speed=std::uint16_t(n);else if(!std::strcmp(name,"frame"))t.set_frame(n);else{sq_pushnull(v);return sq_throwobject(v);}return 0;
}
inline SQInteger snapshot(HSQUIRRELVM v){auto& c=get(v,2);sq_newtable(v);using NativeWorldVM::integer;
    integer(v,"id",c.id);integer(v,"initialized",bool(c.bank));integer(v,"has_images",bool(c.images));integer(v,"active",c.timeline && c.timeline->active());
    integer(v,"dynamic",c.dynamic);integer(v,"rectangle_generation",c.rectangle_generation);
    integer(v,"stencil",c.stencil);integer(v,"stencil_bound",c.mask->bound);integer(v,"stencil_target_live",!c.mask->target.expired());integer(v,"stencil_reference",c.mask->reference);
    if(c.dynamic){NativeWorldVM::scalar(v,"left",c.left);NativeWorldVM::scalar(v,"top",c.top);NativeWorldVM::scalar(v,"width",c.width);NativeWorldVM::scalar(v,"height",c.height);}
    if(c.timeline){auto& t=*c.timeline;integer(v,"motion",t.motion);integer(v,"take",t.take);integer(v,"key",t.key);integer(v,"frame",t.frame());integer(v,"time",t.time);integer(v,"phase",t.phase);integer(v,"speed",t.speed);}return 1;
}
inline void collect(th155::NativeActorFrame& frame){for(const auto& weak:instances())if(auto c=weak.lock())if(c->timeline && c->timeline->active()){
    th155::NativeActorFrame::AnimationDraw draw;draw.images=c->images;draw.take=c->timeline->selected()->data;draw.id=c->id;draw.motion=c->timeline->motion;draw.take_index=c->timeline->take;draw.key=c->timeline->key;frame.animations.push_back(std::move(draw));
}}
inline void shutdown(){instances().clear();next_id()=0;}
template<bool Dynamic,bool Stencil=false> void register_class(HSQUIRRELVM v,const char* name){using NativeWorldVM::method;using NativeWorldVM::invoke;
    sq_pushstring(v,name,-1);sq_newclass(v,SQFalse);sq_settypetag(v,-1,&tag);
    method(v,"constructor",invoke<construct<Dynamic,Stencil>>,1,".");method(v,"Init",invoke<init>,2,"..");method(v,"SetMotion",invoke<motion>,3,"...");method(v,"SetTake",invoke<take>,2,"..");method(v,"SetKeyFrame",invoke<key>,2,"..");method(v,"Update",invoke<update>,1,".");
    method(v,"SetWorldTransform",invoke<set_world>,2,".x");
    method(v,"GetFramePointX",invoke<point<0>>,2,"..");method(v,"GetFramePointY",invoke<point<1>>,2,"..");method(v,"_get",invoke<read>,2,".s");method(v,"_set",invoke<write>,3,".s.");sq_newslot(v,-3,SQFalse);
}
inline void register_api(HSQUIRRELVM v){using NativeWorldVM::method;using NativeWorldVM::invoke;
    sq_pushstring(v,"NativeAnimationControllerHost",-1);sq_newtable(v);register_class<false>(v,"Controller");register_class<true>(v,"DynamicController");register_class<false,true>(v,"StencilController");method(v,"Snapshot",invoke<snapshot>,2,".x");sq_newslot(v,-3,SQFalse);
}
}
#endif
