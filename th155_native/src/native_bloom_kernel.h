#ifndef TH155_NATIVE_BLOOM_KERNEL_H
#define TH155_NATIVE_BLOOM_KERNEL_H
#include <cmath>
#include <xmmintrin.h>

namespace th155 {
// InitBloom 45e652..45e746: binary32 exp, sequential doubled sum, then
// one Newton refinement of RCPPS. Keep its operation order before normalizing.
inline void native_bloom_kernel(float variance,float (&weights)[8]) {
    const float inverse=1.f/variance;float total=0;
    for(int i=0;i<8;++i) {
        float x=float(i);x=x+x;x=x+1;x=x*x;x=x*-.5f;x=x*inverse;
        weights[i]=std::exp(x);total=total+(weights[i]+weights[i]);
    }
    const __m128 sum=_mm_set1_ps(total);__m128 reciprocal=_mm_rcp_ps(sum);
    __m128 product=_mm_mul_ps(reciprocal,reciprocal);
    product=_mm_mul_ps(product,sum);
    reciprocal=_mm_sub_ps(_mm_add_ps(reciprocal,reciprocal),product);
    for(int i=0;i<8;i+=4)_mm_storeu_ps(weights+i,_mm_mul_ps(_mm_loadu_ps(weights+i),reciprocal));
}
}
#endif
