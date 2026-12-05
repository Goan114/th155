#ifndef TH155_CONTACT_POINT_H
#define TH155_CONTACT_POINT_H

#include "BulletCollision/CollisionShapes/btBox2dShape.h"
#include "BulletCollision/CollisionShapes/btSphereShape.h"
#include "BulletCollision/NarrowPhaseCollision/btGjkPairDetector.h"
#include "BulletCollision/NarrowPhaseCollision/btVoronoiSimplexSolver.h"
#include "BulletCollision/NarrowPhaseCollision/btGjkEpaPenetrationDepthSolver.h"
#include "BulletCollision/NarrowPhaseCollision/btPointCollector.h"

// The retail Box2d local dimensions are PAT half-extents, z=1, margin=.1.
// Facing reflects X only. Rotating 180 degrees would also reverse Z and gives
// different EPA contact witnesses even though the projected boxes coincide.
inline bool contact_shapes(const btConvexShape* first,const btConvexShape* second,
                           float ax,float ay,float ad,float bx,float by,float bd,btVector3& point,
                           float cosine,float sine) {
    btVoronoiSimplexSolver simplex;
    btGjkEpaPenetrationDepthSolver penetration;
    btGjkPairDetector detector(first,second,&simplex,&penetration);
    btDiscreteCollisionDetectorInterface::ClosestPointInput input;
    input.m_transformA.setIdentity();input.m_transformB.setIdentity();
    if(cosine==1.0f && sine==0.0f)
        input.m_transformA.setBasis(btMatrix3x3(ad,0,0,0,1,0,0,0,1));
    else input.m_transformA.setBasis(btMatrix3x3(ad*cosine,-ad*sine,0,sine,cosine,0,0,0,1));
    input.m_transformB.setBasis(btMatrix3x3(bd,0,0,0,1,0,0,0,1));
    input.m_transformA.setOrigin(btVector3(ax,ay,0));
    input.m_transformB.setOrigin(btVector3(bx,by,0));
    btPointCollector result;
    detector.getClosestPoints(input,result,0);
    if(!result.m_hasResult || result.m_distance>1.0f)return false;
    point=result.m_pointInWorld;
    return true;
}
inline bool contact_point(float aw,float ah,float ax,float ay,float ad,
                          float bw,float bh,float bx,float by,float bd,btVector3& point,
                          float cosine=1.0f,float sine=0.0f,int aKind=0,int bKind=0) {
    btBox2dShape a(btVector3(aw,ah,1)),b(btVector3(bw,bh,1));
    a.setMargin(.1f);b.setMargin(.1f);
    if(aKind || bKind) {
        // PAT kind1 uses the retail Bullet sphere proxy (native shape type8).
        btSphereShape aCircle(aw),bCircle(bw);
        return contact_shapes(aKind?static_cast<btConvexShape*>(&aCircle):static_cast<btConvexShape*>(&a),
                              bKind?static_cast<btConvexShape*>(&bCircle):static_cast<btConvexShape*>(&b),
                              ax,ay,ad,bx,by,bd,point,cosine,sine);
    }
    return contact_shapes(&a,&b,ax,ay,ad,bx,by,bd,point,cosine,sine);
}

#endif
