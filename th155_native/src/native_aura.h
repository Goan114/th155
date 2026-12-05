#ifndef TH155_NATIVE_AURA_H
#define TH155_NATIVE_AURA_H
namespace th155 {
// Aura4a5c30/4a5da0/4a5f40:current actor geometry,scaled concentric
// copies,independent tint andadditive material. No history orrandom draws.
struct NativeAura {
    int extent,spacing,speed,phase;
    float scale,alpha;
    NativeAura(int n,int interval,int velocity):extent(n),spacing(interval<1?1:interval),speed(velocity),phase(0),scale(1),alpha(1){}
    void advance(){phase-=speed;if(phase<0)phase=spacing+phase;else if(phase>=spacing)phase-=spacing;}
    void parameters(int index,float* output)const{
        const float inverse=1.f/float(extent),at=float(index);
        float opacity=at*alpha;opacity=opacity*inverse;
        float difference=scale-1.f;difference=difference*at;difference=difference*inverse;
        output[0]=scale-difference;output[1]=opacity;
    }
};
}
#endif
