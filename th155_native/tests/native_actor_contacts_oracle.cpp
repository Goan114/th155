// Original cache/consume native algorithms;fixture supplies Bullet contacts and
// script call adapters. Original tree/list allocation uses its own frame arena.
#include "retail_image.h"
#include "../src/native_actor_contacts.h"
#include <cstdint>
#include <cstdio>
#include <cstring>
struct Actor {unsigned id,index,mask,callbackGroup,callbackMask;unsigned char flags;bool cached_contact=false,notify=true;unsigned char raw[0x100]={},controller[0x90]={},object[2][0x110]={},meta[2][16]={};void* descriptor[2][2]={};void* pairs[4]={};};
struct Witness {unsigned actor,shape,target,kind;float distance;btVector3 point;};
struct Record {unsigned actor,target;std::vector<btVector3> points;};
static Actor actors[6];static std::vector<Actor*> cache;static std::vector<Witness> witnesses;
static std::vector<unsigned> notified;static std::vector<Record> called;
static unsigned char arena[1<<20],group[0x90],world[0x24];
static unsigned checks=0;
template<class T> static T& at(void* p,unsigned off){return *reinterpret_cast<T*>(static_cast<unsigned char*>(p)+off);}
static unsigned bits(float f){unsigned v;std::memcpy(&v,&f,4);return v;}
static void jump(unsigned address,void* target){auto p=retail+address-0x400000;p[0]=0xe9;*reinterpret_cast<int*>(p+1)=static_cast<unsigned char*>(target)-(p+5);}
static unsigned identity(void* script){for(auto& a:actors)if(script==a.raw+0x74)return a.id;std::abort();}
static void __fastcall query(void*,void*,void* object,void* callback){
    using Filter=bool(__thiscall*)(void*,void*);using Add=float(__thiscall*)(void*,void*,void*,int,int,void*,int,int);auto table=*static_cast<void***>(callback);
    for(const auto& w:witnesses){auto& a=actors[w.actor];if(object!=a.object[w.shape])continue;auto& b=actors[w.target];
        unsigned char proxy[8]={};at<short>(proxy,4)=short(b.callbackGroup);at<short>(proxy,6)=-1;if(!reinterpret_cast<Filter>(table[1])(callback,proxy))continue;
        unsigned char target[0x110]={},desc[8]={},point[0x60]={};at<void*>(desc,0)=b.raw;at<unsigned short>(desc,6)=static_cast<unsigned short>(w.kind);at<void*>(target,0xfc)=desc;
        for(unsigned i=0;i<3;++i)at<float>(point,0x20+4*i)=w.point[i];at<float>(point,0x50)=w.distance;
        void* wa[]={nullptr,nullptr,object};void* wb[]={nullptr,nullptr,target};reinterpret_cast<Add>(table[2])(callback,point,wa,0,0,wb,0,0);
    }
}
static void __fastcall notify(void* closure,void*){for(auto& a:actors)if(closure==a.raw+0xbc){notified.push_back(a.id);return;}std::abort();}
static unsigned callback_kind=0x08000100;
static void* __fastcall closure_info(void*,void*,void* output){at<unsigned>(output,0)=callback_kind;at<unsigned>(output,4)=0;return output;}
static void* __fastcall closure_init(void* p,void*,void*,void*){std::memset(p,0,20);at<unsigned>(p,4)=at<unsigned>(p,12)=0x01000001;return p;}
static void __cdecl hit_record(void* attacker,void* target,void* point){Record r={identity(attacker),identity(target),{btVector3(at<float>(point,0),at<float>(point,4),at<float>(point,8))}};called.push_back(std::move(r));}
//49c860 has a custom ECX/EDX adapter with caller-popped stack arguments.
__declspec(naked) static void hit(){__asm {push ebp
    mov ebp,esp
    push dword ptr [ebp+12]
    push dword ptr [ebp+8]
    push edx
    call hit_record
    add esp,12
    mov esp,ebp
    pop ebp
    ret}}
