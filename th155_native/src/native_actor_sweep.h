// Retail4c3cc0: reject steep local normals and collisions with the same actor.
#ifndef TH155_NATIVE_ACTOR_SWEEP_H
#define TH155_NATIVE_ACTOR_SWEEP_H
#include "native_world.h"
#include "native_actor_movement.h"
namespace th155 {
struct NativeActorSweepCallback:btCollisionWorld::ClosestConvexResultCallback {
    const btCollisionObject& source;
    int collision_group=0;
    NativeActorSweepCallback(const btCollisionObject& object,unsigned mask):ClosestConvexResultCallback(btVector3(0,0,0),btVector3(0,0,0)),source(object){
        m_collisionFilterGroup=-1;m_collisionFilterMask=short(mask);
    }
    btScalar addSingleResult(btCollisionWorld::LocalConvexResult& hit,bool normal_world)override{
        if(::fabsf(hit.m_hitNormalLocal.z())>.5f)return 1.f;
        auto owner=hit.m_hitCollisionObject->getUserPointer();if(owner && owner==source.getUserPointer())return 1.f;
        collision_group=hit.m_hitCollisionObject->getBroadphaseHandle()->m_collisionFilterGroup;
        return ClosestConvexResultCallback::addSingleResult(hit,normal_world);
    }
};
}
#endif
