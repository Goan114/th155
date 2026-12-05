// Actor2DGroup49a920/49aeb0/49afb0/49b120/49b230..49b68c.
// The group owns actor instances;its draw/update array is a refreshed cache.
#ifndef TH155_NATIVE_ACTOR_GROUP_H
#define TH155_NATIVE_ACTOR_GROUP_H
#include <list>
#include <vector>
#include <memory>
#include <functional>
#include "native_world.h"
namespace th155 {
class NativeActorGroup;
struct NativeGroupActor {
    NativeActorGroup* group=nullptr;
    unsigned char flags=0;
    bool cached_contact=false;
    unsigned mask=0,index=0,serial=0;
    float x=0,y=0,vx=0,vy=0,movement[4]={};
    virtual ~NativeGroupActor(){}
    virtual void retain_script()=0;
    virtual void release_script()=0;
    virtual void update_actor()=0;
    virtual void move_actor(bool camera_path)=0;
    virtual void contact_actor()=0;
    virtual void release_actor()=0;
    virtual void detach_group(){group=nullptr;}
};
struct NativeGroupCamera {
    virtual ~NativeGroupCamera(){}
    virtual void offset(float x,float y)=0;
    virtual float top()=0;
    virtual float bottom()=0;
};
class NativeActorGroup {
    std::list<std::shared_ptr<NativeGroupActor>> members;
    std::vector<NativeGroupActor*> cache;
    bool dirty=false;
    static unsigned& next_serial(){static unsigned serial=0;return serial;}
    static bool active(const NativeGroupActor& a,unsigned mask){return (a.flags&1)&&(a.mask&mask);}
    static void move_actor(NativeGroupActor& a,bool camera_path){
        if(camera_path)for(float& v:a.movement)v=0;
        a.move_actor(camera_path);
    }
public:
    int update_type=1;
    unsigned update_mask=~0u;
    std::shared_ptr<NativeWorld> world;
    std::shared_ptr<NativeGroupCamera> camera;
    std::function<void()> on_move;
    ~NativeActorGroup(){release_members();}
    void release_members(){
        cache.clear();
        for(auto& a:members){a->detach_group();a->release_script();}
        members.clear();dirty=false;
    }
    void add(std::shared_ptr<NativeGroupActor> a){
        a->retain_script();a->group=this;a->serial=next_serial()++;
        members.push_back(std::move(a));dirty=true;
    }
    void mark_dirty(){dirty=true;}
    unsigned size()const{return unsigned(cache.size());}
    const std::vector<NativeGroupActor*>& cached()const{return cache;}
    unsigned pending_size()const{return unsigned(members.size());}
    void refresh(){
        if(!dirty)return;
        cache.clear();if(cache.capacity()<members.size())cache.reserve(members.size()*2+1);
        for(auto i=members.begin();i!=members.end();){
            auto& a=*i;
            if(a->flags&4){a->detach_group();a->release_script();i=members.erase(i);}
            else {a->index=unsigned(cache.size());cache.push_back(a.get());++i;}
        }
        dirty=false;
    }
    void clear(unsigned mask){
        // Retail Clear examines the current cache,not newly queued members.
        if(cache.empty())return;
        for(auto a:cache)if(a->mask&mask){a->flags=4;dirty=true;a->release_actor();}
        refresh();
    }
    void update(){
        refresh();const unsigned mask=update_mask;
        if(update_type!=1 && update_type!=2){
            const auto n=cache.size();const bool path=bool(camera);
            for(size_t i=0;i<n;++i){auto& a=*cache[i];if(!active(a,mask))continue;
                a.update_actor();if(a.flags&2)move_actor(a,path);a.contact_actor();}
        }else{
            for(size_t i=0;i<cache.size();++i)if(active(*cache[i],mask))cache[i]->update_actor();
            if(on_move)on_move();
            for(size_t i=0;i<cache.size();++i){auto& a=*cache[i];
                if(active(a,mask)&&(a.flags&2))move_actor(a,update_type==1);}
            if(update_type==2)for(size_t i=0;i<cache.size();++i)if(active(*cache[i],mask))cache[i]->contact_actor();
        }
        refresh();
    }
    void move(float dx,float dy){
        for(auto a:cache){a->x+=dx;a->y+=dy;}
        if(camera)camera->offset(dx,dy);
    }
    void loop_vertical(float period){
        if(!camera)return;
        const float lower=((camera->top()+camera->bottom())-period)*.5f,upper=lower+period;
        for(auto a:cache){if(a->y<lower)a->y+=period;else if(a->y>=upper)a->y-=period;}
    }
};
}
#endif
