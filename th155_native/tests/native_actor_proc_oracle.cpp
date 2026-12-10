// Untouched4a2560;fixture supplies SQ stack/call and weak-lock boundaries.
#include "retail_image.h"
#include "../src/native_actor_proc_group.h"
#include <array>
#include <algorithm>
struct Value{unsigned type,value;};
struct Actor{unsigned char bytes[0x80];bool live;};
struct Node{Node* next;Node* prev;Actor* actor;void* control;};
struct Fixture{
    Node head,nodes[8];Actor actors[7];unsigned used,argc,mode,calls;
    std::vector<Value> stack;std::vector<unsigned> trace;
    void prepend(unsigned id){auto& n=nodes[used++];n={head.next,&head,&actors[id],nullptr};head.next->prev=&n;head.next=&n;}
} f;
static int get_top(void*){return int(f.argc+2);}
static int get_object(void*,int index,Value* out){*out={1,index==2?0xcafe:0x100u+unsigned(index-3)};return 0;}
static void push_object(void*,Value value){f.stack.push_back(value);}
static void* __fastcall weak_lock(void* memory,void*,void* output){auto actor=*static_cast<Actor**>(memory);auto out=static_cast<void**>(output);out[0]=actor&&actor->live?actor:nullptr;out[1]=nullptr;return output;}
static int call(void*,int nargs,int result,int error){
    f.trace.push_back(f.stack[0].value);f.trace.push_back(nargs);f.trace.push_back(result);f.trace.push_back(error);
    for(size_t i=1;i<f.stack.size();++i)f.trace.push_back(f.stack[i].value);
    const auto id=f.stack[1].value;f.stack.resize(1);++f.calls;
    if(f.calls==1 && f.mode==1)f.prepend(6);
    if(f.mode==2 && id>0 && id<6)f.actors[id-1].live=false;
    return f.mode==3?-1:0;
}
static void patch(unsigned offset,void* function){retail[offset]=0xe9;*reinterpret_cast<int*>(retail+offset+1)=int(static_cast<unsigned char*>(function)-(retail+offset+5));FlushInstructionCache(GetCurrentProcess(),retail+offset,5);}
struct NativeActor{unsigned id;explicit NativeActor(unsigned value):id(value){}};
int main(int argc,char** argv){
    static_assert(_MSC_FULL_VER==190024210,"Original compiler required");if(argc!=2 || !map_retail(argv[1]))return 2;
    patch(0x183310,reinterpret_cast<void*>(get_object));patch(0x1833f0,reinterpret_cast<void*>(get_top));patch(0x1843f0,reinterpret_cast<void*>(push_object));patch(0x181e00,reinterpret_cast<void*>(call));patch(0x5bdd0,reinterpret_cast<void*>(weak_lock));
    unsigned cases=0,words=0;
    for(unsigned mask=0;mask<64;++mask)for(unsigned extra=0;extra<13;++extra)for(unsigned mode=0;mode<4;++mode)for(unsigned duplicate=0;duplicate<2;++duplicate){
        f.used=f.calls=0;f.argc=extra;f.mode=mode;f.stack.clear();f.trace.clear();f.head={&f.head,&f.head,nullptr,nullptr};
        std::array<std::shared_ptr<NativeActor>,7> owners;th155::NativeActorProcGroup<NativeActor> native;
        for(unsigned id=0;id<7;++id){std::fill(f.actors[id].bytes,f.actors[id].bytes+0x80,0);*reinterpret_cast<Value*>(f.actors[id].bytes+0x74)={1,id};f.actors[id].live=id==6 || bool(mask&(1u<<id));owners[id]=std::make_shared<NativeActor>(id);}
        for(unsigned id=0;id<6;++id){f.prepend(id);native.add(owners[id]);}if(duplicate){f.prepend(2);native.add(owners[2]);}
        for(unsigned id=0;id<6;++id)if(!(mask&(1u<<id)))owners[id].reset();
        Node* head=&f.head;reinterpret_cast<void(__thiscall*)(void*,void*)>(retail+0xa2560)(&head,nullptr);
        std::vector<unsigned> expected;unsigned calls=0;
        native.foreach_actor([&](const std::shared_ptr<NativeActor>& a){
            const unsigned count=(std::min)(extra,10u);expected.push_back(0xcafe);expected.push_back(count+1);expected.push_back(0);expected.push_back(0);expected.push_back(a->id);
            for(unsigned j=0;j<count;++j)expected.push_back(0x100+j);++calls;
            if(calls==1 && mode==1)native.add(owners[6]);
            if(mode==2 && a->id>0 && a->id<6)owners[a->id-1].reset();
        });++cases;words+=unsigned(expected.size())+1;
        if(f.trace!=expected || f.calls!=calls){printf("proc mismatch mask%u argc%u mode%u duplicate%u nativecalls%u originalcalls%u\n",mask,extra,mode,duplicate,calls,f.calls);return 1;}
    }
    printf("{\"passed\":true,\"cases\":%u,\"word_comparisons\":%u,\"scope\":\"Untouched original4a2560;declared SQ stack/call and weak-lock fixture boundaries. Head insertion and reverse-link traversal,duplicates,expired sources,callback Add/expire,0..12 extras capped10,and ignored callback errors. Not original allocator/VM/timer/GPU or mutation Clear of active nodes.\"}\n",cases,words);return 0;
}
