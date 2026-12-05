// Original World2D4c4a00/4c4da0:axis sweep,ghost tracking,zero gravity
// and one fixed substep per update. Collision objects remain actor-owned.
#ifndef TH155_NATIVE_WORLD_H
#define TH155_NATIVE_WORLD_H
#include <memory>
#include "BulletCollision/CollisionDispatch/btDefaultCollisionConfiguration.h"
#include "BulletCollision/CollisionDispatch/btCollisionDispatcher.h"
#include "BulletCollision/CollisionDispatch/btGhostObject.h"
#include "BulletCollision/BroadphaseCollision/btAxisSweep3.h"
#include "BulletDynamics/ConstraintSolver/btSequentialImpulseConstraintSolver.h"
#include "BulletDynamics/Dynamics/btDiscreteDynamicsWorld.h"

namespace th155 {
struct NativeDynamics : btDiscreteDynamicsWorld {
    using btDiscreteDynamicsWorld::btDiscreteDynamicsWorld;
    float local_time()const{return m_localTime;}
    float fixed_step()const{return m_fixedTimeStep;}
};
struct NativeAxisSweep : btAxisSweep3 {
    using btAxisSweep3::btAxisSweep3;
    unsigned capacity()const{return m_maxHandles;}
};
class NativeWorld {
    std::unique_ptr<btDefaultCollisionConfiguration> configuration;
    std::unique_ptr<btCollisionDispatcher> dispatcher;
    std::unique_ptr<NativeAxisSweep> broadphase;
    std::unique_ptr<btGhostPairCallback> ghosts;
    std::unique_ptr<btSequentialImpulseConstraintSolver> solver;
    std::unique_ptr<NativeDynamics> world;
public:
    ~NativeWorld(){release();}
    bool initialized()const{return bool(world);}
    NativeDynamics& dynamics(){return *world;}
    NativeAxisSweep& sweep(){return *broadphase;}
    void init(float left,float top,float,float right,float bottom,float) {
        release();configuration.reset(new btDefaultCollisionConfiguration());
        dispatcher.reset(new btCollisionDispatcher(configuration.get()));
        broadphase.reset(new NativeAxisSweep(btVector3(left-1000,top-1000,-100),btVector3(right+1000,bottom+1000,100),16384));
        ghosts.reset(new btGhostPairCallback());broadphase->getOverlappingPairCache()->setInternalGhostPairCallback(ghosts.get());
        solver.reset(new btSequentialImpulseConstraintSolver());
        world.reset(new NativeDynamics(dispatcher.get(),broadphase.get(),solver.get(),configuration.get()));
        world->setGravity(btVector3(0,0,0));
    }
    // Retail Clear4c4cb0 removes the map-owned collision table,not actors.
    // CreateCollisionByMap/RemoveCollisionByMap are not exposed yet;the map
    // table is necessarily empty. Do not remove group-owned objects here.
    void clear() {}
    void release() {
        clear();
        if(world)for(int i=world->getNumCollisionObjects()-1;i>=0;--i)world->removeCollisionObject(world->getCollisionObjectArray()[i]);
        world.reset();solver.reset();
        if(broadphase)broadphase->getOverlappingPairCache()->setInternalGhostPairCallback(nullptr);
        ghosts.reset();broadphase.reset();dispatcher.reset();configuration.reset();
    }
    int update(){return world->stepSimulation(1.f,1,1.f/60);}
};
}
#endif
