// PAT6 root attachments have a live primary matrix and no extra root pose.
// 50b940/509610 prepare the emitter context before emission and point updates.
#ifndef TH155_NATIVE_EMBEDDED_CONTEXT_H
#define TH155_NATIVE_EMBEDDED_CONTEXT_H
#include "effect_point.h"
#include "native_font_transform.h"
namespace th155 {
inline const float* native_embedded_identity(){
    static const float matrix[16]={1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1};return matrix;
}
struct NativeEmbeddedContext {
    float matrix[16];
    float randomAngles[3]={};
    bool prepared=false;
    NativeEmbeddedContext(){memcpy(matrix,native_embedded_identity(),64);}
    // Primary attachments use509610;factory bit2 samples an orientation
    // once per context and retains it independently of the parent's rotation.
    void commit(const unsigned char* source,float scale,const float* attachment,EffectRandomPool* random=nullptr){
        memcpy(matrix,attachment,64);matrix[12]=matrix[13]=matrix[14]=0;
        if(source[4]&2) {
            if(!prepared){
                const float a=random->uniform(-3.1415927410125732f,3.1415927410125732f);
                const float b=random->uniform(-3.1415927410125732f,3.1415927410125732f);
                const float sine=::sinf(a),cosine=::cosf(a);
                randomAngles[0]=cosine*180.f;
                randomAngles[1]=(::sinf(b)*sine)*180.f;
                randomAngles[2]=(-::cosf(b)*sine)*180.f;
            }
            float rotation[9];EffectMath::eulerMatrix(randomAngles,rotation);
            memcpy(matrix,native_embedded_identity(),64);
            for(unsigned r=0;r<3;++r)for(unsigned c=0;c<3;++c)matrix[4*r+c]=rotation[3*r+c];
        }else{
        const float angles[3]={EffectPoint::real(source+0xd0),EffectPoint::real(source+0xd4),EffectPoint::real(source+0xd8)};
        float squared=angles[0]*angles[0];squared=squared+angles[1]*angles[1];squared=squared+angles[2]*angles[2];
        if(squared>0.00001f){
            float rotation[9];EffectMath::eulerMatrix(angles,rotation);
            float local[16]={};for(unsigned r=0;r<3;++r)for(unsigned c=0;c<3;++c)local[4*r+c]=rotation[3*r+c];local[15]=1;
            native_font_multiply(local,matrix,matrix);
        }
        }
        const float x=EffectPoint::real(source+0xc4)*scale,y=EffectPoint::real(source+0xc8)*scale,z=EffectPoint::real(source+0xcc)*scale;
        for(unsigned c=0;c<3;++c){float value=y*attachment[4+c];value=value+x*attachment[c];value=value+z*attachment[8+c];matrix[12+c]=value+attachment[12+c];}
        prepared=true;
    }
    const float* point_frame(const unsigned char* source)const{
        return (EffectPoint::dword(source+0xec)&8)?native_embedded_identity():matrix;
    }
};
}
#endif
