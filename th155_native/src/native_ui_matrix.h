#ifndef TH155_NATIVE_UI_MATRIX_H
#define TH155_NATIVE_UI_MATRIX_H
#include "effect_math.h"
#include "native_font_transform.h"
namespace th155 {
// Matrix.SetRotation441fb0 uses the same448eb0/448fc0 quaternion path as
// the effect engine, with radians supplied directly by the menu script.
inline void native_ui_rotation(float rx,float ry,float rz,float* output) {
    const float radians[]={rx,ry,rz};float matrix[9];EffectMath::eulerMatrixRadians(radians,matrix);
    for(unsigned i=0;i<16;++i)output[i]=0;
    for(unsigned row=0;row<3;++row)for(unsigned column=0;column<3;++column)
        output[4*row+column]=matrix[3*row+column];
    output[15]=1;
}
}
#endif
