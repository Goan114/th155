// Actor2D4c0db0/4c1110/4c15d0/4c1610/4c2890 scalar and pose state.
#ifndef TH155_NATIVE_ACTOR_STATE_H
#define TH155_NATIVE_ACTOR_STATE_H
#include "native_actor_group.h"
#include "native_actor_timeline.h"
#include "native_ui_matrix.h"
namespace th155 {
inline bool native_actor_set_active(unsigned char& flags,bool value){const bool changed=bool(flags&1)!=value;if(changed)flags=value?static_cast<unsigned char>(flags|1):static_cast<unsigned char>(flags&~1u);return changed;}
struct NativeActorState:NativeGroupActor {
    unsigned id;
    float z=0,left=0,top=0,right=0,bottom=0,direction=1;
    float ox=0,oy=0,sx=1,sy=1,sz=1,rx=0,ry=0,rz=0;
    unsigned collisionGroup=0,collisionMask=0,callbackGroup=0,callbackMask=0;
    float red=1,green=1,blue=1,alpha=1;
    int shader=0;
    bool render_visible=true; // Retail Actor2D+44;separate from flags+70.
    float matrix[16]={1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1};
    std::shared_ptr<NativeActorTimeline> animation;
    NativeActorState* parent=nullptr;
    std::list<NativeActorState*> children;
    std::list<NativeActorState*>::iterator parent_link;
    float parent_x=0,parent_y=0;
    static unsigned& next_id(){static unsigned id=0;return id;}
    NativeActorState():id(++next_id()){flags=1;mask=~0u;}
    ~NativeActorState(){clear_family();}
    virtual void synchronize_collision()=0;
    virtual void synchronize_effects(){}
    void empty_collision_bounds(){right=left=x;top=bottom=y;}
    void bind_animation(std::shared_ptr<const NativeActorTimelineBank> bank){animation.reset(new NativeActorTimeline(std::move(bank)));}
    void spawn(float px,float py,float dir){x=left=right=px;y=top=bottom=py;direction=dir;}
    void clear_family(){
        if(parent){parent->children.erase(parent_link);parent=nullptr;}
        for(auto child:children)child->parent=nullptr;
        children.clear();
    }
    void set_parent(NativeActorState* value,float dx,float dy){
        if(parent){parent->children.erase(parent_link);parent=nullptr;}
        if(!value)return;
        parent=value;value->children.push_front(this);parent_link=value->children.begin();parent_x=dx;parent_y=dy;
        // Retail495d10/495d14 adds dx to both axes on initial attachment.
        x=value->x+dx;y=value->y+dx;synchronize_collision();synchronize_matrix();
    }
    void move_children(){
        for(auto child:children){
            child->parent_x=child->parent_x+child->vx;child->parent_y=child->parent_y+child->vy;
            child->x=x+child->parent_x;child->y=y+child->parent_y;
            child->synchronize_collision();child->synchronize_matrix();child->move_children();
        }
    }
    void move_unobstructed(bool camera_path){
        if(parent)return;
        if(camera_path && vx==0.f && vy==0.f){move_children();synchronize_matrix();return;}
        x=x+vx;y=y+vy;move_children();synchronize_collision();synchronize_matrix();
    }
    void synchronize_matrix(){
        float rotation[16];native_ui_rotation(rx,ry,rz*direction,rotation);
        float local[]={sx*direction,0,0,0,0,sy,0,0,0,0,sz*direction,0,0.f-ox,0.f-oy,0,1};
        native_font_multiply(local,rotation,matrix);
        matrix[12]=(x+ox)+matrix[12];matrix[13]=(y+oy)+matrix[13];matrix[14]=z+matrix[14];
        synchronize_effects();
    }
    void warp(float px,float py){x=px;y=py;synchronize_collision();synchronize_matrix();}
    void warp(float px,float py,float pz){x=px;y=py;z=pz;synchronize_collision();synchronize_matrix();}
    float* scalar(const char* name){
        struct Field{const char* name;float NativeActorState::*member;unsigned hit_index;};
        static const Field fields[]={
            {"x",&NativeActorState::x},{"y",&NativeActorState::y},{"z",&NativeActorState::z},
            {"vx",&NativeActorState::vx},{"vy",&NativeActorState::vy},{"direction",&NativeActorState::direction},
            {"left",&NativeActorState::left},{"top",&NativeActorState::top},{"right",&NativeActorState::right},{"bottom",&NativeActorState::bottom},
            {"ox",&NativeActorState::ox},{"oy",&NativeActorState::oy},{"sx",&NativeActorState::sx},{"sy",&NativeActorState::sy},{"sz",&NativeActorState::sz},
            {"rx",&NativeActorState::rx},{"ry",&NativeActorState::ry},{"rz",&NativeActorState::rz},
            {"hitLeft",nullptr,0},{"hitTop",nullptr,1},{"hitRight",nullptr,2},{"hitBottom",nullptr,3},
            {"red",&NativeActorState::red},{"green",&NativeActorState::green},{"blue",&NativeActorState::blue},{"alpha",&NativeActorState::alpha}};
        for(const auto& field:fields)if(!std::strcmp(name,field.name))return field.member?&(this->*field.member):movement+field.hit_index;return nullptr;
    }
    unsigned* integer(const char* name){
        if(!std::strcmp(name,"id"))return &id;if(!std::strcmp(name,"group"))return &mask;
        if(!std::strcmp(name,"collisionGroup"))return &collisionGroup;if(!std::strcmp(name,"collisionMask"))return &collisionMask;
        if(!std::strcmp(name,"callbackGroup"))return &callbackGroup;if(!std::strcmp(name,"callbackMask"))return &callbackMask;return nullptr;
    }
};
}
#endif
