// Actor2D4c2b40 and controller4ba510/4ba5e0/4b8250 collision geometry.
#ifndef TH155_NATIVE_ACTOR_COLLISION_H
#define TH155_NATIVE_ACTOR_COLLISION_H
#include "native_actor_pattern.h"
#include "native_world.h"
#include "native_actor_sweep.h"
#include "BulletCollision/CollisionShapes/btBox2dShape.h"
#include "BulletCollision/CollisionShapes/btSphereShape.h"
#include <cmath>
#include <new>
#if defined(_MSC_VER) && defined(_M_IX86)
extern "C" void __libm_sse2_sinf();
extern "C" void __libm_sse2_cosf();
#endif
namespace th155 {
// Retail762eda/7632f7 use the v140 single-precision CRT helpers.
inline void native_collision_sincos(float angle,float& sine,float& cosine){
#if defined(_MSC_VER) && defined(_M_IX86)
    __asm {movss xmm0,angle
           call __libm_sse2_cosf
           mov eax,cosine
           movss dword ptr [eax],xmm0
           movss xmm0,angle
           call __libm_sse2_sinf
           mov eax,sine
           movss dword ptr [eax],xmm0}
#else
    cosine=::cosf(angle);sine=::sinf(angle);
#endif
}
class NativeActorCollision {
public:
    struct Shape {
        BT_DECLARE_ALIGNED_ALLOCATOR();
        alignas(16) unsigned char storage[sizeof(btBox2dShape)>sizeof(btSphereShape)?sizeof(btBox2dShape):sizeof(btSphereShape)];
        btConvexShape* shape=nullptr;
        btPairCachingGhostObject object;
        btTransform local;
        btVector3 centre;
        unsigned kind=0;
        ~Shape(){if(shape)shape->~btConvexShape();}
        static btTransform pose(const ActorPatternBox& box){
            btTransform local(btMatrix3x3::getIdentity(),btVector3(box.x,box.y,0));
            if(!box.angle)return local;
            const float radians=float(std::int16_t(box.angle))*0.01745329238474369f;
            float s,c;native_collision_sincos(radians*.5f,s,c);
            const float qx=(c*0.f)*1.f+(s*1.f)*0.f,qy=(c*0.f)*0.f-(s*0.f)*1.f;
            const float qz=(s*1.f)*1.f-(c*0.f)*0.f,qw=(s*0.f)*0.f+(c*1.f)*1.f;
            //4afae0 rotates both the descriptor basis and its centre.
            return btTransform(btMatrix3x3(btQuaternion(qx,qy,qz,qw)))*local;
        }
        static btVector3 dimensions(const ActorPatternBox& box){return btVector3(box.half_width,box.half_height,box.kind?box.half_width:1.f);}
        void scale(const ActorPatternBox& box,const btVector3& value){
            shape->setLocalScaling(dimensions(box)*value);local.getOrigin()=centre*value;
        }
        void select(const ActorPatternBox& box){
            if(box.kind>1)throw std::runtime_error("unsupported Actor2D collision shape kind");
            if(shape)shape->~btConvexShape();kind=box.kind;
            if(kind)shape=new(storage)btSphereShape(1.f);else shape=new(storage)btBox2dShape(btVector3(1,1,1));
            shape->setMargin(.1f);shape->setLocalScaling(dimensions(box));
            object.setCollisionShape(shape);local=pose(box);centre=local.getOrigin();
        }
    };
    // PAT order:body,hurt,attack. Controller order:body,attack,hurt.
    std::array<std::vector<std::unique_ptr<Shape>>,3> shapes;
private:
    const ActorPatternKey* selected=nullptr;
    std::shared_ptr<NativeWorld> world;
    std::vector<btCollisionObject*> registered;
    btVector3 scaling=btVector3(1,1,1);
    btMatrix3x3 rotation=btMatrix3x3::getIdentity();
    btTransform parent=btTransform::getIdentity();
    btTransform combined()const{return btTransform(parent.getBasis()*rotation,parent.getOrigin());}
    void transform(unsigned group){const btTransform frame=group?combined():parent;for(auto& value:shapes[group])value->object.setWorldTransform(frame*value->local);}
    void remove(btCollisionObject* object){if(world && world->initialized() && object->getBroadphaseHandle())world->dynamics().removeCollisionObject(object);}
    void select(const ActorPatternKey* key,bool reselect){
        if(selected==key && !reselect)return;
        for(unsigned group=0;group<3;++group){
            auto& list=shapes[group];const size_t n=key?key->boxes[group].size():0;
            if(group==1 && n<registered.size()){
                for(size_t i=n;i<registered.size();++i)remove(registered[i]);registered.resize(n);
            }
            list.resize(n);
            for(size_t i=0;i<n;++i){if(!list[i])list[i].reset(new Shape());list[i]->select(key->boxes[group][i]);list[i]->scale(key->boxes[group][i],scaling);}
        }
        selected=key;
    }
public:
    ~NativeActorCollision(){detach();}
    void select_animation(const ActorPatternKey* key){select(key,true);for(unsigned group=0;group<3;++group)transform(group);}
    void detach(){for(auto object:registered)remove(object);registered.clear();world.reset();}
    size_t registered_size()const{return registered.size();}
    void set_scaling(float x,float y,float z){
        scaling.setValue(x,y,z);
        //4b94e0 updates attack/hurt only. Body adopts scaling on key selection.
        if(selected)for(unsigned group=1;group<3;++group){for(size_t i=0;i<shapes[group].size();++i)shapes[group][i]->scale(selected->boxes[group][i],scaling);transform(group);}
    }
    void set_rotation(float x,float y,float z){
        float sx,cx,sy,cy,sz,cz;native_collision_sincos(x,sx,cx);native_collision_sincos(y,sy,cy);native_collision_sincos(z,sz,cz);
        const float cc=cz*cx,cs=sz*cx,sc=sx*cz,ss=sz*sx;
        rotation.setValue(cz*cy,sc*sy-cs,cc*sy+sz*sx,sz*cy,ss*sy+cc,cs*sy-sc,-sy,sx*cy,cy*cx);
        transform(1);transform(2);
    }
    void synchronize(const ActorPatternKey* key,float x,float y,float direction,bool active,unsigned callback_group,std::shared_ptr<NativeWorld> target,void* owner,bool reselect=false){
        select(key,reselect);
        parent=btTransform(btMatrix3x3(direction,0,0,0,1,0,0,0,1),btVector3(x,y,0));
        for(unsigned group=0;group<3;++group){unsigned index=0;for(auto& value:shapes[group]){
            value->object.setUserPointer(owner);
            // Native userIndex carries the retail descriptor's16-bit kind/index.
            value->object.setUserIndex(int(((group==0?0u:group==1?2u:1u)<<16)|index++));
        }transform(group);}
        if(!active)target.reset();
        if(world!=target){detach();world=std::move(target);}
        if(!world)return;
        if(!world->initialized())throw std::runtime_error("Actor2D collision world is not initialized");
        auto& hurt=shapes[1];
        for(size_t i=0;i<hurt.size();++i){
            auto object=&hurt[i]->object;
            if(i<registered.size() && object->getBroadphaseHandle()){
                object->getBroadphaseHandle()->m_collisionFilterGroup=short(callback_group);
                world->dynamics().updateSingleAabb(object);
            }else{
                world->dynamics().addCollisionObject(object,short(callback_group),-1);
                if(i<registered.size())registered[i]=object;else registered.push_back(object);
            }
        }
    }
    void resolve_movement(NativeWorld* query_world,unsigned mask,float& dx,float& dy){
        if(shapes[0].empty())return;auto& body=*shapes[0].front();const auto pose=body.object.getWorldTransform();
        const float origin[]={pose.getOrigin().x(),pose.getOrigin().y(),pose.getOrigin().z()};bool prepared=false;
        native_actor_resolve_movement(true,mask,origin,dx,dy,[&](const float* from,const float* to,NativeActorSweepHit& hit){
            if(!query_world || !query_world->initialized())throw std::runtime_error("Actor2D movement requires an initialized collision world");
            if(!prepared){body.shape->setMargin(1.f);prepared=true;}
            auto start=pose,end=pose;start.setOrigin(btVector3(from[0],from[1],from[2]));end.setOrigin(btVector3(to[0],to[1],to[2]));
            NativeActorSweepCallback callback(body.object,mask);query_world->dynamics().convexSweepTest(body.shape,start,end,callback,0.f);
            hit.fraction=callback.m_closestHitFraction;
            if(hit.fraction<1.f)for(unsigned i=0;i<3;++i)hit.normal[i]=callback.m_hitNormalWorld[i];
        });
    }
    void bounds(float x,float y,float& left,float& top,float& right,float& bottom)const{
        if(shapes[0].empty()){left=right=x;top=bottom=y;return;}
        const auto& first=*shapes[0].front();btVector3 lo,hi;first.shape->getAabb(first.object.getWorldTransform(),lo,hi);
        left=lo.x();top=lo.y();right=hi.x();bottom=hi.y();
    }
};
}
#endif
