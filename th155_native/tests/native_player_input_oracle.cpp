// Execute the pinned retail native input routines in a private mapped image.
// No game startup, GPU, Present timing or fighter simulation is exercised.
#include "retail_image.h"
#include "../src/native_player_input.h"
#include <array>
#include <cstdint>
static_assert(_MSC_FULL_VER==190024210 && sizeof(void*)==4,"Original compiler and x86 required");
typedef void*(__thiscall* Constructor)(void*);
typedef void(__thiscall* Method)(void*);
typedef void(__thiscall* Assign)(void*,const th155::NativeDeviceMapping*);
struct RetailSingle {
    __declspec(align(16)) unsigned char bytes[0x148];
    RetailSingle(){std::memset(bytes,0,sizeof(bytes));reinterpret_cast<Constructor>(retail+0x168340)(bytes);}
    void assign(const th155::NativeDeviceMapping& m){reinterpret_cast<Assign>(retail+0x1683b0)(bytes,&m);}
    void update(){reinterpret_cast<Method>(retail+0x168510)(bytes);}
    void clear(){reinterpret_cast<Method>(retail+0x168940)(bytes);}
    void lock(){reinterpret_cast<Method>(retail+0x168960)(bytes);}
    const unsigned* words()const{return reinterpret_cast<const unsigned*>(bytes+4);}
};
unsigned comparisons=0,updates=0;
bool equal(const char* name,unsigned step,const void* expected,const void* actual,unsigned words){
    const unsigned* a=static_cast<const unsigned*>(expected),*b=static_cast<const unsigned*>(actual);
    for(unsigned i=0;i<words;++i){if(a[i]!=b[i]){printf("mismatch %s step%u word%u retail=%08x native=%08x\n",name,step,i,a[i],b[i]);return false;}++comparisons;}return true;
}
int main(int argc,char** argv){
    if(argc!=2 || !map_retail(argv[1]))return 2;
    th155::NativeDeviceMapping mapping,originalMapping;
    reinterpret_cast<Constructor>(retail+0x6a2a0)(&originalMapping);
    if(!equal("mapping",0,&originalMapping,&mapping,21))return 1;
    th155::NativeRawInput raw;raw.active=true;raw.pads.resize(2);
    *(unsigned char*)(retail+0x4dad2f)=2;
    *(th155::NativePadState**)(retail+0x4db628)=raw.pads.data();
    RetailSingle original[3];
    std::shared_ptr<th155::NativeSingleInput> current[3];
    for(unsigned i=0;i<3;++i)current[i]=std::make_shared<th155::NativeSingleInput>();
    const int buttons[]={44,45,46,30,31,32,33,34,35,36,1,257};
    for(unsigned i=0;i<3;++i){
        mapping=th155::NativeDeviceMapping();mapping.value[0]=int(i)-1;
        mapping.value[1]=i?516:200;mapping.value[2]=i?513:208;
        mapping.value[3]=i?515:203;mapping.value[4]=i?512:205;
        for(unsigned j=0;j<12;++j)mapping.value[9+j]=i?int(j):buttons[j];
        if(i){mapping.value[5]=256;mapping.value[6]=257;mapping.value[7]=260;mapping.value[8]=263;}
        original[i].assign(mapping);current[i]->assign(mapping,2);
        if(!equal("assigned mapping",i,original[i].bytes+0xe8,&current[i]->mapping,21))return 1;
    }
    // Supply the wrapper's normal source vector and shared-owner list without
    // calling the retail allocator. Update/Clear/Lock themselves remain retail.
    __declspec(align(16)) unsigned char multi[0xe0]={};
    reinterpret_cast<Constructor>(retail+0x167fc0)(multi);
    *(void**)multi=retail+0x445360;
    struct Node{Node* next;Node* previous;void* object;};
    Node head,nodes[3];head.next=nodes;head.previous=nodes+2;head.object=nullptr;
    void* sources[3];th155::NativeMultiInput merged;
    for(unsigned i=0;i<3;++i){nodes[i].previous=i?nodes+i-1:&head;nodes[i].next=i<2?nodes+i+1:&head;nodes[i].object=original[i].bytes;sources[i]=original[i].bytes;merged.append(current[i]);}
    *(void***)(multi+0x94)=sources;*(void***)(multi+0x98)=sources+3;*(void***)(multi+0x9c)=sources+3;*(int*)(multi+0xa0)=3;*(void**)(multi+0xd8)=&head;
    std::uint32_t random=0x1552015;
    const int boundary[]={-1001,-1000,-501,-500,-1,0,1,500,501,1000,1001};
    for(unsigned frame=0;frame<240;++frame){
        std::memset(raw.keys,0,256);std::memset(raw.pads.data(),0,2*sizeof(th155::NativePadState));
        auto next=[&](){random=1664525u*random+1013904223u;return random;};
        if(frame>=8 && frame<32){raw.keys[203]=128;raw.keys[200]=128;raw.keys[44]=128;if(frame>=16){raw.keys[205]=128;raw.keys[208]=128;}}
        else if(frame>=40){for(unsigned k=0;k<256;++k)if((next()&31)==0)raw.keys[k]=128;}
        for(auto& pad:raw.pads){for(auto& axis:pad.axis)axis=boundary[next()%11];for(auto& button:pad.buttons)button=(next()&3)==0?128:0;}
        if(frame<8)std::memset(raw.pads.data(),0,2*sizeof(th155::NativePadState));
        std::memcpy(retail+0x4daf00,raw.keys,256);
        if(frame==12 || frame==50 || frame==130){reinterpret_cast<Method>(retail+0x168310)(multi);merged.lock();}
        if(frame==24 || frame==100){reinterpret_cast<Method>(retail+0x6f3b0)(multi);merged.clear();}
        if(frame==60 || frame==80 || frame==120){
            mapping=th155::NativeDeviceMapping();mapping.value[0]=frame==60?5:frame==80?-2:-1;
            mapping.value[9]=44;original[0].assign(mapping);current[0]->assign(mapping,2);
            if(!equal("reassigned mapping",frame,original[0].bytes+0xe8,&current[0]->mapping,21))return 1;
        }
        reinterpret_cast<Method>(retail+0x6f360)(multi);merged.update(raw);++updates;
        for(unsigned i=0;i<3;++i){
            if(!equal("single",frame,original[i].words(),&current[i]->data,36))return 1;
            if(!equal("lock mask",frame,original[i].bytes+0x13c,&current[i]->lock_mask,1))return 1;
        }
        if(!equal("multi",frame,multi+4,&merged.data,36)||!equal("last device",frame,multi+0xa4,&merged.device,1))return 1;
    }
    printf("{\"passed\":true,\"updates\":%u,\"exact_word_comparisons\":%u,\"single_devices\":3,\"scope\":\"retail native input components;manual multi source ownership fixture;no GPU or game timing\"}\n",updates,comparisons);
}
