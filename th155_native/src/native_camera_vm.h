// Camera matrix operations from the pinned Camera2D/Camera3D SSE paths.
#ifndef TH155_NATIVE_CAMERA_VM_H
#define TH155_NATIVE_CAMERA_VM_H
#include <squirrel.h>
#include "native_font_transform.h"
#include "effect_math.h"
namespace NativeCameraVM {
inline void identity(float* m){for(unsigned i=0;i<16;++i)m[i]=i%5==0?1.f:0.f;}
inline float field(HSQUIRRELVM v,const char* name) {
    SQFloat result;sq_pushstring(v,name,-1);sq_get(v,2);sq_getfloat(v,-1,&result);sq_pop(v,1);return result;
}
inline void matrix(HSQUIRRELVM v,const float* m) {
    sq_newarray(v,0);for(unsigned i=0;i<16;++i){sq_pushfloat(v,m[i]);sq_arrayappend(v,-2);}
}
inline SQInteger result(HSQUIRRELVM v,const float* view,const float* projection) {
    float product[16];th155::native_font_multiply(view,projection,product);sq_newarray(v,0);
    const float* list[]={view,projection,product};
    for(const float* m:list){matrix(v,m);sq_arrayappend(v,-2);}return 1;
}
inline SQInteger update2d(HSQUIRRELVM v) {
    float view[16],scale[16],ortho[16],projection[16],offset[16];identity(view);identity(scale);identity(ortho);identity(offset);
    const float left=field(v,"left"),top=field(v,"top"),right=field(v,"right"),bottom=field(v,"bottom");
    const float width=field(v,"width"),height=field(v,"height"),depth=field(v,"depth");
    float targetWidth=field(v,"render_target_width"),targetHeight=field(v,"render_target_height");
    // The native candidate's display target is the original fixed1280x720.
    if(targetWidth==0 || targetHeight==0){targetWidth=1280;targetHeight=720;}
    view[12]=-left;view[13]=-top;scale[0]=width/(right-left);scale[5]=height/(bottom-top);
    float x=1.f/targetWidth,y=-1.f/targetHeight;ortho[0]=x+x;ortho[5]=y+y;ortho[10]=1.f/depth;
    ortho[12]=-1;ortho[13]=1;ortho[14]=.5f;
    th155::native_font_multiply(scale,ortho,projection);
    x=field(v,"offset_x")/targetWidth;y=field(v,"offset_y")/targetHeight;offset[12]=x+x;offset[13]=y*-2.f;
    th155::native_font_multiply(projection,offset,projection);return result(v,view,projection);
}
inline float dot(const float* a,const float* b){float t=a[0]*b[0]+a[2]*b[2];return t+a[1]*b[1];}
inline void cross(const float* a,const float* b,float* o){o[0]=a[1]*b[2]-a[2]*b[1];o[1]=a[2]*b[0]-a[0]*b[2];o[2]=a[0]*b[1]-a[1]*b[0];}
inline SQInteger update3d(HSQUIRRELVM v) {
    const float eye[]={field(v,"eye_x"),field(v,"eye_y"),field(v,"eye_z")};
    const float up[]={field(v,"up_x"),field(v,"up_y"),field(v,"up_z")};
    float forward[]={field(v,"at_x")-eye[0],field(v,"at_y")-eye[1],field(v,"at_z")-eye[2]},right[3],vertical[3];
    EffectMath::normalize(forward[0],forward[1],forward[2]);cross(up,forward,right);EffectMath::normalize(right[0],right[1],right[2]);cross(forward,right,vertical);
    float view[16];identity(view);for(unsigned i=0;i<3;++i){view[4*i]=right[i];view[4*i+1]=vertical[i];view[4*i+2]=forward[i];}
    view[12]=-dot(right,eye);view[13]=-dot(vertical,eye);view[14]=-dot(forward,eye);
    const float width=field(v,"width"),height=field(v,"height"),nearPlane=field(v,"z_near"),farPlane=field(v,"z_far");
    float sine,cosine;EffectMath::quaternionSinCos(field(v,"fov")*.5f,sine,cosine);
    const float fy=cosine/sine,fx=fy/(width/height),z=farPlane/(farPlane-nearPlane);
    float projection[]={fx,0,0,0,0,fy,0,0,0,0,z,1,0,0,-z*nearPlane,0};
    float targetWidth=field(v,"render_target_width"),targetHeight=field(v,"render_target_height");
    if(targetWidth==0 || targetHeight==0){targetWidth=1280;targetHeight=720;}
    float scale[16],shift[16];identity(scale);identity(shift);scale[0]=width/targetWidth;scale[5]=height/targetHeight;
    th155::native_font_multiply(projection,scale,projection);
    shift[12]=(width-targetWidth)/targetWidth;shift[13]=(height-targetHeight)*(-1.f/targetHeight);
    th155::native_font_multiply(projection,shift,projection);
    float offset[16];identity(offset);offset[12]=2.f*(field(v,"offset_x")/1280.f);offset[13]=-2.f*(field(v,"offset_y")/720.f);
    th155::native_font_multiply(projection,offset,projection);return result(v,view,projection);
}
inline void register_api(HSQUIRRELVM v) {
    sq_pushstring(v,"NativeCameraHost",-1);sq_newtable(v);
    for(unsigned i=0;i<2;++i){sq_pushstring(v,i?"Update3D":"Update2D",-1);sq_newclosure(v,i?update3d:update2d,0);sq_setparamscheck(v,2,".t");sq_newslot(v,-3,SQFalse);}
    sq_newslot(v,-3,SQFalse);
}
}
#endif