static std::vector<Record> snapshot(){
    std::vector<Record> out;auto list=at<void*>(group,0x7c);auto head=at<void*>(list,4);
    for(auto node=at<void*>(head,0);node!=head;node=at<void*>(node,0)){
        auto entry=at<void*>(node,8);auto actor=at<void*>(entry,8);unsigned id=0;for(auto& a:actors)if(actor==a.raw)id=a.id;
        auto sentinel=at<void*>(entry,0x10);auto tree=at<void*>(sentinel,0);
        // Native std::map head.left is minimum;successor preserves index order.
        while(tree!=sentinel){Record r={id,at<unsigned>(tree,0x10),{}};auto v=at<void*>(tree,0x14);auto first=at<unsigned char*>(v,4),last=at<unsigned char*>(v,8);
            for(auto p=first;p!=last;p+=12)r.points.push_back(btVector3(at<float>(p,0),at<float>(p,4),at<float>(p,8)));out.push_back(std::move(r));
            if(!at<unsigned char>(at<void*>(tree,8),0xd)){tree=at<void*>(tree,8);while(!at<unsigned char>(at<void*>(tree,0),0xd))tree=at<void*>(tree,0);}
            else{auto parent=at<void*>(tree,4);while(!at<unsigned char>(parent,0xd)&&tree==at<void*>(parent,8)){tree=parent;parent=at<void*>(parent,4);}tree=parent;}
        }
    }return out;
}
static std::vector<Record> snapshot(const th155::NativeActorContacts<Actor>& native){std::vector<Record> out;for(const auto& e:native.entries)for(const auto& h:e.hits)out.push_back({e.actor->id,h.first,h.second});return out;}
static bool same(const std::vector<Record>& a,const std::vector<Record>& b){++checks;if(a.size()!=b.size()){printf("record count %u/%u\n",unsigned(a.size()),unsigned(b.size()));return false;}
    for(unsigned i=0;i<a.size();++i){checks+=3;if(a[i].actor!=b[i].actor||a[i].target!=b[i].target||a[i].points.size()!=b[i].points.size())return false;
        for(unsigned j=0;j<a[i].points.size();++j)for(unsigned k=0;k<3;++k){++checks;if(bits(a[i].points[j][k])!=bits(b[i].points[j][k])){printf("witness mismatch %u/%u/%u\n",i,j,k);return false;}}}return true;
}
int main(int argc,char** argv){
    static_assert(_MSC_FULL_VER==190024210,"Original compiler required");static_assert(sizeof(void*)==4,"x86 required");
    if(argc<2||argc>3||!map_retail(argv[1]))return 2;
    if(argc==3)callback_kind=std::strtoul(argv[2],nullptr,16);
    jump(0x5bf280,reinterpret_cast<void*>(query));jump(0x40b860,reinterpret_cast<void*>(notify));jump(0x441840,reinterpret_cast<void*>(closure_init));jump(0x49c860,reinterpret_cast<void*>(hit));
    void* fn_table[]={nullptr,nullptr,reinterpret_cast<void*>(closure_info)};void* fn=fn_table;
    std::uint32_t state=0x15549b69;auto next=[&](){state^=state<<13;state^=state>>17;state^=state<<5;return state;};
    using Cache=void(__thiscall*)(void*);using Consume=void(__thiscall*)(void*,unsigned,unsigned,void*,void*);
    for(unsigned trial=0;trial<512;++trial){
        std::memset(group,0,sizeof(group));std::memset(world,0,sizeof(world));at<void*>(group,0x38)=world;at<void*>(retail,0x4dad1c)=arena;
        cache.clear();witnesses.clear();std::vector<void*> pointers;
        for(unsigned i=0;i<6;++i){auto& a=actors[i];a=Actor();a.id=i+1;a.index=i;a.flags=trial<4?1:static_cast<unsigned char>(next()&7);a.mask=next();a.callbackGroup=trial<4?1u<<i:next();a.callbackMask=trial<4?~0u:next();a.notify=(i!=5);
            at<unsigned char>(a.raw,0x70)=a.flags;at<void*>(a.raw,0x3c)=a.controller;at<unsigned>(a.raw,0x84)=a.callbackGroup;at<unsigned>(a.raw,0x88)=a.callbackMask;at<unsigned>(a.raw,0xdc)=a.mask;at<unsigned>(a.raw,0xe0)=i;at<unsigned>(a.raw,0xc8)=a.notify?0x08000100:0x01000001;
            for(unsigned s=0;s<2;++s){a.descriptor[s][0]=a.raw;at<unsigned short>(a.descriptor[s],6)=1;at<void*>(a.object[s],0xfc)=a.descriptor[s];at<void*>(a.meta[s],0xc)=a.object[s];a.pairs[2*s]=a.meta[s];}
            at<void*>(a.controller,0x84)=a.pairs;at<void*>(a.controller,0x88)=a.pairs+4;cache.push_back(&a);pointers.push_back(a.raw);
        }
        const unsigned mask=trial<4?~0u:next();at<void*>(group,0x14)=pointers.data();at<unsigned>(group,0x20)=6;at<unsigned>(group,0x24)=mask;
        for(unsigned j=0;j<60;++j){const unsigned a=next()%6,t=next()%6,s=next()%2,k=j%11==0?1:2;const float d=j%13==0?1.01f:j%7==0?1.f:-.1f;const float x=float(int(next()%4096)-2048)*.03125f,y=float(int(next()%4096)-2048)*.0127f,z=float(int(next()%4096)-2048)*.03f;witnesses.push_back({a,s,t,k,d,btVector3(x,y,z)});}
        notified.clear();reinterpret_cast<Cache>(retail+0x9b690)(group);auto expected_notify=notified;
        th155::NativeActorContacts<Actor> native;std::vector<unsigned> native_notify;
        native.build(cache,mask,[&](th155::NativeActorContacts<Actor>::Entry& e){for(unsigned s=0;s<2;++s)for(const auto& w:witnesses)if(&actors[w.actor]==e.actor&&w.shape==s){auto& t=actors[w.target];if(short(t.callbackGroup)&short(e.actor->callbackMask))native.record(e,t,w.point,w.distance,w.kind);}},[&](Actor& a){if(a.notify)native_notify.push_back(a.id);});
        ++checks;if(expected_notify!=native_notify)return 1;
        for(auto& a:actors){++checks;if(at<unsigned>(a.raw,0xe8)!=unsigned(a.cached_contact))return 1;}
        if(!same(snapshot(),snapshot(native))){printf("cache trial %u\n",trial);return 1;}
        for(unsigned pass=0;pass<4;++pass){const unsigned source=pass==3?~0u:1u<<pass,target=pass==3?~0u:1u<<(pass+1);called.clear();reinterpret_cast<Consume>(retail+0x9b960)(group,source,target,nullptr,&fn);auto expected=called;std::vector<Record> got;
            if(callback_kind!=0x08000100){
                ++checks;if(!expected.empty()||!same(snapshot(),snapshot(native))){printf("unexpected callback type acceptance %08x\n",callback_kind);return 1;}
                continue;
            }
            native.consume(cache,source,target,[](const Actor& a){return a.callbackGroup;},[&](Actor& a,Actor& b,const btVector3& p){got.push_back({a.id,b.id,{p}});});
            if(!same(expected,got)||!same(snapshot(),snapshot(native))){printf("consume trial %u/pass%u\n",trial,pass);return 1;}
        }
    }
    printf("{\"passed\":true,\"cache_trials\":512,\"consume_passes\":2048,\"exact_comparisons\":%u,\"scope\":\"Original49b690/49a540/49b960 tree/list cache and mask consumption,points/averaging,notification order. Fixture supplies Bullet witnesses,frame arena backing and script call adapters;no original Bullet world or VM callback execution.\"}\n",checks);return 0;
}
