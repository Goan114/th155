// Retail4c3840: first-body convex sweep and the original two-query correction.
#ifndef TH155_NATIVE_ACTOR_MOVEMENT_H
#define TH155_NATIVE_ACTOR_MOVEMENT_H
#include <cmath>
namespace th155 {
struct NativeActorSweepHit {float fraction=1,normal[3]={};};
template<class Sweep> void native_actor_resolve_movement(bool body,unsigned mask,const float* origin,float& dx,float& dy,Sweep sweep){
    if(!body || !mask)return;
    const float length=::sqrtf(dx*dx+dy*dy);if(length==0.f)return;
    const float reciprocal=1.f/length;
    float extended_x=dx*reciprocal+dx,extended_y=dy*reciprocal+dy;
    float end[]={origin[0]+extended_x,origin[1]+extended_y,origin[2]};NativeActorSweepHit hit;sweep(origin,end,hit);
    const float fraction=hit.fraction;if(fraction>=1.f)return;
    const float nx=hit.normal[0],ny=hit.normal[1];
    const float first_x=(origin[0]+extended_x*fraction)+nx,first_y=(origin[1]+extended_y*fraction)+ny;
    const float first_z=origin[2]+hit.normal[2];
    const float cross=ny*extended_x-nx*extended_y;
    float retry_x,retry_y;
    if(cross<0.f){const float factor=(fraction-1.f)*cross;retry_x=nx*factor;retry_y=(-ny)*factor;}
    else if(cross>0.f){const float factor=(1.f-fraction)*cross;retry_x=(-nx)*factor;retry_y=ny*factor;}
    else{dx=extended_x*fraction+nx;dy=extended_y*fraction+ny;return;}
    if(retry_x*retry_x+retry_y*retry_y<.001f){dx=0.f;dy=0.f;return;}
    const float contact[]={first_x,first_y,first_z};
    end[0]=first_x+retry_y;end[1]=first_y+retry_x;end[2]=first_z;
    NativeActorSweepHit second;sweep(contact,end,second);
    if(second.fraction<1.f){dx=((retry_y*second.fraction)*.9f+first_x)-origin[0];dy=((retry_x*second.fraction)*.9f+first_y)-origin[1];}
    else{dx=end[0]-origin[0];dy=end[1]-origin[1];}
}
}
#endif
