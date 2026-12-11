// Actor2D native state and script ownership. Geometry/contact services are
// explicit boundaries until their native implementation is connected.
#ifndef TH155_NATIVE_ACTOR_VM_H
#define TH155_NATIVE_ACTOR_VM_H
#include "native_actor_state.h"
#include "native_actor_collision.h"
#include "native_actor_images.h"
#include "native_actor_draw.h"
#include "native_actor_points.h"
#include "native_actor_tasks.h"
#include "native_render_order.h"
#include "native_actor_group_vm.h"
#include "native_animation_set_vm.h"
#include "native_actor_frame_vm.h"
#include "native_animation_controller_vm.h"
#include "native_composite_uv.h"
#include "native_pattern_trails.h"
namespace NativeActorVM {
using NativeActorGroupVM::Object;
using NativeActorGroupVM::Stack;
using NativeActorGroupVM::check;
static char tag;
struct Binding{int kind,index;};
inline std::map<std::string,Binding>& bindings(){static std::map<std::string,Binding> values;return values;}
inline std::map<std::string,std::shared_ptr<Object>>& statics(){static std::map<std::string,std::shared_ptr<Object>> values;return values;}
struct Callback {
    Object environment,function;
    Callback(HSQUIRRELVM v,SQInteger env,SQInteger fn):environment(v,env),function(v,fn){}
    bool call(bool result=false){auto v=function.vm;Stack stack(v);function.push();environment.push();check(v,sq_call(v,1,result,SQTrue));
        if(!result)return false;SQBool value;sq_tobool(v,-1,&value);return value!=SQFalse;}
};
struct RenderSlot {
    Object object;
    int phase;
    const char* name;
    float committed[16];
    RenderSlot(HSQUIRRELVM v,SQInteger at,int order,const char* label):object(v,at),phase(order),name(label){std::memcpy(committed,th155::native_ui_projection,64);}
};
inline std::map<SQRawObjectVal,std::shared_ptr<RenderSlot>>& render_slots(){static std::map<SQRawObjectVal,std::shared_ptr<RenderSlot>> values;return values;}
inline std::uint64_t& render_sequence(){return th155::native_render_sequence();}
struct Factory {
    std::shared_ptr<NativeActorGroupVM::Instance> group;
    std::shared_ptr<NativeAnimationSetVM::Bank> bank=std::make_shared<NativeAnimationSetVM::Bank>();
    std::vector<std::shared_ptr<NativeAnimationControllerVM::Instance>> global_animations;
};
struct Instance:th155::NativeActorState {
    HSQUIRRELVM vm;HSQOBJECT script={OT_NULL};bool pinned=false;
    std::shared_ptr<Callback> update,end_take,end_motion,contact;
    th155::NativeActorTasks tasks;
    std::shared_ptr<NativeAnimationControllerVM::Instance> controller;
    std::shared_ptr<th155::NativeEmbeddedTracks> effects=std::make_shared<th155::NativeEmbeddedTracks>();
    std::shared_ptr<th155::NativePatternTrails> pattern_trails=std::make_shared<th155::NativePatternTrails>();
    std::shared_ptr<th155::NativeActorStencil> stencil_source;
    th155::NativeActorCollision collision;
    std::shared_ptr<th155::NativeActorImages> images;
    std::weak_ptr<Factory> factory;
    std::weak_ptr<NativeActorGroupVM::Instance> group_source;
    bool collision_notifications=false;
    std::shared_ptr<RenderSlot> render;
    int priority=0;
    std::uint64_t render_order=0;
    explicit Instance(HSQUIRRELVM v):vm(v){}
    ~Instance(){unbind();}
    const std::shared_ptr<th155::NativeActorImages>& image_bank()const{return controller?controller->images:images;}
    void retain_script()override{sq_addref(vm,&script);pinned=true;}
    void release_script()override{if(pinned){pinned=false;HSQOBJECT object=script;sq_release(vm,&object);}}
    void unbind(){update.reset();end_take.reset();end_motion.reset();contact.reset();tasks.clear();if(animation){
        if(controller){auto c=controller.get();animation->on_key=[c](){c->select_rectangle();};}else animation->on_key=nullptr;
        animation->on_end_take=nullptr;animation->on_end_motion=nullptr;}}
    void synchronize_effects()override{
        if(controller)controller->commit_world(matrix);else effects->commit(matrix);
        if(!controller || !controller->dynamic)pattern_trails->commit(matrix[12],matrix[13]);
    }
    void detach_group()override{render.reset();unbind();clear_family();collision.detach();group_source.reset();group=nullptr;}
    void synchronize_collision()override{
        const auto key=animation && animation->active()?&animation->selected()->data->keys.at(animation->key):nullptr;
        collision.synchronize(key,x,y,direction,bool(flags&1),callbackGroup,group?group->world:nullptr,this);
        collision.bounds(x,y,left,top,right,bottom);
    }
    void select_animation(){
        if(controller)controller->select_rectangle();
        collision.select_animation(&animation->selected()->data->keys.at(animation->key));
        if(collision_notifications)synchronize_collision();
    }
    void update_actor()override{
        if(update){auto call=update;if(!call->call(true)){flags&=~2;return;}flags|=2;}
        tasks.update(*this,[](Instance& a){a.collision.set_rotation(a.rx,a.ry,a.rz);a.collision.set_scaling(a.sx,a.sy,1.f);});
        animation->update();
        effects->update(unsigned(animation->key));
    }
    void move_actor(bool camera_path)override{
        if(parent)return;
        if(camera_path && vx==0.f && vy==0.f){move_children();synchronize_matrix();return;}
        float dx=vx,dy=vy;
        if(collisionMask)collision.resolve_movement(group?group->world.get():nullptr,collisionMask,dx,dy);
        x=x+dx;y=y+dy;move_children();synchronize_collision();synchronize_matrix();
    }
    void contact_actor()override;
    void release_actor()override{flags=4;if(group)group->mark_dirty();collision.detach();}
};
struct Handle{std::shared_ptr<Instance> instance;};
inline std::vector<std::weak_ptr<Instance>>& instances(){static std::vector<std::weak_ptr<Instance>> values;return values;}
inline std::shared_ptr<Instance>& shared(HSQUIRRELVM v,SQInteger at=1){SQUserPointer p;
    if(SQ_FAILED(sq_getinstanceup(v,at,&p,&tag))||!p)throw std::runtime_error("expected initialized Actor2D");return static_cast<Handle*>(p)->instance;}
inline Instance& get(HSQUIRRELVM v,SQInteger at=1){return *shared(v,at);}
inline std::weak_ptr<th155::NativeActorStencil> stencil_target(HSQUIRRELVM v,SQInteger at){
    SQUserPointer p=nullptr;if(SQ_FAILED(sq_getinstanceup(v,at,&p,&tag)) || !p)return {};
    auto& a=*static_cast<Handle*>(p)->instance;if(a.controller)return a.controller->mask;
    // Ordinary Actors have no exported anime object. Allocate their stencil
    // reference state only when it is actually used as a stencil target.
    if(!a.stencil_source)a.stencil_source=std::make_shared<th155::NativeActorStencil>();return a.stencil_source;
}
inline SQInteger destroy(SQUserPointer p,SQInteger){auto h=static_cast<Handle*>(p);sq_resetobject(&h->instance->script);delete h;return 0;}
inline SQInteger missing(HSQUIRRELVM v){sq_pushnull(v);return sq_throwobject(v);}
inline SQInteger bind(HSQUIRRELVM v){const SQChar* name;SQInteger kind,index;sq_getstring(v,2,&name);sq_getinteger(v,3,&kind);sq_getinteger(v,4,&index);bindings()[name]={int(kind),int(index)};NativeActorFrameVM::bind(name,int(kind),int(index));return 0;}
inline SQInteger define_static(HSQUIRRELVM v){const SQChar* name;sq_getstring(v,2,&name);bindings()[name]={3,0};statics()[name]=std::make_shared<Object>(v,3);return 0;}
inline SQInteger get_point(HSQUIRRELVM v){auto& a=get(v);SQInteger index;check(v,sq_getinteger(v,2,&index));
    if(!a.animation->active())throw std::runtime_error("actor point requires a selected key");
    const th155::NativeActorPointPose pose={a.x,a.y,a.direction,a.ox,a.oy,a.sx,a.sy,a.rz};float result[2];
    th155::native_actor_get_point(pose,a.animation->point(unsigned(index),0),a.animation->point(unsigned(index),1),result);
    for(unsigned i=0;i<2;++i){sq_pushstring(v,i?"y":"x",-1);sq_pushfloat(v,result[i]);check(v,sq_set(v,3));}return 0;
}
inline SQInteger read(HSQUIRRELVM v){const SQChar* name;sq_getstring(v,2,&name);auto& a=get(v);
    if(!std::strcmp(name,"isVisible")){sq_pushbool(v,a.render_visible);return 1;}if(!std::strcmp(name,"isActive")){sq_pushbool(v,(a.flags&1)!=0);return 1;}
    if(auto field=a.scalar(name)){sq_pushfloat(v,*field);return 1;}if(auto field=a.integer(name)){sq_pushinteger(v,SQInteger(*field));return 1;}
    if(!std::strcmp(name,"motion")){sq_pushinteger(v,a.animation->motion);return 1;}
    if(!std::strcmp(name,"keyTake")){sq_pushinteger(v,a.animation->take);return 1;}
    if(!std::strcmp(name,"keyFrame")){sq_pushinteger(v,a.animation->key);return 1;}
    if(!std::strcmp(name,"frame")){sq_pushinteger(v,a.animation->frame());return 1;}
    if(!std::strcmp(name,"animationSpeed")){sq_pushinteger(v,a.animation->speed);return 1;}
    if(!std::strcmp(name,"shader")){sq_pushinteger(v,0);return 1;}
    if(!std::strncmp(name,"point",5) && name[5]>='0' && name[5]<='2' && name[6]=='_' && (name[7]=='x' || name[7]=='y') && name[8]==0){
        if(!a.animation->active())throw std::runtime_error("actor point requires a selected key");
        const unsigned index=unsigned(name[5]-'0');th155::NativeActorPointPose pose={a.x,a.y,a.direction,a.ox,a.oy,a.sx,a.sy,a.rz};
        sq_pushfloat(v,th155::native_actor_point(pose,a.animation->point(index,0),a.animation->point(index,1),name[7]=='y'));return 1;
    }
    const auto found=bindings().find(name);if(found==bindings().end())return missing(v);const auto binding=found->second;
    if(binding.kind==3){statics().at(name)->push();return 1;}
    if(!a.animation->active())throw std::runtime_error("actor animation binding requires a selected key");
    const auto value=binding.kind==0?a.animation->take_value(binding.index):binding.kind==1?a.animation->frame_value(binding.index):a.animation->frame_flags(binding.index);
    sq_pushinteger(v,SQInteger(value));return 1;
}
inline bool boolean(HSQUIRRELVM v,SQInteger at){SQBool value;sq_tobool(v,at,&value);return value!=SQFalse;}
inline SQInteger write(HSQUIRRELVM v){const SQChar* name;sq_getstring(v,2,&name);auto& a=get(v);
    if(!std::strcmp(name,"isVisible")){a.render_visible=boolean(v,3);return 0;}
    if(!std::strcmp(name,"isActive")){const bool value=boolean(v,3);if(th155::native_actor_set_active(a.flags,value)){if(value)a.synchronize_collision();else a.collision.detach();}return 0;}
    if(auto field=a.scalar(name)){SQFloat value;check(v,sq_getfloat(v,3,&value));*field=value;return 0;}
    if(auto field=a.integer(name)){SQInteger value;check(v,sq_getinteger(v,3,&value));*field=unsigned(value);return 0;}
    if(!std::strcmp(name,"frame")){SQInteger value;check(v,sq_getinteger(v,3,&value));a.animation->set_frame(value);return 0;}
    if(!std::strcmp(name,"animationSpeed")){SQInteger value;check(v,sq_getinteger(v,3,&value));a.animation->speed=std::uint16_t(value);return 0;}
    if(!std::strcmp(name,"shader")){SQInteger value;check(v,sq_getinteger(v,3,&value));a.shader=std::uint8_t(value);return 0;}
    const auto found=bindings().find(name);if(found==bindings().end())return missing(v);
    if(found->second.kind!=3)throw std::runtime_error("actor animation binding is read-only");statics()[name]=std::make_shared<Object>(v,3);return 0;
}
inline SQInteger release(HSQUIRRELVM v){get(v).release_actor();return 0;}
inline SQInteger update(HSQUIRRELVM v){get(v).update_actor();return 0;}
template<th155::NativeActorTasks::Kind Kind,unsigned N> SQInteger add_task(HSQUIRRELVM v){std::array<float,4> values={{0,0,0,0}};
    for(unsigned i=0;i<N;++i)check(v,sq_getfloat(v,i+2,&values[i]));auto& a=get(v);sq_pushinteger(v,SQInteger(a.tasks.add(Kind,values,bool(a.animation))));return 1;
}
inline SQInteger clear_tasks(HSQUIRRELVM v){get(v).tasks.clear();return 0;}
inline SQInteger callback_color_alpha(HSQUIRRELVM v){
    auto callback=std::make_shared<Callback>(v,1,2);SQFloat limit;SQBool above;
    check(v,sq_getfloat(v,3,&limit));check(v,sq_getbool(v,4,&above));
    sq_pushinteger(v,SQInteger(get(v).tasks.on_alpha(limit,above!=SQFalse,[callback](){return callback->call(true);})));return 1;
}
inline SQInteger key_frame_data(HSQUIRRELVM v){NativeActorFrameVM::push(v,*get(v).animation);return 1;}
inline SQInteger set_motion(HSQUIRRELVM v){SQInteger motion,take;sq_getinteger(v,2,&motion);sq_getinteger(v,3,&take);sq_pushbool(v,get(v).animation->set_motion(unsigned(motion),take));return 1;}
inline SQInteger set_take(HSQUIRRELVM v){SQInteger take;sq_getinteger(v,2,&take);sq_pushbool(v,get(v).animation->set_take(take));return 1;}
inline SQInteger set_key(HSQUIRRELVM v){SQInteger key;sq_getinteger(v,2,&key);sq_pushbool(v,get(v).animation->set_key(key));return 1;}
inline SQInteger warp(HSQUIRRELVM v){SQFloat x,y;sq_getfloat(v,2,&x);sq_getfloat(v,3,&y);get(v).warp(x,y);return 0;}
inline SQInteger warp3d(HSQUIRRELVM v){SQFloat x,y,z;sq_getfloat(v,2,&x);sq_getfloat(v,3,&y);sq_getfloat(v,4,&z);get(v).warp(x,y,z);return 0;}
inline SQInteger set_parent(HSQUIRRELVM v){SQFloat x,y;sq_getfloat(v,3,&x);sq_getfloat(v,4,&y);auto value=sq_gettype(v,2)==OT_NULL?nullptr:&get(v,2);get(v).set_parent(value,x,y);return 0;}
template<bool Rotation> SQInteger collision_transform(HSQUIRRELVM v){SQFloat x,y,z;check(v,sq_getfloat(v,2,&x));check(v,sq_getfloat(v,3,&y));check(v,sq_getfloat(v,4,&z));auto& collision=get(v).collision;
    if(Rotation)collision.set_rotation(x,y,z);else collision.set_scaling(x,y,z);return 0;}
template<unsigned Kind,bool Extended> SQInteger set_callback(HSQUIRRELVM v){
    const int env=Extended?2:1,fn=Extended?3:2;auto callback=sq_gettype(v,fn)==OT_NULL?nullptr:std::make_shared<Callback>(v,env,fn);auto& a=get(v);
    if(Kind==0)a.update=callback;
    if(Kind==1){a.end_take=callback;a.animation->on_end_take=callback?std::function<void()>([callback](){callback->call();}):std::function<void()>();}
    if(Kind==2){a.end_motion=callback;a.animation->on_end_motion=callback?std::function<void()>([callback](){callback->call();}):std::function<void()>();}
    if(Kind==3)a.contact=callback;return 0;
}
inline bool field(HSQUIRRELVM v,SQInteger at,const char* name){if(at<0)at=sq_gettop(v)+at+1;sq_pushstring(v,name,-1);return SQ_SUCCEEDED(sq_get(v,at));}
inline bool same(const HSQOBJECT& a,const HSQOBJECT& b){return a._type==b._type && a._unVal.raw==b._unVal.raw;}
inline std::shared_ptr<RenderSlot> find_render_slot(HSQUIRRELVM v,SQInteger at){
    if(sq_gettype(v,at)!=OT_TABLE)throw std::runtime_error("Actor2D render slot must be a graphics slot table");
    HSQOBJECT value;sq_getstackobj(v,at,&value);auto& slots=render_slots();auto found=slots.find(value._unVal.raw);if(found!=slots.end())return found->second;
    Stack stack(v);sq_pushroottable(v);if(!field(v,-1,"graphics") || !field(v,-1,"slot"))throw std::runtime_error("Actor2D graphics slots are not initialized");
    const auto table=sq_gettop(v);const char* names[]={"info_back","actor","info","status","talk","ui","overlay","front"};
    for(unsigned i=0;i<8;++i)if(field(v,table,names[i])){HSQOBJECT candidate;sq_getstackobj(v,-1,&candidate);bool match=same(candidate,value);sq_pop(v,1);
        if(match){auto result=std::make_shared<RenderSlot>(v,at,int(i),names[i]);slots.emplace(value._unVal.raw,result);return result;}}
    throw std::runtime_error("Actor2D render slot is not registered in graphics.slot");
}
inline SQInteger render_priority(HSQUIRRELVM v,SQInteger at){SQInteger priority=0;if(sq_gettype(v,at)==OT_BOOL){SQBool value;check(v,sq_getbool(v,at,&value));priority=value?1:0;}else check(v,sq_getinteger(v,at,&priority));return priority;}
inline SQInteger remove_task(HSQUIRRELVM v){get(v).tasks.remove(unsigned(render_priority(v,2)));return 0;}
inline SQInteger next_render_sequence(HSQUIRRELVM v){sq_pushinteger(v,SQInteger(++render_sequence()));return 1;}
inline SQInteger slot_order(HSQUIRRELVM v){
    HSQOBJECT value;sq_getstackobj(v,2,&value);int order=-1;
    {Stack stack(v);sq_pushroottable(v);
        if(field(v,-1,"graphics") && field(v,-1,"slot")) {
            const auto table=sq_gettop(v);const auto names=th155::native_render_slot_names();
            for(int i=0;i<18;++i)if(field(v,table,names[i])){HSQOBJECT candidate;sq_getstackobj(v,-1,&candidate);const bool match=same(candidate,value);sq_pop(v,1);if(match){order=i;break;}}
        }
    }
    sq_pushinteger(v,order);return 1;
}
inline SQInteger render_slot(HSQUIRRELVM v){
    auto slot=find_render_slot(v,2);auto& a=get(v);if(!a.image_bank())throw std::runtime_error("Actor2D texture source bank is not prepared");const auto priority=render_priority(v,3);
    a.render=std::move(slot);a.priority=priority;a.render_order=++render_sequence();return 0;
}
inline bool slot_visible(const RenderSlot& slot){auto v=slot.object.vm;Stack stack(v);slot.object.push();if(!field(v,-1,"visible"))return true;SQBool value;sq_tobool(v,-1,&value);return value!=SQFalse;}
inline bool slot_camera(const Object& slot,float* projection,int* priority=nullptr){
    auto v=slot.vm;Stack stack(v);slot.push();const auto at=sq_gettop(v);
    if(priority){*priority=0;if(field(v,at,"cameraPriority")){SQInteger value;check(v,sq_getinteger(v,-1,&value));*priority=value;sq_pop(v,1);}}
    if(!field(v,at,"camera"))return false;
    if(sq_gettype(v,-1)==OT_WEAKREF){check(v,sq_getweakrefval(v,-1));sq_remove(v,-2);}
    if(sq_gettype(v,-1)==OT_NULL)return false;
    if(!field(v,-1,"matrices"))throw std::runtime_error("Actor2D render camera has no committed matrices");
    sq_pushinteger(v,2);check(v,sq_get(v,-2));if(sq_getsize(v,-1)!=16)throw std::runtime_error("Actor2D render camera matrix size differs");
    const auto matrix=sq_gettop(v);for(unsigned i=0;i<16;++i){sq_pushinteger(v,i);check(v,sq_get(v,matrix));SQFloat value;check(v,sq_getfloat(v,-1,&value));projection[i]=value;sq_pop(v,1);}return true;
}
inline void collect_draws(HSQUIRRELVM v,th155::NativeActorFrame& out,bool commit){
    out=th155::NativeActorFrame();std::map<RenderSlot*,std::vector<std::shared_ptr<Instance>>> groups;
    for(const auto& weak:instances())if(auto a=weak.lock())if(a->render){++out.connections;groups[a->render.get()].push_back(a);}
    if(render_slots().empty())return;
    for(const auto& item:render_slots()){auto& slot=*item.second;if(!slot_visible(slot))continue;
        float camera[16],current[16];std::memcpy(current,slot.committed,64);int camera_priority=0;const bool camera_live=slot_camera(slot.object,camera,&camera_priority);bool updated=false;
        auto& actors=groups[&slot];std::sort(actors.begin(),actors.end(),[](const std::shared_ptr<Instance>& a,const std::shared_ptr<Instance>& b){return a->priority!=b->priority?a->priority<b->priority:a->render_order<b->render_order;});
        for(const auto& a:actors){if(camera_live && !updated && camera_priority<=a->priority){std::memcpy(current,camera,64);updated=true;}
            if(!th155::native_actor_draw_enabled(a->flags,a->render_visible) || !a->animation->active())continue;
            th155::NativeActorDraw draw;draw.images=a->image_bank();draw.take=a->animation->selected()->data;draw.actor_id=a->id;draw.motion=a->animation->motion;draw.take_index=a->animation->take;draw.key=a->animation->key;
            if(a->controller && a->controller->dynamic){const auto& c=*a->controller;draw.dynamic=true;draw.rectangle[0]=c.left;draw.rectangle[1]=c.top;draw.rectangle[2]=c.width;draw.rectangle[3]=c.height;draw.rectangle[4]=c.center_x;draw.rectangle[5]=c.center_y;draw.rectangle[6]=c.length;std::memcpy(draw.vertex_colors,c.vertex_colors,sizeof draw.vertex_colors);}
            if(a->controller && a->controller->stencil)draw.stencil=a->controller->mask;
            if(a->controller)draw.trail=a->controller->trail.points;
            if(!draw.dynamic)draw.pattern_trails=a->pattern_trails->layers;
            draw.slot=slot.phase;draw.priority=a->priority;draw.sequence=a->render_order;std::memcpy(draw.world,a->matrix,64);std::memcpy(draw.projection,current,64);
            draw.embedded=a->effects->draws();
            for(const auto& layer:draw.take->layers)if(layer.kind==128){
                //4adea0 reads target-size,blend,composition-mode,flags in that order.
                const auto slots=th155::native_composite_slots(layer.header[6]);
                for(const int slot:slots)if(slot>=0){const unsigned index=unsigned(slot);
                if(std::any_of(draw.composites.begin(),draw.composites.end(),[index](const th155::NativeCompositeSource& s){return s.slot==index;}))continue;
                auto owner=a->factory.lock();if(!owner || index>=owner->global_animations.size())throw std::runtime_error("composite actor global animation is unavailable");
                const auto& c=owner->global_animations[index];
                if(!c || !c->timeline || !c->timeline->active())throw std::runtime_error("composite actor global animation is inactive");
                const auto& take=*c->timeline->selected()->data;
                if(take.layers.empty() || take.layers[0].kind!=0)throw std::runtime_error("composite actor global texture provider is not implemented");
                const auto& frame=take.layers[0].keys.at(c->timeline->key);
                if(frame.texture<0)throw std::runtime_error("composite actor empty global texture history is not implemented");
                th155::NativeCompositeSource source;source.slot=index;source.image=c->images->image_for_take(take,0,unsigned(frame.texture));
                source.uv=th155::native_composite_uv(c->world,frame.matrix.data(),source.image->width,source.image->height);
                draw.composites.push_back(std::move(source));
                }
            }
            draw.color[0]=a->red;draw.color[1]=a->green;draw.color[2]=a->blue;draw.color[3]=a->alpha;out.draws.push_back(std::move(draw));
        }
        // The camera callback still runs when no visible actor follows it.
        if(camera_live && commit)std::memcpy(slot.committed,camera,64);
        if(slot.phase==1){out.has_actor_projection=true;std::memcpy(out.actor_projection,camera_live?camera:slot.committed,64);}
    }
    std::sort(out.draws.begin(),out.draws.end(),[](const th155::NativeActorDraw& a,const th155::NativeActorDraw& b){if(a.slot!=b.slot)return a.slot<b.slot;if(a.priority!=b.priority)return a.priority<b.priority;return a.sequence<b.sequence;});
    Stack stack(v);sq_pushroottable(v);if(field(v,-1,"graphics") && field(v,-1,"slot") && field(v,-1,"background3d_0")){Object slot(v,-1);out.has_stage_projection=slot_camera(slot,out.stage_projection);}
}
inline SQInteger draw_snapshot(HSQUIRRELVM v){th155::NativeActorFrame frame;collect_draws(v,frame,true);sq_newtable(v);using NativeWorldVM::integer;using NativeWorldVM::scalar;
    integer(v,"connections",frame.connections);integer(v,"stage_camera",frame.has_stage_projection);sq_pushstring(v,"draws",-1);sq_newarray(v,0);
    for(const auto& draw:frame.draws){sq_newtable(v);integer(v,"id",draw.actor_id);integer(v,"slot",draw.slot);integer(v,"priority",draw.priority);integer(v,"sequence",int(draw.sequence));integer(v,"motion",draw.motion);integer(v,"take",draw.take_index);integer(v,"key",draw.key);integer(v,"dynamic",draw.dynamic);integer(v,"stencil",bool(draw.stencil));
        if(draw.dynamic){sq_pushstring(v,"rectangle",-1);sq_newarray(v,0);for(auto value:draw.rectangle){sq_pushfloat(v,value);sq_arrayappend(v,-2);}sq_newslot(v,-3,SQFalse);
            sq_pushstring(v,"vertex_colors",-1);sq_newarray(v,0);for(auto value:draw.vertex_colors){sq_pushinteger(v,SQInteger(value));sq_arrayappend(v,-2);}sq_newslot(v,-3,SQFalse);}
        for(auto name:{"world","projection","color"}){const auto ptr=!std::strcmp(name,"world")?draw.world:!std::strcmp(name,"projection")?draw.projection:draw.color;const unsigned count=!std::strcmp(name,"color")?4:16;
            sq_pushstring(v,name,-1);sq_newarray(v,0);for(unsigned i=0;i<count;++i){sq_pushfloat(v,ptr[i]);sq_arrayappend(v,-2);}sq_newslot(v,-3,SQFalse);}
        sq_arrayappend(v,-2);
    }sq_newslot(v,-3,SQFalse);return 1;
}
inline SQInteger image_info(HSQUIRRELVM v){auto& a=get(v,2);const auto& images=a.image_bank();if(!images)throw std::runtime_error("Actor2D texture source bank is not prepared");
    SQInteger bank,index;check(v,sq_getinteger(v,3,&bank));check(v,sq_getinteger(v,4,&index));auto image=a.animation->active()?images->image_for_take(*a.animation->selected()->data,unsigned(bank),unsigned(index)):images->image(unsigned(bank),unsigned(index));
    sq_newtable(v);using NativeWorldVM::integer;integer(v,"width",image->width);integer(v,"height",image->height);integer(v,"format",image->format);
    integer(v,"mip_levels",int(image->levels.size()));integer(v,"pixel_bytes",int(image->pixels.size()));return 1;
}
inline SQInteger snapshot(HSQUIRRELVM v){auto& a=get(v,2);sq_newtable(v);using NativeWorldVM::integer;using NativeWorldVM::scalar;
    integer(v,"id",a.id);integer(v,"flags",a.flags);integer(v,"group",a.mask);integer(v,"script_pinned",a.pinned);integer(v,"has_animation",bool(a.animation));
    integer(v,"animation_active",a.animation&&a.animation->active());integer(v,"has_update",bool(a.update));
    integer(v,"tasks",int(a.tasks.tasks.size()));
    integer(v,"has_image_bank",bool(a.image_bank()));integer(v,"dynamic",a.controller && a.controller->dynamic);integer(v,"stencil",a.controller && a.controller->stencil);
    integer(v,"render_connected",bool(a.render));integer(v,"render_slot",a.render?a.render->phase:-1);integer(v,"render_priority",a.priority);integer(v,"render_sequence",int(a.render_order));
    integer(v,"render_visible",a.render_visible);
    scalar(v,"x",a.x);scalar(v,"y",a.y);scalar(v,"z",a.z);scalar(v,"direction",a.direction);scalar(v,"left",a.left);scalar(v,"top",a.top);scalar(v,"right",a.right);scalar(v,"bottom",a.bottom);
    integer(v,"body_shapes",int(a.collision.shapes[0].size()));integer(v,"hurt_shapes",int(a.collision.shapes[1].size()));integer(v,"attack_shapes",int(a.collision.shapes[2].size()));integer(v,"registered_shapes",int(a.collision.registered_size()));
    integer(v,"parent_id",a.parent?a.parent->id:0);integer(v,"children",int(a.children.size()));scalar(v,"parent_x",a.parent_x);scalar(v,"parent_y",a.parent_y);
    sq_pushstring(v,"matrix",-1);sq_newarray(v,0);for(float value:a.matrix){sq_pushfloat(v,value);sq_arrayappend(v,-2);}sq_newslot(v,-3,SQFalse);return 1;
}
// Diagnostic primitive copies only:do not commit geometry,refresh groups,run
// callbacks or retain script/native actors in the returned snapshot.
inline SQInteger live_actors(HSQUIRRELVM v){
    sq_newarray(v,0);using NativeWorldVM::integer;
    for(const auto& weak:instances())if(auto a=weak.lock()){
        sq_newtable(v);integer(v,"serial",a->serial);integer(v,"id",a->id);integer(v,"flags",a->flags);
        integer(v,"group",a->mask);integer(v,"group_attached",a->group!=nullptr);integer(v,"script_pinned",a->pinned);
        integer(v,"parent_id",a->parent?a->parent->id:0);integer(v,"children",int(a->children.size()));
        integer(v,"motion",a->animation?a->animation->motion:0);integer(v,"take",a->animation?a->animation->take:0);integer(v,"key",a->animation?a->animation->key:0);
        integer(v,"frame_raw",a->animation?a->animation->time:0);
        integer(v,"render_connected",bool(a->render));sq_arrayappend(v,-2);
    }return 1;
}
inline SQInteger create(HSQUIRRELVM v,const std::shared_ptr<Factory>& factory,bool dynamic=false,bool stencil=false){
    const auto group=factory->group;const auto bank=factory->bank->timeline;const auto images=factory->bank->images;
    if(!group || !bank)throw std::runtime_error("Actor2D creation requires a group and loaded PAT");
    check(v,sq_createinstance(v,2));const auto self=sq_gettop(v);auto instance=std::make_shared<Instance>(v);
    auto handle=new Handle();handle->instance=instance;check(v,sq_setinstanceup(v,self,handle));sq_setreleasehook(v,self,destroy);sq_getstackobj(v,self,&instance->script);
    auto& registry=instances();registry.erase(std::remove_if(registry.begin(),registry.end(),[](const std::weak_ptr<Instance>& value){return value.expired();}),registry.end());registry.push_back(instance);
    group->group.add(instance);instance->group_source=group;instance->bind_animation(bank);instance->images=images;instance->factory=factory;
    if(dynamic || stencil){
        auto controller=std::make_shared<NativeAnimationControllerVM::Instance>(++NativeAnimationControllerVM::next_id(),dynamic,stencil);
        controller->bank=factory->bank;controller->images=images;controller->timeline=instance->animation;controller->effects=instance->effects;instance->controller=controller;instance->images.reset();
        sq_pushstring(v,"anime",-1);NativeAnimationControllerVM::push(v,controller);check(v,sq_set(v,self));
    }
    auto ptr=instance.get();instance->animation->on_key=[ptr](){ptr->select_animation();};
    auto timeline=instance->animation.get();std::weak_ptr<th155::NativeEmbeddedTracks> effectOwner=instance->effects;auto control=instance->controller.get();
    std::weak_ptr<th155::NativePatternTrails> trailOwner=instance->pattern_trails;
    instance->animation->on_take=[timeline,effectOwner,control,trailOwner](){if(control)control->reset_rectangle=true;if(auto effects=effectOwner.lock())effects->select(*timeline->selected());if(auto trails=trailOwner.lock())trails->select(*timeline->selected()->data);};
    SQFloat x,y,direction;sq_getfloat(v,3,&x);sq_getfloat(v,4,&y);sq_getfloat(v,5,&direction);instance->spawn(x,y,direction);
    if(sq_gettype(v,6)==OT_CLOSURE){sq_push(v,6);sq_push(v,self);sq_push(v,7);check(v,sq_call(v,2,SQFalse,SQTrue));sq_pop(v,1);}
    //4c1110 attaches the actor collision notification after user initialization.
    //The controller still selects/rebuilds its own geometry during that call.
    instance->collision_notifications=true;
    instance->synchronize_collision();instance->synchronize_matrix();return 1;
}
inline SQInteger create_actor(HSQUIRRELVM v){auto factory=get(v).factory.lock();if(!factory)throw std::runtime_error("Actor2D source manager is no longer available");return create(v,factory);}
inline SQInteger create_dynamic_actor(HSQUIRRELVM v){auto factory=get(v).factory.lock();if(!factory)throw std::runtime_error("Actor2D source manager is no longer available");return create(v,factory,true);}
inline SQInteger create_stencil_actor(HSQUIRRELVM v){auto factory=get(v).factory.lock();if(!factory)throw std::runtime_error("Actor2D source manager is no longer available");return create(v,factory,false,true);}
inline void shutdown(HSQUIRRELVM){auto& registry=instances();while(!registry.empty()){auto value=registry.back().lock();registry.pop_back();if(value){value->render.reset();value->unbind();}}render_slots().clear();render_sequence()=0;statics().clear();bindings().clear();NativeActorFrameVM::bindings().clear();}
inline void register_api(HSQUIRRELVM v){using NativeWorldVM::method;using NativeWorldVM::invoke;
    NativeAnimationControllerVM::actor_stencil_target()=stencil_target;
    sq_pushstring(v,"NativeDrawOrderHost",-1);sq_newtable(v);
    method(v,"Next",invoke<next_render_sequence>,1,".");method(v,"Slot",invoke<slot_order>,2,"..");sq_newslot(v,-3,SQFalse);
    sq_pushstring(v,"NativeActorHost",-1);sq_newtable(v);NativeActorFrameVM::register_class(v);sq_pushstring(v,"Actor2D",-1);sq_newclass(v,SQFalse);sq_settypetag(v,-1,&tag);
    method(v,"_get",invoke<read>,2,".s");method(v,"_set",invoke<write>,3,".s.");method(v,"Release",invoke<release>,1,".");method(v,"Update",invoke<update>,1,".");
    method(v,"SetMotion",invoke<set_motion>,3,".ii");method(v,"SetTake",invoke<set_take>,2,".i");method(v,"SetKeyFrame",invoke<set_key>,2,".i");method(v,"Warp",invoke<warp>,3,".nn");method(v,"Warp3D",invoke<warp3d>,4,".nnn");
    method(v,"SetParent",invoke<set_parent>,4,"..nn");
    method(v,"GetPoint",invoke<get_point>,3,".i.");
    method(v,"SetCollisionRotation",invoke<collision_transform<true>>,4,".nnn");method(v,"SetCollisionScaling",invoke<collision_transform<false>>,4,".nnn");
    method(v,"CreateActor2D",invoke<create_actor>,7,".ynnn..");
    method(v,"CreateActor2DDynamic",invoke<create_dynamic_actor>,7,".ynnn..");
    method(v,"CreateActor2DStencil",invoke<create_stencil_actor>,7,".ynnn..");
    method(v,"SetTaskAddSpeed",invoke<add_task<th155::NativeActorTasks::Speed,2>>,3,".nn");
    method(v,"SetTaskAddScaling",invoke<add_task<th155::NativeActorTasks::Scaling,2>>,3,".nn");
    method(v,"SetTaskAddRotation",invoke<add_task<th155::NativeActorTasks::Rotation,3>>,4,".nnn");
    method(v,"SetTaskAddColor",invoke<add_task<th155::NativeActorTasks::Color,4>>,5,".nnnn");
    method(v,"SetCallbackColorA",invoke<callback_color_alpha>,4,"..nb");
    method(v,"SetTaskAutoRotation",invoke<add_task<th155::NativeActorTasks::AutoRotation,0>>,1,".");
    method(v,"SetTaskAutoCollisionUpdate",invoke<add_task<th155::NativeActorTasks::AutoCollision,0>>,1,".");
    method(v,"RemoveTask",invoke<remove_task>,2,"..");method(v,"ClearTask",invoke<clear_tasks>,1,".");
    method(v,"GetKeyFrameData",invoke<key_frame_data>,1,".");
    method(v,"SetUpdateFunction",invoke<set_callback<0,false>>,2,"..");method(v,"SetUpdateFunctionEx",invoke<set_callback<0,true>>,3,"...");
    method(v,"SetEndTakeCallbackFunction",invoke<set_callback<1,false>>,2,"..");method(v,"SetEndTakeCallbackFunctionEx",invoke<set_callback<1,true>>,3,"...");
    method(v,"SetEndMotionCallbackFunction",invoke<set_callback<2,false>>,2,"..");method(v,"SetEndMotionCallbackFunctionEx",invoke<set_callback<2,true>>,3,"...");
    method(v,"SetContactTestCallbackFunction",invoke<set_callback<3,false>>,2,"..");method(v,"SetContactTestCallbackFunctionEx",invoke<set_callback<3,true>>,3,"...");
    method(v,"ConnectRenderSlot",invoke<render_slot>,3,"...");sq_newslot(v,-3,SQFalse);
    method(v,"Bind",invoke<bind>,4,".sii");method(v,"DefineStatic",invoke<define_static>,3,".s.");method(v,"Snapshot",invoke<snapshot>,2,".x");method(v,"LiveActors",invoke<live_actors>,1,".");method(v,"ImageInfo",invoke<image_info>,4,".xii");method(v,"CommitDraws",invoke<draw_snapshot>,1,".");sq_newslot(v,-3,SQFalse);
}
}
#endif
