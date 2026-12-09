// Private retail diagnostic: read four actor states on the real Present thread.
// Only the swapchain Present dispatch is intercepted; no clocks,callbacks,input,
// random values,actor fields or original file bytes are replaced.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <dxgi.h>
#include <cstdio>
#include <cstring>
static_assert(_MSC_FULL_VER==190024210,"VS2015 Update3 build24210 required");
static_assert(sizeof(void*)==4,"x86 required");

namespace {
using Word=unsigned;
struct Object {Word type,value;};
constexpr Word tableType=0x0a000020,instanceType=0x0a008000,arrayType=0x08000040,integerType=0x05000002;
Word word(Word at){return *reinterpret_cast<const Word*>(at);}
Object object(Word at){return *reinterpret_cast<const Object*>(at);}
Word field(Word table,const char* name){
    const Word nodes=word(table+0x20),size=word(table+0x24),length=Word(std::strlen(name));
    if(!nodes || !size || size>16384 || (size&(size-1)))return 0;
    for(Word i=0;i<size;++i){Word at=nodes+20*i;
        if(word(at+8)==0x08000010 && word(word(at+12)+0x14)==length &&
            !std::memcmp(reinterpret_cast<const void*>(word(at+12)+0x1c),name,length))return at;
    }return 0;
}
Word table(Word owner,const char* name){Word at=field(owner,name);return at && word(at)==tableType?word(at+4):0;}
Word member(Word instance,const char* name){
    const Word cls=word(instance+0x1c),members=word(cls+0x18),slot=field(members,name);
    if(!slot || word(slot)!=integerType)return 0;
    const Word index=word(slot+4);return index>>24==2?instance+0x2c+8*(index&0xffffff):0;
}
using Present=HRESULT(STDMETHODCALLTYPE*)(IDXGISwapChain*,UINT,UINT);
Present originalPresent;void* swapTable[18];FILE* stream;
unsigned presents=0;int previousReplay=-1;
void sample(){
    ++presents;
    const Word vm=word(0x8dace4);if(!vm || word(vm+0x30)!=tableType)return;
    const Word root=word(vm+0x34),replay=table(root,"replay"),battle=table(root,"battle");
    const Word menu=table(root,"menu"),loop=table(root,"loop"),graphics=table(root,"graphics");
    if(menu && loop && graphics){
        const Word stack=field(loop,"env_stack"),pause=field(loop,"pause_count"),title=table(menu,"title");
        if(stack && word(stack)==arrayType && title && pause){
            const Word a=word(stack+4),n=word(a+0x1c),b=word(a+0x18),cursor=field(title,"cursor");
            if(n && n<16 && cursor && word(cursor)==instanceType){
                const Word val=member(word(cursor+4),"val"),active=member(word(cursor+4),"active"),fade=field(graphics,"fade_rect");
                const Word top=word(b+8*(n-1)+4),browser=table(menu,"replay_select"),vs=table(root,"vs");
                if(val && active && fade && word(fade)==instanceType){
                    const Word native=word(word(fade+4)+0x20),rs=replay?field(replay,"state"):0;
                    std::fprintf(stream,"UI %u %u %d %d %u %d %d %d %u %d\n",presents,n,int(word(pause+4)),int(word(val+4)),word(active+4),int(top==title),int(top==browser),int(top==vs),native?unsigned(*reinterpret_cast<unsigned char*>(native+0x64)):1,rs?int(word(rs+4)):-1);
                    std::fflush(stream);
                }
            }
        }
    }
    if(!replay || !battle)return;
    const Word stateSlot=field(replay,"state");if(!stateSlot || word(stateSlot)!=integerType)return;
    const int replayState=int(word(stateSlot+4));
    if(replayState!=previousReplay){std::fprintf(stream,"FLOW %u %d\n",presents,replayState);std::fflush(stream);previousReplay=replayState;}
    if(replayState!=2)return;
    const Word teamSlot=field(battle,"team"),countSlot=field(battle,"count"),battleStateSlot=field(battle,"state"),roundSlot=field(battle,"round");
    if(!teamSlot || word(teamSlot)!=arrayType || !countSlot || !battleStateSlot || !roundSlot)return;
    const Word array=word(teamSlot+4),begin=word(array+0x18),size=word(array+0x1c);if(size!=2)return;
    Word teams[2],actors[2][2],lives[2];
    for(unsigned side=0;side<2;++side){const Object team=object(begin+8*side);if(team.type!=instanceType)return;teams[side]=team.value;
        const Word life=member(team.value,"life");if(!life)return;lives[side]=word(life+4);
        for(unsigned kind=0;kind<2;++kind){const Word at=member(team.value,kind?"slave":"master");if(!at)return;
            const Object actor=object(at);if(actor.type!=instanceType)return;const Word native=word(actor.value+0x20);
            if(!native || word(native+0x74)!=actor.type || word(native+0x78)!=actor.value || !word(native+0x3c))return;
            actors[side][kind]=native;
        }
    }
    const int count=int(word(countSlot+4)),state=int(word(battleStateSlot+4)),round=int(word(roundSlot+4));
    for(unsigned side=0;side<2;++side)for(unsigned kind=0;kind<2;++kind){const Word a=actors[side][kind],ctrl=word(a+0x3c);
        std::fprintf(stream,"STATE %u %d %d %d %u %u %d %08x %08x %08x %08x %08x %d %d %d\n",
            presents,count,state,round,side,kind,int(lives[side]),word(a+0xc),word(a+0x10),word(a+0x2c),word(a+0x30),word(a+0x38),
            int(word(ctrl+0x1c)),int(word(ctrl+0x20)),int(word(ctrl+0x24)));
    }
    const char* names[]={"life","regain_life","mp","op","sp","sp_max","sp_max2","op_stop","op_stop_max","slave_ban","sp_stop","combo_count","combo_stun",
        "damage_life","mp_stop","sp2_enable","spell_active","spell_time","spell_use_count"};
    const unsigned fieldCount=sizeof(names)/sizeof(names[0]);
    for(unsigned side=0;side<2;++side){
        Word slots[19];bool valid=true;
        for(unsigned i=0;i<fieldCount;++i){slots[i]=member(teams[side],names[i]);
            if(!slots[i] || (word(slots[i])!=integerType && word(slots[i])!=0x05000004 && word(slots[i])!=0x01000008)){
                std::fprintf(stream,"TEAM_ERROR %u %d %u %s %08x\n",presents,count,side,names[i],slots[i]?word(slots[i]):0);valid=false;
            }
        }
        if(!valid)continue;
        std::fprintf(stream,"TEAM %u %d %d %d %u",presents,count,state,round,side);
        for(unsigned i=0;i<fieldCount;++i)std::fprintf(stream," %08x:%08x",word(slots[i]),word(slots[i]+4));
        std::fputc('\n',stream);
    }
    if(presents%60==0)std::fflush(stream);
}
HRESULT STDMETHODCALLTYPE observedPresent(IDXGISwapChain* chain,UINT interval,UINT flags){sample();return originalPresent(chain,interval,flags);}
DWORD WINAPI install(void*){
    if(GetModuleHandleW(nullptr)!=reinterpret_cast<HMODULE>(0x400000))return 1;
    auto chain=*reinterpret_cast<IDXGISwapChain**>(0x8daea0);if(!chain)return 2;
    if(fopen_s(&stream,"retail-replay-state.tsv","wb"))return 3;
    std::fprintf(stream,"TH155_REPLAY_STATE_V1 MSC_FULL_VER=%d fp=strict fields=present,count,state,round,side,kind,life,x,y,vx,vy,direction,motion,take,key\n",_MSC_FULL_VER);
    std::fprintf(stream,"TH155_REPLAY_TEAM_V1 fields=life,regain_life,mp,op,sp,sp_max,sp_max2,op_stop,op_stop_max,slave_ban,sp_stop,combo_count,combo_stun,damage_life,mp_stop,sp2_enable,spell_active,spell_time,spell_use_count encoding=SQ-type:raw-word\n");
    std::fflush(stream);std::memcpy(swapTable,*reinterpret_cast<void***>(chain),sizeof(swapTable));
    originalPresent=reinterpret_cast<Present>(swapTable[8]);swapTable[8]=reinterpret_cast<void*>(&observedPresent);
    InterlockedExchangePointer(reinterpret_cast<void*volatile*>(chain),swapTable);
    FILE* ready=nullptr;if(!fopen_s(&ready,"retail-state-stream.attached","wb")){std::fputs("attached\n",ready);std::fclose(ready);}return 0;
}
}
BOOL WINAPI DllMain(HINSTANCE module,DWORD reason,LPVOID){
    if(reason==DLL_PROCESS_ATTACH){DisableThreadLibraryCalls(module);HANDLE thread=CreateThread(nullptr,0,install,nullptr,0,nullptr);if(thread)CloseHandle(thread);}return TRUE;
}
