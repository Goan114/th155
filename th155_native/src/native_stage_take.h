// Stage TAK resources and the original 562f60/563070/563130 channel evaluator.
#ifndef TH155_NATIVE_STAGE_TAKE_H
#define TH155_NATIVE_STAGE_TAKE_H
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <stdexcept>
#include <string>
#include <vector>
#include <xmmintrin.h>
#include <emmintrin.h>
#include "effect_math.h"
namespace th155 {
struct NativeTakeTrack {
    unsigned dimensions=0;
    std::vector<uint32_t> times; // Includes the original UINT_MAX sentinel.
    std::vector<float> values; // Includes a duplicate final value.
    unsigned count()const{return unsigned(times.size()-1);}
};
struct NativeTakeNode {
    std::string name; int parent=-1; bool animated=false;
    std::vector<std::array<NativeTakeTrack,3>> takes;
};
struct NativeTakeResource {
    struct Take{std::string name;uint32_t index,duration;};
    std::vector<Take> takes;
    std::vector<NativeTakeNode> nodes;
};
class NativeTakeReader {
    const unsigned char* next;const unsigned char* end;
    void read(void* out,size_t bytes){if(bytes>size_t(end-next))throw std::runtime_error("Truncated stage TAK");std::memcpy(out,next,bytes);next+=bytes;}
    uint32_t word(){uint32_t value;read(&value,4);return value;}
    std::string text(){auto size=word();if(size>size_t(end-next))throw std::runtime_error("Truncated TAK name");std::string value(reinterpret_cast<const char*>(next),size);next+=size;return value;}
    NativeTakeTrack track(unsigned dimensions){
        NativeTakeTrack result;result.dimensions=dimensions;auto count=word();
        if(!count || count>size_t(end-next)/4)throw std::runtime_error("Invalid TAK key count");
        result.times.resize(size_t(count)+1);read(result.times.data(),size_t(count)*4);
        // Original55dd20/55df50 correct short intervals before resetting time0.
        for(unsigned i=1;i<count;++i)if(result.times[i]-result.times[i-1]<20)result.times[i-1]=result.times[i]-1;
        result.times[0]=0;result.times[count]=UINT32_MAX;
        if(word()!=count || size_t(count)*dimensions>size_t(end-next)/4)throw std::runtime_error("Invalid TAK value count");
        result.values.resize(size_t(count+1)*dimensions);read(result.values.data(),size_t(count)*dimensions*4);
        std::copy_n(result.values.data()+size_t(count-1)*dimensions,dimensions,result.values.data()+size_t(count)*dimensions);
        return result;
    }
    void node(NativeTakeResource& resource,int parent){
        NativeTakeNode entry;entry.name=text();entry.parent=parent;unsigned char animated;read(&animated,1);entry.animated=animated!=0;
        if(entry.animated){entry.takes.resize(resource.takes.size());for(auto& take:entry.takes){take[0]=track(3);take[1]=track(4);take[2]=track(3);}}
        int index=int(resource.nodes.size());resource.nodes.push_back(std::move(entry));auto children=word();
        for(uint32_t i=0;i<children;++i)node(resource,index);
    }
public:
    NativeTakeReader(const void* bytes,size_t size):next(static_cast<const unsigned char*>(bytes)),end(next+size){}
    NativeTakeResource parse(){
        NativeTakeResource result;auto count=word();if(!count || count>size_t(end-next)/8)throw std::runtime_error("Invalid TAK take count");
        for(uint32_t i=0;i<count;++i){NativeTakeResource::Take take;take.name=text();take.index=word();take.duration=0;result.takes.push_back(std::move(take));}
        for(auto& take:result.takes)take.duration=word();node(result,-1);
        if(next!=end)throw std::runtime_error("Trailing stage TAK bytes");return result;
    }
};
inline NativeTakeResource native_take_load(const char* filename){
    std::ifstream file(filename,std::ios::binary);if(!file)throw std::runtime_error("Missing stage TAK");
    std::vector<char> bytes((std::istreambuf_iterator<char>(file)),std::istreambuf_iterator<char>());
    return NativeTakeReader(bytes.data(),bytes.size()).parse();
}
// Original5648f0 polynomial, restricted to the nonnegative atan2 arguments
// produced by shortest-path quaternion interpolation.
inline float native_take_angle(float sine,float cosine){
    if(sine==0)return 0;if(cosine==0)return 1.5707963705062866f;
    float x=sine/cosine;bool invert=x>1.f;if(invert)x=1.f/x;
    float square=x*x,value=0.0028662257827818394f;
    value=value*square;value=value-0.016165737062692642f;
    value=value*square;value=value+0.042909614741802216f;
    value=value*square;value=value-0.07528963685035706f;
    value=value*square;value=value+0.10656263679265976f;
    value=value*square;value=value-0.14208899438381195f;
    value=value*square;value=value+0.19993551075458527f;
    value=value*square;value=value-0.33333146572113037f;
    value=value*square;value=value+1.f;value=value*x;
    return invert?1.5707963705062866f-value:value;
}
inline void native_take_slerp(const float* first,const float* second,float amount,float* out){
    __m128 a=_mm_loadu_ps(first),b=_mm_loadu_ps(second),p=_mm_mul_ps(a,b);
    __m128 s=_mm_add_ps(_mm_shuffle_ps(b,p,0x40),p);
    s=_mm_add_ps(_mm_shuffle_ps(p,s,0x30),s);
    float dot=_mm_cvtss_f32(_mm_shuffle_ps(s,s,0xaa)),sign=dot<0?-1.f:1.f,cosine=sign*dot;
    float left=1.f-amount,right=amount;
    if(cosine<0.9999899864196777f){
        float sine=_mm_cvtss_f32(_mm_sqrt_ss(_mm_set_ss(1.f-cosine*cosine))),angle=native_take_angle(sine,cosine),unused;
        EffectMath::quaternionSinCos(angle*left,left,unused);left=left/sine;
        EffectMath::quaternionSinCos(angle*right,right,unused);right=right/sine;
    }
    _mm_storeu_ps(out,_mm_add_ps(_mm_mul_ps(b,_mm_set1_ps(right*sign)),_mm_mul_ps(a,_mm_set1_ps(left))));
}
inline unsigned native_take_key(const NativeTakeTrack& track,uint32_t time){
    return unsigned(std::upper_bound(track.times.begin(),track.times.end()-1,time)-track.times.begin()-1);
}
inline void native_take_sample(const NativeTakeTrack& track,uint32_t time,float* out){
    unsigned key=native_take_key(track,time),width=track.dimensions;
    float amount=key+1>=track.count()?0.f:float(time-track.times[key])/float(track.times[key+1]-track.times[key]);
    const float* first=track.values.data()+size_t(key)*width;const float* second=first+width;
    if(width==4)native_take_slerp(first,second,amount,out);
    else for(unsigned i=0;i<3;++i)out[i]=first[i]+(second[i]-first[i])*amount;
}
// Original492ad0 shifts in32 bits, signed-divides by100, then passes unsigned
// time to564160. The separate exposed frame counter advances speed*.01.
inline uint32_t native_take_step(int speed){int32_t shifted=int32_t(uint32_t(speed)<<4);return uint32_t(shifted/100);}
inline uint32_t native_take_advance(uint32_t time,int speed,uint32_t duration){return duration?(time+native_take_step(speed))%duration:0;}
struct NativeTakePose {
    float matrix[16]={1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1};
    float position[3]={0,0,0},rotation[4]={0,0,0,1},scale[3]={1,1,1};
};
// Original564860 quaternion product, retaining its SIMD operation grouping.
inline void native_take_rotation_product(const float* local,const float* parent,float* out){
    __m128 a=_mm_loadu_ps(local),b=_mm_loadu_ps(parent),rev=_mm_shuffle_ps(a,a,0x1b);
    __m128 x=_mm_mul_ps(_mm_shuffle_ps(b,b,0),rev);rev=_mm_shuffle_ps(rev,rev,0xb1);
    __m128 z=_mm_mul_ps(_mm_shuffle_ps(rev,rev,0x1b),_mm_shuffle_ps(b,b,0xaa));
    __m128 y=_mm_mul_ps(_mm_shuffle_ps(b,b,0x55),rev);
    z=_mm_mul_ps(z,_mm_setr_ps(-1,1,1,-1));y=_mm_mul_ps(y,_mm_setr_ps(1,1,-1,-1));
    __m128 w=_mm_mul_ps(_mm_shuffle_ps(b,b,0xff),a);
    _mm_storeu_ps(out,_mm_add_ps(_mm_add_ps(z,y),_mm_add_ps(w,_mm_mul_ps(_mm_setr_ps(1,-1,1,-1),x))));
}
// Original448fc0 quaternion matrix and563320 row scaling. Explicit SIMD keeps
// the unused zero lanes and signed zeros used by the original matrix path.
inline void native_take_pose_matrix(NativeTakePose& pose,const float* translation=nullptr){
    __m128 q=_mm_loadu_ps(pose.rotation),twice=_mm_add_ps(q,q),square=_mm_mul_ps(twice,q);
    const __m128 xyz=_mm_castsi128_ps(_mm_set_epi32(0,-1,-1,-1));
    __m128 diagonal=_mm_sub_ps(_mm_setr_ps(1,1,1,0),_mm_and_ps(_mm_shuffle_ps(square,square,0xc1),xyz));
    diagonal=_mm_sub_ps(diagonal,_mm_and_ps(_mm_shuffle_ps(square,square,0xda),xyz));
    __m128 cross=_mm_mul_ps(_mm_shuffle_ps(twice,twice,0xe6),_mm_shuffle_ps(q,q,0xd0));
    __m128 qw=_mm_mul_ps(_mm_shuffle_ps(q,q,0xff),_mm_shuffle_ps(twice,twice,0xc9));
    __m128 plus=_mm_add_ps(qw,cross),minus=_mm_sub_ps(cross,qw);
    __m128 mix=_mm_shuffle_ps(plus,minus,0x49);mix=_mm_shuffle_ps(mix,mix,0x78);
    __m128 row0=_mm_shuffle_ps(diagonal,mix,0x4c);row0=_mm_shuffle_ps(row0,row0,0x78);
    __m128 row1=_mm_shuffle_ps(diagonal,mix,0xed);row1=_mm_shuffle_ps(row1,row1,0x72);
    __m128 row2=_mm_shuffle_ps(plus,minus,0xa0);row2=_mm_shuffle_ps(row2,row2,0x88);row2=_mm_shuffle_ps(row2,diagonal,0xe4);
    _mm_storeu_ps(pose.matrix,_mm_mul_ps(row0,_mm_set1_ps(pose.scale[0])));
    _mm_storeu_ps(pose.matrix+4,_mm_mul_ps(row1,_mm_set1_ps(pose.scale[1])));
    _mm_storeu_ps(pose.matrix+8,_mm_mul_ps(row2,_mm_set1_ps(pose.scale[2])));
    const float* position=translation?translation:pose.position;
    _mm_storeu_ps(pose.matrix+12,_mm_setr_ps(position[0],position[1],position[2],1));
}
inline void native_take_compose(NativeTakePose& local,const NativeTakePose& parent){
    for(unsigned i=0;i<3;++i)local.scale[i]=parent.scale[i]*local.scale[i];
    native_take_rotation_product(local.rotation,parent.rotation,local.rotation);
    __m128 position=_mm_add_ps(_mm_mul_ps(_mm_set1_ps(local.position[2]),_mm_loadu_ps(parent.matrix+8)),_mm_loadu_ps(parent.matrix+12));
    position=_mm_add_ps(position,_mm_mul_ps(_mm_set1_ps(local.position[1]),_mm_loadu_ps(parent.matrix+4)));
    position=_mm_add_ps(position,_mm_mul_ps(_mm_set1_ps(local.position[0]),_mm_loadu_ps(parent.matrix)));
    float lanes[4];_mm_storeu_ps(lanes,_mm_div_ps(position,_mm_shuffle_ps(position,position,0xff)));
    // Original retains local position in the node fields;only matrix row3
    // receives the parent-transformed position. Scale/rotation are cumulative.
    native_take_pose_matrix(local,lanes);
}
inline void native_take_pose(const NativeTakeResource& resource,unsigned take,uint32_t time,std::vector<NativeTakePose>& poses){
    poses.resize(resource.nodes.size());poses[0]=NativeTakePose();
    for(size_t i=1;i<resource.nodes.size();++i){const auto& node=resource.nodes[i];auto& pose=poses[i];const auto& parent=poses[node.parent];
        if(!node.animated){pose=parent;continue;}
        const auto& channels=node.takes.at(take);native_take_sample(channels[0],time,pose.position);native_take_sample(channels[1],time,pose.rotation);native_take_sample(channels[2],time,pose.scale);
        native_take_compose(pose,parent);
    }
}
}
#endif
