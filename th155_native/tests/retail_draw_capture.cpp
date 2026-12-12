// Diagnostic only: attach to an isolated, pinned retail process after pausing.
// Clone its COM tables, forward every draw unchanged, and read back one frame.
// This tool never belongs to the reconstructed game's runtime.
#include <windows.h>
#include <d3d11.h>
#include <d3d11_1.h>
#include <dxgi.h>
#include <tlhelp32.h>
#include <intrin.h>
#include <stdio.h>
#include <vector>
#include <map>
#include <string>
#include <algorithm>

#ifdef CAPTURE_DLL
template<class T> struct Com {T* p;Com():p(0){}~Com(){if(p)p->Release();}T* operator->(){return p;}};
typedef void (STDMETHODCALLTYPE *DrawIndexedFn)(ID3D11DeviceContext*,UINT,UINT,INT);
typedef void (STDMETHODCALLTYPE *DrawFn)(ID3D11DeviceContext*,UINT,UINT);
typedef HRESULT (STDMETHODCALLTYPE *PresentFn)(IDXGISwapChain*,UINT,UINT);
static DrawIndexedFn realIndexed;
static DrawFn realDraw;
static PresentFn realPresent;
static void* contextTable[134]; // Base context plus all Context1 methods.
static void* swapTable[18];
static ID3D11Device* device;
static FILE* logFile;
static std::string output;
static unsigned drawNumber,resourceNumber;
static unsigned fontDraws,particleDraws;
static bool captureFullscreen,captureParticles;
static bool uiPrefixReadback[256];
static std::map<ID3D11Resource*,unsigned> textures;
static bool capturing;
static bool captureCompact;
static bool captureBackground,backgroundDraw,backgroundRead,previousStageMesh;
static unsigned mesaSetupDraw=~0u;
static FILE* packedConstants;
static bool captureDefaultTextures;
static unsigned presentTraceCount;
struct RandomTrace {unsigned thread,caller,generator,index,cursor,low,high;};
#ifdef TH155_UI_PRESENT_TRACE
// One continuous trace across a local match, including both menu visits.
static const unsigned randomCapacity=262144,presentCapacity=16384;
#else
static const unsigned randomCapacity=65536,presentCapacity=2048;
#endif
static RandomTrace randomTrace[randomCapacity];static volatile LONG randomTraceCount;
static bool effectVertices;
static bool battleRandom;static unsigned randomPresent;
static unsigned effectMasks[8192];
static bool deferredRandomWindow,randomWindowActive=true;
struct RandomConsumer {unsigned present,point,emitter,root,identity,slot,phase,age,stage,savedEdi,savedEsi,rawReturn;};
static RandomConsumer randomConsumers[randomCapacity];static bool captureRandomConsumers;
static bool consumer_owner(RandomConsumer& row,unsigned point,unsigned emitter,unsigned stage) {
    if(point)emitter=*(unsigned*)(point+4);
    if(!emitter)return false;
    const unsigned kind=*(unsigned*)emitter;
    if(kind!=0x848874 && kind!=0x848c5c)return false;
    row.point=point;row.emitter=emitter;row.stage=stage;
    row.root=*(unsigned*)(emitter+0x10);row.identity=*(unsigned*)(row.root+8);
    row.slot=point?(point-*(unsigned*)(emitter+(kind==0x848874?0x16c:0x168)))/(kind==0x848874?0x210:0x150):0xffffffff;
    if(point){row.phase=*(unsigned char*)(point+12);row.age=*(unsigned*)(point+0x10);}
    return true;
}
static RandomConsumer random_consumer(unsigned* frame,unsigned rawReturn) {
    RandomConsumer row={};row.present=battleRandom?randomPresent:presentTraceCount;row.rawReturn=rawReturn;
    unsigned* initial=frame;
    const unsigned low=__readfsdword(8),high=__readfsdword(4);
    // Only identified point/spark methods have interpreted local slots.
    // Unknown/omitted frames remain unassigned rather than guessing an owner.
    __try {
        if(rawReturn==0x4e9884){row.savedEdi=frame[-7];row.savedEsi=frame[-6];}
        else if(rawReturn==0x4e9980){row.savedEdi=frame[-9];row.savedEsi=frame[-8];}
        if(rawReturn>=0x50c020 && rawReturn<0x50cccb && consumer_owner(row,frame[-20],0,1))return row;
        if(frame[1]==0x50b7a2 && consumer_owner(row,0,*(unsigned*)(row.savedEsi+4),4))return row;
        if(frame[1]==0x50ba14 && consumer_owner(row,0,*(unsigned*)(row.savedEdi+4),5))return row;
        for(unsigned depth=0;depth<12;++depth) {
            unsigned at=unsigned(frame);if(at<low+0x60 || at+8>high)break;
            unsigned parent=frame[0],caller=frame[1];if(parent<=at || parent+8>high)break;
            unsigned point=0,stage=0;
            if(caller>=0x50c020 && caller<0x50cccb){point=*(unsigned*)(parent-0x50);stage=1;}
            else if(caller>=0x4fe510 && caller<0x4fe9c0){point=*(unsigned*)(parent-0x24);stage=1;}
            else if(caller>=0x50cd40 && caller<0x50d760){point=frame==initial?row.savedEdi:*(unsigned*)(parent-0x24);stage=2;}
            else if(caller==0x50b383 || caller==0x50b3a4 || caller==0x50b3c8){point=frame[-5];stage=3;}
            if(point) {
                if(consumer_owner(row,point,0,stage))break;
            }
            frame=(unsigned*)parent;
        }
    } __except(EXCEPTION_EXECUTE_HANDLER) {row.point=row.emitter=row.root=row.identity=row.slot=row.phase=row.age=row.stage=0;}
    return row;
}
typedef unsigned __int64(__thiscall* RandomNext)(void*);
static RandomNext originalRandomNext;
static unsigned __int64 __fastcall trace_random_next(void* object,void*) {
    if(!randomWindowActive)return originalRandomNext(object);
    unsigned* frame;__asm {mov frame,ebp}
    unsigned parent=frame?frame[0]:0,caller=parent?((unsigned*)parent)[1]:0;
    unsigned state=*(unsigned*)((char*)object+4),index=*(unsigned*)(state+2496);
    LONG slot=InterlockedIncrement(&randomTraceCount)-1;
    unsigned cursor=(*(unsigned char**)0x8db0c4)[12];
    if(captureRandomConsumers && unsigned(slot)<randomCapacity)randomConsumers[slot]=random_consumer((unsigned*)parent,frame[1]);
    unsigned __int64 value=originalRandomNext(object);
    if(unsigned(slot)<randomCapacity)randomTrace[slot]={GetCurrentThreadId(),caller,state,index,cursor,unsigned(value),unsigned(value>>32)};
    return value;
}
struct CaptureWord {std::string label;unsigned address;};
static std::vector<CaptureWord> captureWords;
static unsigned earlyMenuTable;
static bool captureTimeline;
static bool serialEffects;
static unsigned serialPrevious;
struct PresentTrace {unsigned valid,words[8];float emitterClock;unsigned rootsA,rootsB,poolCursor,types[8];};
static PresentTrace presentTrace[presentCapacity];
struct TaskNode {unsigned type,value,hash,next;char key[48];};
struct TaskLayout {unsigned present,async,capacity,used,firstFree,cursor;TaskNode nodes[64];};
static TaskLayout taskLayouts[128];static unsigned taskLayoutCount,taskOverflow,taskHashes[2],earlyLoopTable;
static bool captureTasks;
struct ScriptClockRead {unsigned present,time,role,callerProto,opTable,depth;};
static ScriptClockRead scriptClockReads[16384];static unsigned scriptClockCount,scriptClockOverflow;
static bool traceScriptClock,scriptClockInstalled;static unsigned scriptOpTable,scriptOpUpdate,scriptOpInitialize;
typedef int(__cdecl* ScriptClockFn)(void*);static ScriptClockFn originalScriptClock;
// Explicit fixed-input experiment, confined to the isolated original process.
// Real effect callbacks, task tables, worker dispatch and draws stay untouched.
static bool fixedStartup,controlReady;
static unsigned controlSeed,controlStep,controlClock=1000,controlCalls,controlBoundPresent;
static bool controlTitleStarted;static unsigned controlTitleOrigin;
static char controlOutput[MAX_PATH];
#ifdef TH155_BLOOM_TRACE
#include "bloom_trace_capture.h"
#endif

static void save(const char* name,const void* bytes,size_t size) {
    if(packedConstants){unsigned index=0;char expected[64];
        if(sscanf_s(name,"draw-%u",&index)==1){sprintf_s(expected,"draw-%03u-vs0.bin",index);
            if(!strcmp(name,expected)){unsigned header[]={index,unsigned(size)};fwrite(header,4,2,packedConstants);fwrite(bytes,1,size,packedConstants);return;}}
    }
    FILE* f=0;std::string path=output+"/"+name;
    if(!fopen_s(&f,path.c_str(),"wb")){fwrite(bytes,1,size,f);fclose(f);}
}
// Optional bounded RNG observation starts only at a completed Present. Copy
// the actual generator states and identities; never reseed or advance them.
static void load_words();
static void save_words(const char* name);
static void arm_random_window() {
    if(!deferredRandomWindow || randomWindowActive)return;
    FILE* request=0;if(fopen_s(&request,"draw-capture.random-arm","rb"))return;
    char path[MAX_PATH]={};fgets(path,sizeof path,request);fclose(request);
    DeleteFileA("draw-capture.random-arm");path[strcspn(path,"\r\n")]=0;
    std::string previous=output;output=path;CreateDirectoryA(path,0);
    unsigned* pool=*(unsigned**)0x8db0c4;unsigned count=(pool[1]-pool[0])/4;
    std::vector<unsigned char> bytes;
    auto append=[&](const void* p,unsigned n){const unsigned char* b=(const unsigned char*)p;bytes.insert(bytes.end(),b,b+n);};
    append("TH155RNB",8);append(&count,4);unsigned cursor=((unsigned char*)pool)[12];
    append(&cursor,4);append(&presentTraceCount,4);
    for(unsigned i=0;i<count;++i) {
        unsigned slot=((unsigned*)pool[0])[i],wrapper=*(unsigned*)(slot+4),state=*(unsigned*)(wrapper+4);
        append(&state,4);append((void*)state,2500);
    }
    save("random-begin.bin",bytes.data(),bytes.size());
    load_words();save_words("random-begin-state.txt");output=previous;
    randomWindowActive=true;
}
// Optional diagnostic addresses are discovered read-only in the same private
// process before capture. Sample both Present boundaries on the render thread.
static void load_words() {
    captureWords.clear();FILE* file=0;
    if(fopen_s(&file,"draw-capture-addresses.txt","rb"))return;
    char label[128];unsigned address;
    while(fscanf_s(file,"%127s %x",label,unsigned(sizeof(label)),&address)==2)
        captureWords.push_back({label,address});
    fclose(file);
}
static void save_words(const char* name) {
    if(captureWords.empty())return;
    std::string text;char line[192];
    for(const auto& word:captureWords) {
        sprintf_s(line,"%s %08x\n",word.label.c_str(),*(volatile unsigned*)word.address);text+=line;
    }
    save(name,text.data(),text.size());
}
// The Python observer can find menu during module loading, before op.begin
// and op.current exist. Resolve their slots on the Present thread once the
// title is initialized; this avoids losing its first frames to polling lag.
static unsigned table_field(unsigned table,const char* name) {
    unsigned* nodes=*(unsigned**)(table+0x20),count=*(unsigned*)(table+0x24);
    if(!nodes || !count || count>16384 || (count&(count-1)))return 0;
    const unsigned length=unsigned(strlen(name));
    for(unsigned i=0;i<count;++i) {
        unsigned* node=nodes+5*i;
        if(node[2]==0x08000010 && *(unsigned*)(node[3]+0x14)==length &&
           !memcmp((void*)(node[3]+0x1c),name,length))return unsigned(node);
    }
    return 0;
}
static unsigned table_value(unsigned table,const char* name) {
    unsigned slot=table_field(table,name);
    return slot && *(unsigned*)slot==0x0a000020?*(unsigned*)(slot+4):0;
}
static unsigned script_root() {
    unsigned vm=*(unsigned*)0x8dace4;
    return vm && *(unsigned*)(vm+0x30)==0x0a000020?*(unsigned*)(vm+0x34):0;
}
// Controlled bg46 fixture only. Exchange the two existing callbacks at a
// Present boundary. Switch installs UpdateMain itself on its first call.
// Swapping the two owned references preserves the VM reference counts.
static bool stageSwitchRequested=false,stageSwitchArmed=false;
static void arm_stage_switch(){
    unsigned root=script_root();if(!root)return;
    unsigned stage=table_value(root,"stage");if(!stage)return;
    unsigned bg=table_value(stage,"background");if(!bg)return;
    unsigned id=table_field(bg,"id"),count=table_field(bg,"count");
    if(!id || !count || *(unsigned*)(id+4)!=46 || *(unsigned*)(count+4)!=0)return;
    unsigned update=table_field(bg,"Update"),start=table_field(bg,"Switch"),main=table_field(bg,"UpdateMain");
    if(!update || !start || !main || *(unsigned*)update!=0x08000100 || *(unsigned*)start!=0x08000100 || *(unsigned*)main!=0x08000100)return;
    std::swap(*(unsigned*)(update+4),*(unsigned*)(start+4));
    stageSwitchArmed=true;
}
static void resolve_script_clock_roles() {
    if(scriptOpUpdate && scriptOpInitialize)return;
    unsigned root=script_root();if(!root)return;
    unsigned menu=table_value(root,"menu");if(!menu)return;
    unsigned title=table_value(menu,"title");if(!title)return;
    unsigned op=table_value(title,"op");if(!op)return;scriptOpTable=op;
    auto proto=[&](const char* name) {
        unsigned slot=table_field(op,name);
        return slot && *(unsigned*)slot==0x08000100?*(unsigned*)(*(unsigned*)(slot+4)+0x20):0;
    };
    scriptOpUpdate=proto("Update");scriptOpInitialize=proto("Initialize");
}
static int __cdecl observed_script_time(void* pointer) {
    int result=originalScriptClock(pointer);
    if(scriptClockCount>=16384){scriptClockOverflow=1;return result;}
    resolve_script_clock_roles();ScriptClockRead row={};row.present=presentTraceCount;row.opTable=scriptOpTable;
    // The stack offsets are independently confirmed by retail Push(592cb0):
    // values+18, top+24. VM root+30 also matches the production x86 VM layout.
    __try {
        unsigned vm=unsigned(pointer),stack=*(unsigned*)(vm+0x18),top=*(unsigned*)(vm+0x24);
        if(!top || *(unsigned*)(stack+(top-1)*8)!=0x05000002){scriptClockOverflow|=2;return result;}
        row.time=*(unsigned*)(stack+(top-1)*8+4);
        unsigned calls=*(unsigned*)(vm+0x60),depth=*(unsigned*)(vm+0x64);row.depth=depth;
        if(depth>128){scriptClockOverflow|=4;return result;}
        for(unsigned i=depth;i>0;--i) {
            unsigned ci=calls+(i-1)*0x2c;
            if(*(unsigned*)(ci+8)!=0x08000100)continue;
            unsigned proto=*(unsigned*)(*(unsigned*)(ci+12)+0x20);
            if(!row.callerProto)row.callerProto=proto;
            if(proto==scriptOpUpdate){row.role=1;break;}
            if(proto==scriptOpInitialize){row.role=2;break;}
        }
    } __except(EXCEPTION_EXECUTE_HANDLER) {scriptClockOverflow|=8;return result;}
    scriptClockReads[scriptClockCount++]=row;return result;
}
static void prepare_script_clock_trace() {
    if(!traceScriptClock || scriptClockInstalled)return;
    if(fixedStartup && !controlReady)return;
    unsigned root=script_root();if(!root)return;
    unsigned manbow=table_value(root,"manbow");if(!manbow)return;
    unsigned slot=table_field(manbow,"timeGetTime");if(!slot || *(unsigned*)slot!=0x08000200)return;
    void** function=(void**)(*(unsigned*)(slot+4)+0x34);
    originalScriptClock=(ScriptClockFn)*function;*function=(void*)&observed_script_time;
    scriptClockInstalled=true;
}
static int __cdecl controlled_script_time(void* vm) {
    ++controlCalls;
    // Some module initialization loops poll script time without presenting.
    // Advance those calls deterministically instead of deadlocking the loader.
    if(!controlTitleStarted)++controlClock;
    ((void(__cdecl*)(void*,int))0x584370)(vm,controlClock);
    return 1;
}
static void prepare_startup_control() {
    if(!fixedStartup || controlReady)return;
    unsigned root=script_root();if(!root)return;
    unsigned manbow=table_value(root,"manbow");if(!manbow)return;
    unsigned slot=table_field(manbow,"timeGetTime"),pool=*(unsigned*)0x8db0c4;
    if(!slot || !pool || *(unsigned*)slot!=0x08000200)return;
    unsigned closure=*(unsigned*)(slot+4);
    if(*(unsigned*)(closure+0x34)!=0x449450)return;
    unsigned* begin=*(unsigned**)pool,*end=*(unsigned**)(pool+4);
    if(!begin || end<=begin || end-begin>255)return;
    // Never silently reseed an already-used pool or replace a partial trace.
    for(unsigned* p=begin;p<end;++p) {
        unsigned wrapper=*(unsigned*)(*p+4),state=*(unsigned*)(wrapper+4);
        if(*(unsigned*)(state+2496)!=624) {
            FILE* f=0;if(!fopen_s(&f,"draw-capture.control-failed","wb")) {
                fputs("effect pool already used before control installation\n",f);fclose(f);
            }
            fixedStartup=false;return;
        }
    }
    for(unsigned i=0;i<unsigned(end-begin);++i) {
        unsigned wrapper=*(unsigned*)(begin[i]+4),state=*(unsigned*)(wrapper+4),seed=controlSeed*(i+1);
        void* function=(void*)0x4e9bd0;
        __asm {mov ecx,state
               mov edx,seed
               call function}
    }
    *(unsigned char*)(pool+12)=0;
    *(void**)(closure+0x34)=(void*)&controlled_script_time;
    controlReady=true;controlBoundPresent=presentTraceCount;
    FILE* f=0;if(!fopen_s(&f,"draw-capture.control-ready","wb")) {
        fprintf(f,"seed=%u\ngenerators=%u\nbound_present=%u\n",controlSeed,unsigned(end-begin),controlBoundPresent);fclose(f);
    }
}
static void discover_title_words() {
    if(!earlyMenuTable){unsigned root=script_root();if(root)earlyMenuTable=table_value(root,"menu");}
    if(!earlyMenuTable) {
        FILE* file=0;if(fopen_s(&file,"draw-capture-menu.txt","rb"))return;
        fscanf_s(file,"%x",&earlyMenuTable);fclose(file);
    }
    if(!earlyMenuTable)return;
    unsigned title=table_value(earlyMenuTable,"title"),cursor=table_value(earlyMenuTable,"cursor");
    if(!title || !cursor)return;
    unsigned op=table_value(title,"op");if(!op)return;
    const char* names[]={"current","begin","rot","x","y","scale","target_x","target_y"};
    const char* labels[]={"op_current","op_begin","cursor_rot","cursor_x","cursor_y","cursor_scale","cursor_target_x","cursor_target_y"};
    unsigned slots[8];
    for(unsigned i=0;i<8;++i) {
        slots[i]=table_field(i<2?op:cursor,names[i]);if(!slots[i])return;
        unsigned type=*(unsigned*)slots[i];if(type!=0x05000002 && type!=0x05000004)return;
    }
    for(unsigned i=0;i<8;++i)captureWords.push_back({labels[i],slots[i]+4});
}
static void sample_tasks() {
    if(!captureTasks)return;
    if(!earlyLoopTable) {
        unsigned root=script_root();if(root)earlyLoopTable=table_value(root,"loop");
    }
    if(!earlyLoopTable)return;
    for(unsigned async=0;async<2;++async) {
        unsigned table=table_value(earlyLoopTable,async?"task_async":"task");if(!table)continue;
        unsigned* nodes=*(unsigned**)(table+0x20),count=*(unsigned*)(table+0x24);
        if(!nodes || count>64 || !count || (count&(count-1))){taskOverflow=1;continue;}
        TaskLayout row={};row.present=presentTraceCount;row.async=async;row.capacity=count;
        row.used=*(unsigned*)(table+0x28);row.firstFree=(*(unsigned*)(table+0x1c)-unsigned(nodes))/20;
        row.cursor=earlyMenuTable?table_value(earlyMenuTable,"cursor"):0;
        for(unsigned i=0;i<count;++i) {
            unsigned* n=nodes+i*5;TaskNode& to=row.nodes[i];to.next=n[4]?(n[4]-unsigned(nodes))/20:0xffffffff;
            if(n[2]==0x01000001)continue;
            if(n[2]!=0x08000010){taskOverflow=1;continue;}
            unsigned size=*(unsigned*)(n[3]+0x14);if(size>=sizeof(to.key)){taskOverflow=1;continue;}
            to.type=n[0];to.value=n[1];to.hash=*(unsigned*)(n[3]+0x18);memcpy(to.key,(void*)(n[3]+0x1c),size);
        }
        const unsigned char* bytes=(const unsigned char*)&row;unsigned hash=2166136261u;
        for(unsigned i=4;i<sizeof(row);++i)hash=(hash^bytes[i])*16777619u;
        if(hash==taskHashes[async])continue;taskHashes[async]=hash;
        if(taskLayoutCount>=128){taskOverflow=1;continue;}
        taskLayouts[taskLayoutCount++]=row;
    }
}
static void sample_present() {
    if(!captureTimeline || presentTraceCount>=presentCapacity)return;
    if(captureWords.empty())load_words();
    if(captureWords.empty())discover_title_words();
    sample_tasks();
    PresentTrace row={};row.emitterClock=1;
    const char* labels[]={"op_current","op_begin","cursor_rot","cursor_x","cursor_y","cursor_scale","cursor_target_x","cursor_target_y"};
    for(unsigned i=0;i<8;++i)for(const auto& word:captureWords)if(word.label==labels[i]) {
        row.words[i]=*(volatile unsigned*)word.address;row.types[i]=*(volatile unsigned*)(word.address-4);row.valid|=1u<<i;break;
    }
    unsigned world=*(unsigned*)0x8db0c8,pool=*(unsigned*)0x8db0c4;
    if(pool)row.poolCursor=*(unsigned char*)(pool+12);
    if(world) {
        unsigned* roots=(unsigned*)(world+0xec);
        for(unsigned* entry=(unsigned*)roots[0];entry<(unsigned*)roots[1];++entry) {
            unsigned root=*entry;if(*(unsigned*)root!=0x848850)continue;
            unsigned* emitters=(unsigned*)(root+0x134);
            for(unsigned* e=(unsigned*)emitters[0];e<(unsigned*)emitters[1];++e) {
                if(*(unsigned*)*e!=0x848874)continue;
                const unsigned char* descriptor=*(unsigned char**)(*e+0x164);
                if(descriptor[0xf0]!=0x73 || *(unsigned short*)(descriptor+0xdc)!=3)continue;
                short life=*(short*)(descriptor+0xe0);
                if(life==-1){++row.rootsA;row.emitterClock=*(float*)(*e+0x20);}
                else if(life==2)++row.rootsB;
            }
        }
    }
    presentTrace[presentTraceCount++]=row;
    if(controlReady && row.rootsA) {
        if(!controlTitleStarted) {
            // op.begin already subtracts the BGM decoder position. Using it
            // as the wall-clock origin made the old experimental clock jump
            // backwards by roughly92ms after the first title Present.
            controlTitleStarted=true;controlTitleOrigin=controlClock;
        }
        controlClock=controlTitleOrigin+unsigned(-row.emitterClock)*1000/60;
    }
}
static void save_present_trace() {
    if(!captureTimeline)return;
    std::vector<unsigned char> bytes(16+presentTraceCount*sizeof(PresentTrace));
    memcpy(bytes.data(),"TH155PTS",8);unsigned count=presentTraceCount,stride=sizeof(PresentTrace);
    memcpy(bytes.data()+8,&count,4);memcpy(bytes.data()+12,&stride,4);
    memcpy(bytes.data()+16,presentTrace,presentTraceCount*stride);save("present-timeline.bin",bytes.data(),bytes.size());
    if(traceScriptClock) {
        unsigned header[]={scriptClockCount,sizeof(ScriptClockRead),scriptClockOverflow,unsigned(scriptClockInstalled)};
        std::vector<unsigned char> data(24+scriptClockCount*sizeof(ScriptClockRead));memcpy(data.data(),"TH155CLK",8);
        memcpy(data.data()+8,header,16);memcpy(data.data()+24,scriptClockReads,scriptClockCount*sizeof(ScriptClockRead));save("script-clock.bin",data.data(),data.size());
        char roles[256];int length=sprintf_s(roles,"op_table=%08x\nop_task_key=(table : 0x%08X)\nop_update_proto=%08x\nop_initialize_proto=%08x\n",scriptOpTable,scriptOpTable,scriptOpUpdate,scriptOpInitialize);
        save("script-roles.txt",roles,length);
    }
    if(captureTasks) {
        unsigned header[]={taskLayoutCount,sizeof(TaskLayout),128,taskOverflow};
        std::vector<unsigned char> data(24+taskLayoutCount*sizeof(TaskLayout));
        memcpy(data.data(),"TH155TSK",8);memcpy(data.data()+8,header,16);
        memcpy(data.data()+24,taskLayouts,taskLayoutCount*sizeof(TaskLayout));save("task-layouts.bin",data.data(),data.size());
    }
    if(serialEffects) {
        unsigned manager=*(unsigned*)0x8db0b8;
        char info[160];int length=sprintf_s(info,"diagnostic_serial_effects=1\nprevious_dispatch_flag=%u\ncurrent_dispatch_flag=%u\n",serialPrevious,manager?*(unsigned char*)(manager+0x1aac5):255);
        save("serial-effects.txt",info,length);
    }
    if(fixedStartup || controlReady) {
        unsigned manager=*(unsigned*)0x8db0b8;
        char info[512];int length=sprintf_s(info,
            "diagnostic_fixed_startup=1\nready=%u\nseed=%u\npretitle_time_per_call=1\nscript_time_origin=%u\nscript_time_rate=60\nscript_clock=%u\nscript_time_calls=%u\nbound_present=%u\nprocessors=%u\nhelpers=%u\ndispatch_serial=%u\ntarget_effect_step=%u\n",
            unsigned(controlReady),controlSeed,controlTitleOrigin,controlClock,controlCalls,controlBoundPresent,
            manager?*(unsigned*)(manager+8):0,
            manager?(*(unsigned*)(manager+0x14)-*(unsigned*)(manager+0x10))/4:0,
            manager?*(unsigned char*)(manager+0x1aac5):255,controlStep);
        save("fixed-startup.txt",info,length);
    }
}
// Sample completed update state on the render thread immediately before the
// first captured draw. Unlike the polling observer this cannot pair particles
// from one update with the next update's RNG indices. Diagnostic-only output.
static void save_effect_state() {
    if(!captureParticles)return;
    std::vector<unsigned char> bytes;
    auto append=[&](const void* p,unsigned n){const unsigned char* b=(const unsigned char*)p;bytes.insert(bytes.end(),b,b+n);};
    auto number=[&](unsigned n){append(&n,4);};
    append("TH155EFS",8);
    unsigned* pool=*(unsigned**)0x8db0c4;unsigned generators=(pool[1]-pool[0])/4;
    number(generators);number(((unsigned char*)pool)[12]);
    for(unsigned i=0;i<generators;++i) {
        unsigned slot=((unsigned*)pool[0])[i],wrapper=*(unsigned*)(slot+4),state=*(unsigned*)(wrapper+4);
        append((void*)state,625*4);
    }
    unsigned world=*(unsigned*)0x8db0c8;unsigned* roots=(unsigned*)(world+0xec);
    unsigned count=(roots[1]-roots[0])/4;
    std::vector<unsigned> selected;
    for(unsigned i=0;i<count;++i){unsigned root=((unsigned*)roots[0])[i];if(*(unsigned*)root==0x848850)selected.push_back(root);}
    number(unsigned(selected.size()));
    for(unsigned root:selected) {
        number(root);append((void*)root,0x160);
        unsigned* emitters=(unsigned*)(root+0x134);std::vector<unsigned> points;
        for(unsigned* entry=(unsigned*)emitters[0];entry<(unsigned*)emitters[1];++entry)
            if(*(unsigned*)*entry==0x848874)points.push_back(*entry);
        number(unsigned(points.size()));
        for(unsigned emitter:points) {
            number(emitter);append((void*)emitter,0x17c);
            unsigned descriptor=*(unsigned*)(emitter+0x164);append((void*)descriptor,472);
            unsigned capacity=*(unsigned short*)(descriptor+0xdc);number(capacity);
            append(*(void**)(emitter+0x16c),capacity*0x210);
            unsigned* live=(unsigned*)(emitter+0x140);number((live[1]-live[0])/4);append((void*)live[0],live[1]-live[0]);
        }
    }
    save("effect-state.bin",bytes.data(),unsigned(bytes.size()));
    // Kind7 uses a distinct 0x150-byte pool and external history ring. Keep
    // this optional diagnostic separate from the existing point format.
    bytes.clear();append("TH155SPS",8);
    number(unsigned(selected.size()));
    for(unsigned root:selected) {
        number(root);append((void*)root,0x160);
        unsigned* emitters=(unsigned*)(root+0x134);std::vector<unsigned> sparks;
        for(unsigned* entry=(unsigned*)emitters[0];entry<(unsigned*)emitters[1];++entry)
            if(*(unsigned*)*entry==0x848c5c)sparks.push_back(*entry);
        number(unsigned(sparks.size()));
        for(unsigned emitter:sparks) {
            number(emitter);append((void*)emitter,0x17c);
            unsigned descriptor=*(unsigned*)(emitter+0x164);append((void*)descriptor,320);
            unsigned capacity=*(unsigned short*)(descriptor+0xdc);number(capacity);
            append(*(void**)(emitter+0x168),capacity*0x150);
            unsigned* live=(unsigned*)(emitter+0x140);number((live[1]-live[0])/4);append((void*)live[0],live[1]-live[0]);
            for(unsigned* point=(unsigned*)live[0];point<(unsigned*)live[1];++point) {
                unsigned history=*(unsigned*)(*point+0x108);append((void*)history,8);
                unsigned n=*(unsigned char*)(history+4);append(*(void**)history,n*12);
            }
        }
    }
    save("spark-state.bin",bytes.data(),unsigned(bytes.size()));
}
static void save_random_trace() {
    if(originalRandomNext)save("random-trace.bin",randomTrace,(std::min)(unsigned(randomTraceCount),randomCapacity)*sizeof(RandomTrace));
    if(captureRandomConsumers) {
        unsigned header[]={(std::min)(unsigned(randomTraceCount),randomCapacity),sizeof(RandomConsumer)};
        std::vector<unsigned char> data(16+header[0]*sizeof(RandomConsumer));
        memcpy(data.data(),"TH155RNC",8);memcpy(data.data()+8,header,8);
        memcpy(data.data()+16,randomConsumers,header[0]*sizeof(RandomConsumer));save("random-consumers.bin",data.data(),data.size());
    }
}
static void save_buffer(ID3D11DeviceContext* c,ID3D11Buffer* b,const char* name,unsigned prefix=0) {
    if(!b)return;
    D3D11_BUFFER_DESC d;b->GetDesc(&d);
    fprintf(logFile," %s_size=%u",name,d.ByteWidth);
    unsigned bytes=prefix && prefix<d.ByteWidth?prefix:d.ByteWidth;
    if(bytes>1024*1024)return;
    d.Usage=D3D11_USAGE_STAGING;d.BindFlags=d.MiscFlags=d.StructureByteStride=0;d.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
    Com<ID3D11Buffer> staging;HRESULT hr=device->CreateBuffer(&d,0,&staging.p);
    if(SUCCEEDED(hr)){c->CopyResource(staging.p,b);D3D11_MAPPED_SUBRESOURCE m;
        hr=c->Map(staging.p,0,D3D11_MAP_READ,0,&m);
        if(SUCCEEDED(hr)){save(name,m.pData,bytes);c->Unmap(staging.p,0);}}
    fprintf(logFile," %s_hr=%08x",name,unsigned(hr));
}
static void save_texture(ID3D11DeviceContext* c,ID3D11Resource* r,const char* name) {
    Com<ID3D11Texture2D> image;if(FAILED(r->QueryInterface(__uuidof(ID3D11Texture2D),(void**)&image.p)))return;
    D3D11_TEXTURE2D_DESC d;image->GetDesc(&d);
    fprintf(logFile," %s_desc=%u,%u,%u,%u,%u",name,d.Width,d.Height,d.MipLevels,d.ArraySize,unsigned(d.Format));
    if(d.ArraySize!=1 || d.SampleDesc.Count!=1)return;
    unsigned pitch=0,rows=d.Height;
    if(d.Format==DXGI_FORMAT_R8G8B8A8_UNORM || d.Format==DXGI_FORMAT_B8G8R8A8_UNORM)pitch=d.Width*4;
    if(d.Format==DXGI_FORMAT_B5G5R5A1_UNORM)pitch=d.Width*2;
    if(d.Format==DXGI_FORMAT_BC1_UNORM){pitch=((d.Width+3)/4)*8;rows=(d.Height+3)/4;}
    if(d.Format==DXGI_FORMAT_BC2_UNORM || d.Format==DXGI_FORMAT_BC3_UNORM){pitch=((d.Width+3)/4)*16;rows=(d.Height+3)/4;}
    if(!pitch || pitch*rows>32*1024*1024)return;
    D3D11_TEXTURE2D_DESC stagingDesc=d;stagingDesc.Usage=D3D11_USAGE_STAGING;stagingDesc.BindFlags=stagingDesc.MiscFlags=0;
    stagingDesc.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
    Com<ID3D11Texture2D> staging;HRESULT hr=device->CreateTexture2D(&stagingDesc,0,&staging.p);
    if(SUCCEEDED(hr)){c->CopyResource(staging.p,image.p);D3D11_MAPPED_SUBRESOURCE m;hr=c->Map(staging.p,0,D3D11_MAP_READ,0,&m);
        if(SUCCEEDED(hr)){std::vector<unsigned char> bytes(sizeof(d)+pitch*rows);memcpy(&bytes[0],&d,sizeof(d));
            for(unsigned y=0;y<rows;++y)memcpy(&bytes[sizeof(d)+y*pitch],(char*)m.pData+y*m.RowPitch,pitch);
            save(name,&bytes[0],bytes.size());c->Unmap(staging.p,0);}}
    fprintf(logFile," %s_hr=%08x",name,unsigned(hr));
}
#ifdef TH155_UI_PRESENT_TRACE
#include "retail_ui_uv_probe.h"
#endif
static void mesa_setup_flag(unsigned value) {
    if(GetFileAttributesA("draw-capture.mesa-setup")==INVALID_FILE_ATTRIBUTES)return;
    FILE* file=nullptr;if(!fopen_s(&file,"Z:\\results\\setup-trace.shared","r+b")){fwrite(&value,4,1,file);fflush(file);fclose(file);}
}
static bool point_texture(ID3D11ShaderResourceView* view) {
    // Same list-backed cache traversed by the read-only observer.
    unsigned sentinel=*(unsigned*)0x8dbb84,node=*(unsigned*)sentinel;
    for(unsigned i=0;node!=sentinel && i<4096;++i,node=*(unsigned*)node){
        if(*(unsigned*)(node+8)!=0xf7235461)continue;
        unsigned texture=*(unsigned*)(node+12),holder=*(unsigned*)(texture+4);
        return *(ID3D11ShaderResourceView**)(holder+8)==view;
    }
    return false;
}
static bool record(ID3D11DeviceContext* c,unsigned count,unsigned start,int base,bool indexed,void* caller) {
    if(mesaSetupDraw!=~0u)mesa_setup_flag(drawNumber==mesaSetupDraw?1:0);
    if(drawNumber==0) {
        if(captureParticles && deferredRandomWindow && !battleRandom)randomWindowActive=false;
        save_effect_state();
        if(battleRandom){
            // Drain once per sampled Present, independent of GPU particle dumps.
            const unsigned header[]={randomPresent,unsigned(randomTraceCount),unsigned(sizeof(RandomTrace)),unsigned(sizeof(RandomConsumer))};
            save("random-count.bin",header,sizeof header);
            save("effect-masks.bin",effectMasks,(std::min)(8192u,randomPresent)*sizeof(unsigned));
            save_random_trace();randomTraceCount=0;
        }else if(captureParticles){
            const unsigned events=unsigned(randomTraceCount);
            save("random-total.bin",&events,sizeof events);
            save_random_trace();
        }
    }
#ifdef TH155_UI_PRESENT_TRACE
    if(captureCompact && drawNumber==uiUVDraw && !indexed)record_ui_uv_probe(c,count,start);
#endif
    if(captureCompact){
        backgroundDraw=false;
        fprintf(logFile,"draw=%u indexed=%u count=%u start=%u base=%d caller=%p",drawNumber,indexed,count,start,base,caller);
        Com<ID3D11SamplerState> sampler;c->PSGetSamplers(0,1,&sampler.p);
        D3D11_SAMPLER_DESC sampling={};if(sampler.p)sampler->GetDesc(&sampling);
        fprintf(logFile," sampler0=%u,%u,%u,%u,%u",unsigned(sampling.Filter),unsigned(sampling.AddressU),unsigned(sampling.AddressV),unsigned(sampling.AddressW),unsigned(sampling.ComparisonFunc));
        Com<ID3D11Buffer> cb;c->VSGetConstantBuffers(0,1,&cb.p);char name[64];sprintf_s(name,"draw-%03u-vs0.bin",drawNumber);save_buffer(c,cb.p,name,80);
        // A direct stage has no bloom composite. Only read the target at the
        // mesh -> fighter boundary, before the first fighter writes to it.
        if(captureBackground && !backgroundRead && previousStageMesh && unsigned(caller)==0x43704e){
            Com<ID3D11RenderTargetView> view;c->OMGetRenderTargets(1,&view.p,0);
            if(view.p){Com<ID3D11Resource> resource;view->GetResource(&resource.p);
                fprintf(logFile," background_before_actor=1");save_texture(c,resource.p,"background.bin");backgroundRead=true;}
        }
        previousStageMesh=indexed && (unsigned(caller)==0x55ef0f || unsigned(caller)==0x55f515);
        if(captureBackground && previousStageMesh){
            Com<ID3D11DepthStencilState> depth;UINT ref;c->OMGetDepthStencilState(&depth.p,&ref);
            D3D11_DEPTH_STENCIL_DESC ds={};if(depth.p)depth->GetDesc(&ds);
            Com<ID3D11RasterizerState> raster;c->RSGetState(&raster.p);
            D3D11_RASTERIZER_DESC rs={};if(raster.p)raster->GetDesc(&rs);
            Com<ID3D11BlendState> blend;float factors[4];UINT mask;c->OMGetBlendState(&blend.p,factors,&mask);
            D3D11_BLEND_DESC bd={};if(blend.p)blend->GetDesc(&bd);
            auto& rt=bd.RenderTarget[0];
            fprintf(logFile," depth=%u,%u,%u cull=%u,%u blend=%u,%u,%u,%u",ds.DepthEnable,ds.DepthWriteMask,ds.DepthFunc,
                    unsigned(rs.CullMode),rs.FrontCounterClockwise,rt.BlendEnable,rt.SrcBlend,rt.DestBlend,rt.BlendOp);
            if(unsigned(caller)==0x55f515 && drawNumber<256 && uiPrefixReadback[drawNumber]){
                Com<ID3D11Buffer> palette;c->VSGetConstantBuffers(1,1,&palette.p);sprintf_s(name,"draw-%03u-vs1.bin",drawNumber);save_buffer(c,palette.p,name,256);}
        }
        if(captureBackground && unsigned(caller)==0x45f430){
            Com<ID3D11RenderTargetView> view;c->OMGetRenderTargets(1,&view.p,0);
            if(view.p){Com<ID3D11Resource> resource;view->GetResource(&resource.p);Com<ID3D11Texture2D> target;
                if(SUCCEEDED(resource->QueryInterface(__uuidof(ID3D11Texture2D),(void**)&target.p))){D3D11_TEXTURE2D_DESC desc;target->GetDesc(&desc);
                    if(desc.Width==1280 && desc.Height==720 && desc.Format==DXGI_FORMAT_B8G8R8A8_UNORM){backgroundRead=backgroundDraw=true;fprintf(logFile," background_readback=1");return true;}}}
        }
        if(effectVertices && indexed && (unsigned(caller)==0x50e722 || unsigned(caller)==0x50e4af) && count<=256){
            Com<ID3D11Buffer> vertex;UINT stride=0,offset=0;c->IAGetVertexBuffers(0,1,&vertex.p,&stride,&offset);
            const unsigned used=offset+(base+count)*stride;
            Com<ID3D11BlendState> blend;float factors[4];UINT mask;c->OMGetBlendState(&blend.p,factors,&mask);
            D3D11_BLEND_DESC desc={};if(blend.p)blend->GetDesc(&desc);
            auto& rt=desc.RenderTarget[0];
            fprintf(logFile," blend=%u,%u,%u,%u,%u,%u,%u",rt.BlendEnable,rt.SrcBlend,rt.DestBlend,rt.BlendOp,rt.SrcBlendAlpha,rt.DestBlendAlpha,rt.BlendOpAlpha);
            for(unsigned k=0;k<3;++k){
                Com<ID3D11ShaderResourceView> srv;c->PSGetShaderResources(k,1,&srv.p);
                if(srv.p){Com<ID3D11Resource> res;srv->GetResource(&res.p);
                    sprintf_s(name,"draw-%03u-point-t%u.bin",drawNumber,k);save_texture(c,res.p,name);}
            }
            Com<ID3D11Buffer> ps;c->PSGetConstantBuffers(0,1,&ps.p);
            sprintf_s(name,"draw-%03u-point-ps.bin",drawNumber);save_buffer(c,ps.p,name,128);
            fprintf(logFile," point_stride=%u point_offset=%u",stride,offset);
            if(vertex.p && stride && base>=0 && used<=65536){
                sprintf_s(name,"draw-%03u-points.bin",drawNumber);save_buffer(c,vertex.p,name,used);
            }
        }
        if(drawNumber<256 && uiPrefixReadback[drawNumber]){
            if(!captureBackground && !indexed && unsigned(caller)==0x43704e && count==4){
                Com<ID3D11BlendState> blend;float factors[4];UINT mask;c->OMGetBlendState(&blend.p,factors,&mask);
                D3D11_BLEND_DESC desc={};if(blend.p)blend->GetDesc(&desc);
                auto& rt=desc.RenderTarget[0];
                fprintf(logFile," blend=%u,%u,%u,%u,%u,%u,%u",rt.BlendEnable,rt.SrcBlend,rt.DestBlend,rt.BlendOp,rt.SrcBlendAlpha,rt.DestBlendAlpha,rt.BlendOpAlpha);
                D3D11_VIEWPORT vp={};UINT size=1;c->RSGetViewports(&size,&vp);
                fprintf(logFile," viewport=%.9g,%.9g,%.9g,%.9g",vp.TopLeftX,vp.TopLeftY,vp.Width,vp.Height);
                sprintf_s(name,"draw-%03u-matrix.bin",drawNumber);save_buffer(c,cb.p,name,128);
                for(unsigned k=0;k<3;++k){
                    Com<ID3D11SamplerState> samp;c->PSGetSamplers(k,1,&samp.p);
                    D3D11_SAMPLER_DESC sd={};if(samp.p)samp->GetDesc(&sd);
                    fprintf(logFile," s%u=%u,%u",k,unsigned(sd.Filter),unsigned(sd.AddressU));
                    Com<ID3D11ShaderResourceView> srv;c->PSGetShaderResources(k,1,&srv.p);
                    if(srv.p){Com<ID3D11Resource> res;srv->GetResource(&res.p);
                        sprintf_s(name,"draw-%03u-t%u.bin",drawNumber,k);save_texture(c,res.p,name);}
                }
            }
            if(!indexed && (unsigned(caller)==0x5543cd || unsigned(caller)==0x43704e) && count==4){
                Com<ID3D11Buffer> vertex;UINT stride,offset;c->IAGetVertexBuffers(0,1,&vertex.p,&stride,&offset);
                fprintf(logFile," stride=%u offset=%u",stride,offset);
                if(vertex.p && stride && stride<=128 && offset+(start+count)*stride<=65536){
                    sprintf_s(name,"draw-%03u-quad.bin",drawNumber);save_buffer(c,vertex.p,name,offset+(start+count)*stride);}
            }
            if(indexed && captureBackground && unsigned(caller)==0x55ef0f && GetFileAttributesA("draw-capture.mesh-source")!=INVALID_FILE_ATTRIBUTES){
                Com<ID3D11ShaderResourceView> source;c->PSGetShaderResources(0,1,&source.p);
                if(source.p){Com<ID3D11Resource> resource;source->GetResource(&resource.p);
                    sprintf_s(name,"draw-%03u-source.bin",drawNumber);save_texture(c,resource.p,name);}
                Com<ID3D11Buffer> vertex;UINT stride,offset;c->IAGetVertexBuffers(0,1,&vertex.p,&stride,&offset);
                fprintf(logFile," stride=%u offset=%u",stride,offset);
                if(vertex.p){sprintf_s(name,"draw-%03u-vertices.bin",drawNumber);save_buffer(c,vertex.p,name,4096);}
            }
            for(unsigned slot=0;slot<2;++slot){Com<ID3D11Buffer> ps;c->PSGetConstantBuffers(slot,1,&ps.p);sprintf_s(name,"draw-%03u-ps%u.bin",drawNumber,slot);save_buffer(c,ps.p,name,128);}
            return true;
        }
        return false;
    }
    fprintf(logFile,"draw=%u indexed=%u count=%u start=%u base=%d caller=%p",drawNumber,indexed,count,start,base,caller);
    Com<ID3D11VertexShader> vs;Com<ID3D11PixelShader> ps;c->VSGetShader(&vs.p,0,0);c->PSGetShader(&ps.p,0,0);
    D3D11_PRIMITIVE_TOPOLOGY topology;c->IAGetPrimitiveTopology(&topology);
    fprintf(logFile," vs=%p ps=%p topology=%u",vs.p,ps.p,unsigned(topology));
    Com<ID3D11BlendState> blend;float factors[4];UINT mask;c->OMGetBlendState(&blend.p,factors,&mask);
    D3D11_BLEND_DESC bd={};if(blend.p)blend->GetDesc(&bd);
    D3D11_RENDER_TARGET_BLEND_DESC& rt=bd.RenderTarget[0];
    fprintf(logFile," blend=%u,%u,%u,%u,%u,%u,%u,%u mask=%08x",rt.BlendEnable,rt.SrcBlend,rt.DestBlend,rt.BlendOp,
        rt.SrcBlendAlpha,rt.DestBlendAlpha,rt.BlendOpAlpha,rt.RenderTargetWriteMask,mask);
    Com<ID3D11DepthStencilState> depth;UINT stencil;c->OMGetDepthStencilState(&depth.p,&stencil);
    D3D11_DEPTH_STENCIL_DESC dd={};if(depth.p)depth->GetDesc(&dd);
    fprintf(logFile," depth=%u,%u,%u",dd.DepthEnable,dd.DepthWriteMask,dd.DepthFunc);
    fprintf(logFile," stencil=%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u",dd.StencilEnable,dd.StencilReadMask,dd.StencilWriteMask,
        dd.FrontFace.StencilFunc,dd.FrontFace.StencilPassOp,dd.FrontFace.StencilFailOp,dd.FrontFace.StencilDepthFailOp,
        dd.BackFace.StencilFunc,dd.BackFace.StencilPassOp,dd.BackFace.StencilFailOp,dd.BackFace.StencilDepthFailOp,stencil);
    D3D11_VIEWPORT viewport={};UINT num=1;c->RSGetViewports(&num,&viewport);
    fprintf(logFile," viewport=%g,%g,%g,%g",viewport.TopLeftX,viewport.TopLeftY,viewport.Width,viewport.Height);
    Com<ID3D11RasterizerState> raster;c->RSGetState(&raster.p);D3D11_RASTERIZER_DESC rasterDesc={};if(raster.p)raster->GetDesc(&rasterDesc);
    fprintf(logFile," raster=%u,%u,%u,%u,%u,%u,%u",unsigned(rasterDesc.FillMode),unsigned(rasterDesc.CullMode),unsigned(rasterDesc.FrontCounterClockwise),unsigned(rasterDesc.DepthClipEnable),unsigned(rasterDesc.ScissorEnable),unsigned(rasterDesc.MultisampleEnable),unsigned(rasterDesc.AntialiasedLineEnable));
    Com<ID3D11SamplerState> spriteSampler;c->PSGetSamplers(0,1,&spriteSampler.p);D3D11_SAMPLER_DESC spriteDesc={};if(spriteSampler.p)spriteSampler->GetDesc(&spriteDesc);
    fprintf(logFile," sampler0=%u,%u,%u,%u,%u,%g,%g,%g",unsigned(spriteDesc.Filter),unsigned(spriteDesc.AddressU),unsigned(spriteDesc.AddressV),unsigned(spriteDesc.AddressW),unsigned(spriteDesc.ComparisonFunc),spriteDesc.MipLODBias,spriteDesc.MinLOD,spriteDesc.MaxLOD);
    Com<ID3D11ShaderResourceView> srv;c->PSGetShaderResources(0,1,&srv.p);
    fprintf(logFile," srv=%p",srv.p);
    bool point=srv.p && point_texture(srv.p);
    const bool font=caller==(void*)0x466919;
    if(font) {
        Com<ID3D11SamplerState> sampler;c->PSGetSamplers(0,1,&sampler.p);
        D3D11_SAMPLER_DESC sample={};if(sampler.p)sampler->GetDesc(&sample);
        fprintf(logFile," font=1 font_sampler=%u,%u,%u,%u",unsigned(sample.Filter),unsigned(sample.AddressU),unsigned(sample.AddressV),unsigned(sample.AddressW));
    }
    if(srv.p){Com<ID3D11Resource> r;srv->GetResource(&r.p);
        if(captureFullscreen) {
            Com<ID3D11Texture2D> image;
            if(SUCCEEDED(r->QueryInterface(__uuidof(ID3D11Texture2D),(void**)&image.p))) {
                D3D11_TEXTURE2D_DESC desc;image->GetDesc(&desc);
                if(desc.Width==1280 && desc.Height==720) {
                    Com<ID3D11SamplerState> sampler;c->PSGetSamplers(0,1,&sampler.p);
                    D3D11_SAMPLER_DESC sample={};if(sampler.p)sampler->GetDesc(&sample);
                    fprintf(logFile," fullscreen_sampler=%u,%u,%u,%u,%u",unsigned(sample.Filter),unsigned(sample.AddressU),unsigned(sample.AddressV),unsigned(sample.AddressW),sample.MaxAnisotropy);
                    point=true;
                }
            }
        }
        unsigned id=0;auto it=textures.find(r.p);
        if(it==textures.end()){id=++resourceNumber;textures[r.p]=id;char name[64];sprintf_s(name,"texture-%03u.bin",id);save_texture(c,r.p,name);}
        else id=it->second;
        fprintf(logFile," texture=%u",id);}
    Com<ID3D11RenderTargetView> rtv;c->OMGetRenderTargets(1,&rtv.p,0);
    fprintf(logFile," target=%p point=%u",rtv.p,point);
    Com<ID3D11Buffer> vb;UINT stride,offset;c->IAGetVertexBuffers(0,1,&vb.p,&stride,&offset);
    fprintf(logFile," stride=%u offset=%u",stride,offset);
    // Two menu particle draws suffice to separate shader/raster differences
    // from their shared RNG state without saving every full-size target.
    if(captureParticles && stride==44 && particleDraws++<2){point=true;fprintf(logFile," particle_readback=1");}
    if(stride==20 || stride==24 || stride==28 || stride==44 || point){
        char name[64];sprintf_s(name,"draw-%03u-vb.bin",drawNumber);
        save_buffer(c,vb.p,name,offset+stride*(unsigned(base)+start+count));
        if(indexed){Com<ID3D11Buffer> ib;DXGI_FORMAT format;UINT indexOffset;c->IAGetIndexBuffer(&ib.p,&format,&indexOffset);
            fprintf(logFile," index_format=%u index_offset=%u",unsigned(format),indexOffset);
            sprintf_s(name,"draw-%03u-ib.bin",drawNumber);save_buffer(c,ib.p,name);}
        for(unsigned slot=0;slot<3;++slot){Com<ID3D11Buffer> cb;c->VSGetConstantBuffers(slot,1,&cb.p);
            sprintf_s(name,"draw-%03u-vs%u.bin",drawNumber,slot);save_buffer(c,cb.p,name);
            Com<ID3D11Buffer> pb;c->PSGetConstantBuffers(slot,1,&pb.p);
            sprintf_s(name,"draw-%03u-ps%u.bin",drawNumber,slot);save_buffer(c,pb.p,name);}
        Com<ID3D11DeviceContext1> extended;
        if(SUCCEEDED(c->QueryInterface(__uuidof(ID3D11DeviceContext1),(void**)&extended.p))){
            UINT first=0,numConstants=0;Com<ID3D11Buffer> rangedVS,rangedPS;
            extended->VSGetConstantBuffers1(0,1,&rangedVS.p,&first,&numConstants);
            fprintf(logFile," vs0_range=%u,%u",first,numConstants);
            extended->PSGetConstantBuffers1(0,1,&rangedPS.p,&first,&numConstants);fprintf(logFile," ps0_range=%u,%u",first,numConstants);}
    }
    // Keep one text draw's exact input/output target, rather than duplicating
    // two full-size targets for every menu label in the captured frame.
    if(font && fontDraws++==0)point=true;
    if(drawNumber<256 && uiPrefixReadback[drawNumber])point=true;
    if(point && rtv.p){Com<ID3D11Resource> r;rtv->GetResource(&r.p);char name[64];sprintf_s(name,"draw-%03u-before.bin",drawNumber);save_texture(c,r.p,name);}
#ifdef TH155_UI_PRESENT_TRACE
    if(drawNumber==uiUVDraw && !indexed)record_ui_uv_probe(c,count,start);
#endif
    return point;
}
static void after(ID3D11DeviceContext* c,bool point) {
    if(point){Com<ID3D11RenderTargetView> rtv;c->OMGetRenderTargets(1,&rtv.p,0);
        if(rtv.p){Com<ID3D11Resource> r;rtv->GetResource(&r.p);char name[64];if(backgroundDraw)strcpy_s(name,"background.bin");else sprintf_s(name,"draw-%03u-after.bin",drawNumber);save_texture(c,r.p,name);}}
    fputc('\n',logFile);++drawNumber;
}
static void STDMETHODCALLTYPE indexed_hook(ID3D11DeviceContext* c,UINT count,UINT start,INT base) {
    bool point=false;if(capturing)point=record(c,count,start,base,true,_ReturnAddress());
    realIndexed(c,count,start,base);if(capturing)after(c,point);
}
static void STDMETHODCALLTYPE draw_hook(ID3D11DeviceContext* c,UINT count,UINT start) {
#ifdef TH155_BLOOM_TRACE
    void* caller=_ReturnAddress();BloomTrace::before(c,caller);
#endif
    bool point=false;if(capturing)point=record(c,count,start,0,false,_ReturnAddress());
    realDraw(c,count,start);if(capturing)after(c,point);
#ifdef TH155_BLOOM_TRACE
    BloomTrace::after(c,caller);
#endif
}
#ifdef TH155_UI_PRESENT_TRACE
#include "retail_ui_present_trace.h"
#include "retail_round_present_trace.h"
#endif
static HRESULT STDMETHODCALLTYPE present_hook(IDXGISwapChain* chain,UINT interval,UINT flags) {
#ifdef TH155_UI_PRESENT_TRACE
    UiPresentTrace::sample();
    RoundPresentTrace::sample();
#endif
#ifdef TH155_BLOOM_TRACE
    BloomTrace::present();
#endif
    prepare_startup_control();
    prepare_script_clock_trace();
    arm_random_window();
    if(battleRandom){
        // Same global read by retail's post-refresh filter (4c75a0).
        if(randomPresent<8192)effectMasks[randomPresent]=*(unsigned*)0x89af14;
        ++randomPresent;
    }
    sample_present();
    if(captureDefaultTextures && !capturing){
        // Optional tiny readback of retail's fallback mask/flow SRVs. This is
        // independent of full-frame capture and never changes their bindings.
        unsigned screen=*(unsigned*)0x8db0cc;
        if(screen){FILE* request=0;if(!fopen_s(&request,"draw-capture.defaults","rb")){
            char path[MAX_PATH]={};fgets(path,sizeof path,request);fclose(request);path[strcspn(path,"\r\n")]=0;
            output=path;CreateDirectoryA(path,0);std::string log=output+"/defaults.txt";
            if(!fopen_s(&logFile,log.c_str(),"wb")){
                Com<ID3D11DeviceContext> context;device->GetImmediateContext(&context.p);
                const unsigned offsets[]={0x8108,0x8110,0x8140,0x8144};
                for(unsigned offset:offsets){
                    unsigned wrapper=*(unsigned*)(screen+offset),holder=wrapper?*(unsigned*)(wrapper+4):0;
                    auto view=holder?*(ID3D11ShaderResourceView**)(holder+8):nullptr;
                    fprintf(logFile,"offset=%x wrapper=%x holder=%x srv=%p",offset,wrapper,holder,view);
                    if(view){Com<ID3D11Resource> resource;view->GetResource(&resource.p);Com<ID3D11Texture2D> image;
                        if(SUCCEEDED(resource->QueryInterface(__uuidof(ID3D11Texture2D),(void**)&image.p))){D3D11_TEXTURE2D_DESC desc;image->GetDesc(&desc);
                            fprintf(logFile," dimensions=%u,%u",desc.Width,desc.Height);
                            if(desc.Width<=64 && desc.Height<=64){char name[32];sprintf_s(name,"default-%x.bin",offset);save_texture(context.p,resource.p,name);}}}
                    fputc('\n',logFile);
                }
                fclose(logFile);logFile=0;save("complete.txt","complete\n",9);captureDefaultTextures=false;DeleteFileA("draw-capture.defaults");
            }
        }}
    }
    if(capturing){capturing=false;save_words("state-after.txt");
        // Read the actual final backbuffer from this captured frame,not a
        // later desktop screenshot with a different animation phase.
        Com<ID3D11Texture2D> backbuffer;Com<ID3D11DeviceContext> context;
        if(SUCCEEDED(chain->GetBuffer(0,__uuidof(ID3D11Texture2D),(void**)&backbuffer.p))) {
            device->GetImmediateContext(&context.p);fprintf(logFile,"framebuffer");
            save_texture(context.p,backbuffer.p,"framebuffer.bin");fputc('\n',logFile);
        }
        fprintf(logFile,"end draws=%u textures=%u\n",drawNumber,resourceNumber);fclose(logFile);logFile=0;
        if(packedConstants){fclose(packedConstants);packedConstants=nullptr;}
        mesa_setup_flag(0);
        if(stageSwitchArmed)save("stage-switch.txt","1000",4);
        save_present_trace();save("complete.txt","complete\n",9);}
    else {FILE* request=0;
        const bool controlCapture=controlReady && presentTraceCount &&
            presentTrace[presentTraceCount-1].rootsA &&
            presentTrace[presentTraceCount-1].emitterClock==-float(controlStep-1);
        if(controlCapture || !fopen_s(&request,"draw-capture.request","rb")){char path[MAX_PATH]={};
            if(controlCapture)strcpy_s(path,controlOutput);
            else {fgets(path,sizeof(path),request);unsigned gate=0,wanted=0;const bool gated=fscanf_s(request,"%x %u",&gate,&wanted)==2;fclose(request);
                if(stageSwitchRequested && !stageSwitchArmed && gated && wanted==1200 && *(unsigned*)gate==1000)arm_stage_switch();
                if(gated && *(unsigned*)gate<wanted)return realPresent(chain,interval,flags);
                DeleteFileA("draw-capture.request");}
            path[strcspn(path,"\r\n")]=0;output=path;CreateDirectoryA(path,0);std::string log=output+"/draws.txt";
            if(!fopen_s(&logFile,log.c_str(),"wb")){textures.clear();drawNumber=resourceNumber=fontDraws=particleDraws=0;
                if(GetFileAttributesA("draw-capture.packed-constants")!=INVALID_FILE_ATTRIBUTES){std::string path=output+"/draw-constants.bin";if(!fopen_s(&packedConstants,path.c_str(),"wb"))fwrite("TH155CBC",1,8,packedConstants);}
                captureFullscreen=GetFileAttributesA("draw-capture.fullscreen")!=INVALID_FILE_ATTRIBUTES;
                captureParticles=GetFileAttributesA("draw-capture.particles")!=INVALID_FILE_ATTRIBUTES;
                captureCompact=GetFileAttributesA("draw-capture.compact")!=INVALID_FILE_ATTRIBUTES;
                captureBackground=GetFileAttributesA("draw-capture.background")!=INVALID_FILE_ATTRIBUTES;backgroundRead=backgroundDraw=previousStageMesh=false;
                mesaSetupDraw=~0u;FILE* mesaDraw=nullptr;if(!fopen_s(&mesaDraw,"draw-capture.mesa-draw","rb")){fscanf_s(mesaDraw,"%u",&mesaSetupDraw);fclose(mesaDraw);}
#ifdef TH155_UI_PRESENT_TRACE
                uiUVDraw=~0u;FILE* probe=nullptr;
                if((!captureCompact || GetFileAttributesA("draw-capture.ui-uv-active")!=INVALID_FILE_ATTRIBUTES) && !fopen_s(&probe,"draw-capture.ui-uv-probe","rb")){if(fscanf_s(probe,"%u %u %u",&uiUVDraw,&uiUVX,&uiUVY)!=3)uiUVDraw=~0u;fclose(probe);}
#endif
                memset(uiPrefixReadback,0,sizeof uiPrefixReadback);FILE* prefixes=nullptr;
                if(!fopen_s(&prefixes,"draw-capture.ui-prefixes","rb")){
                    unsigned index=0;for(unsigned n=0;n<8 && fscanf_s(prefixes,"%u",&index)==1;++n)if(index<256)uiPrefixReadback[index]=true;
                    fclose(prefixes);
                }
                mesa_setup_flag(1);
                load_words();save_words("state-before.txt");capturing=true;}}
    }
    return realPresent(chain,interval,flags);
}
static DWORD WINAPI install(void*) {
    // Only the fixed-base retail image is supported; the launcher checks its hash.
    if(GetModuleHandleW(0)!=(HMODULE)0x400000)return 1;
    const bool traceRandom=GetFileAttributesA("draw-capture.effects-rng")!=INVALID_FILE_ATTRIBUTES;
    effectVertices=GetFileAttributesA("draw-capture.effect-vertices")!=INVALID_FILE_ATTRIBUTES;
    battleRandom=GetFileAttributesA("draw-capture.battle-rng")!=INVALID_FILE_ATTRIBUTES;
    deferredRandomWindow=GetFileAttributesA("draw-capture.random-window")!=INVALID_FILE_ATTRIBUTES;
    randomWindowActive=!deferredRandomWindow;
    captureDefaultTextures=GetFileAttributesA("draw-capture.defaults")!=INVALID_FILE_ATTRIBUTES;
    captureTimeline=GetFileAttributesA("draw-capture.timeline")!=INVALID_FILE_ATTRIBUTES;
    captureTasks=GetFileAttributesA("draw-capture.tasks")!=INVALID_FILE_ATTRIBUTES;
    captureRandomConsumers=GetFileAttributesA("draw-capture.random-consumers")!=INVALID_FILE_ATTRIBUTES;
    stageSwitchRequested=GetFileAttributesA("draw-capture.bg46-switch")!=INVALID_FILE_ATTRIBUTES;
    traceScriptClock=GetFileAttributesA("draw-capture.script-clock")!=INVALID_FILE_ATTRIBUTES;
    FILE* control=0;
    if(!fopen_s(&control,"draw-capture.fixed-startup","rb")) {
        fixedStartup=fscanf_s(control,"%u %u %259s",&controlSeed,&controlStep,controlOutput,unsigned(sizeof(controlOutput)))==3;
        fclose(control);if(!fixedStartup || controlStep<2 || controlStep>1000)return 4;
    }
    ID3D11DeviceContext* c=0;IDXGISwapChain* s=0;
    for(unsigned wait=0;wait<((traceRandom || captureTimeline || captureDefaultTextures)?6000u:1u);++wait) {
        c=*(ID3D11DeviceContext**)0x8dae48;s=*(IDXGISwapChain**)0x8daea0;
        if(c && s)break;Sleep(5);
    }
    if(!c || !s)return 2;
    if(GetFileAttributesA("draw-capture.serial-effects")!=INVALID_FILE_ATTRIBUTES) {
        // This is an explicitly requested causal experiment, not an ordinary
        // natural-start capture. Retail's own dispatch flag runs each original
        // callback on the caller, without replacing particle or RNG routines.
        unsigned manager=*(unsigned*)0x8db0b8;
        if(!manager)return 3;
        serialPrevious=*(unsigned char*)(manager+0x1aac5);
        *(unsigned char*)(manager+0x1aac5)=1;serialEffects=true;
    }
    if(traceRandom) {
        // Private-process diagnostic only. Preserve the real virtual RNG call
        // and its returned 64 bits; record the consumer and generator index.
        void** entry=(void**)0x84867c;originalRandomNext=(RandomNext)*entry;
        DWORD old;VirtualProtect(entry,sizeof(void*),PAGE_READWRITE,&old);
        InterlockedExchangePointer(entry,(void*)&trace_random_next);DWORD unused;VirtualProtect(entry,sizeof(void*),old,&unused);
    }
    c->GetDevice(&device);
    memcpy(contextTable,*(void***)c,sizeof(contextTable));memcpy(swapTable,*(void***)s,sizeof(swapTable));
    realIndexed=(DrawIndexedFn)contextTable[12];realDraw=(DrawFn)contextTable[13];realPresent=(PresentFn)swapTable[8];
    contextTable[12]=(void*)&indexed_hook;contextTable[13]=(void*)&draw_hook;swapTable[8]=(void*)&present_hook;
    InterlockedExchangePointer((void*volatile*)c,contextTable);InterlockedExchangePointer((void*volatile*)s,swapTable);
    FILE* f=0;if(!fopen_s(&f,"draw-capture.attached","wb")){fputs("attached\n",f);fclose(f);}return 0;
}
BOOL WINAPI DllMain(HINSTANCE module,DWORD reason,LPVOID) {
    if(reason==DLL_PROCESS_ATTACH){DisableThreadLibraryCalls(module);HANDLE thread=CreateThread(0,0,install,0,0,0);if(thread)CloseHandle(thread);}return TRUE;
}
#else
// Explicit PID and absolute DLL path prevent attaching to an unrelated process.
int main(int argc,char** argv) {
    if(argc==2 && !strcmp(argv[1],"list")){HANDLE snapshot=CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS,0);PROCESSENTRY32 entry={sizeof(entry)};
        if(Process32First(snapshot,&entry))do{if(!strcmp(entry.szExeFile,"th155.exe"))printf("%lu\n",entry.th32ProcessID);}while(Process32Next(snapshot,&entry));
        CloseHandle(snapshot);return 0;}
    if(argc!=3)return 2;DWORD pid=strtoul(argv[1],0,10);HANDLE process=0;
    if(!strcmp(argv[1],"spawn")){
        // Retain the legitimate parent handle before retail's self-protection
        // changes access permissions. Injection still waits until the operator
        // has saved an uninstrumented paused reference.
        STARTUPINFOA startup={sizeof(startup)};PROCESS_INFORMATION info={};char command[]="th155.exe";
        if(!CreateProcessA(0,command,0,0,FALSE,0,0,0,&startup,&info))return 11;
        process=info.hProcess;pid=info.dwProcessId;CloseHandle(info.hThread);
        while(GetFileAttributesA("draw-capture.inject")==INVALID_FILE_ATTRIBUTES){if(WaitForSingleObject(process,100)==WAIT_OBJECT_0)return 12;}
        DeleteFileA("draw-capture.inject");
        if(GetFileAttributesA("draw-capture.effects-rng")!=INVALID_FILE_ATTRIBUTES || GetFileAttributesA("draw-capture.timeline")!=INVALID_FILE_ATTRIBUTES || GetFileAttributesA("draw-capture.defaults")!=INVALID_FILE_ATTRIBUTES) {
            // Retail scans loaded modules before graphics initialization. Wait
            // for its own device/swapchain rather than loading this diagnostic
            // DLL during that startup scan and causing the game to exit.
            unsigned context=0,swap=0;SIZE_T got;
            for(unsigned wait=0;wait<6000 && (!context || !swap);++wait) {
                if(WaitForSingleObject(process,5)==WAIT_OBJECT_0)return 12;
                ReadProcessMemory(process,(void*)0x8dae48,&context,4,&got);
                ReadProcessMemory(process,(void*)0x8daea0,&swap,4,&got);
            }
            if(!context || !swap)return 13;
        }
    }else if(!strncmp(argv[1],"handle:",7))process=(HANDLE)(uintptr_t)_strtoui64(argv[1]+7,0,10);
    else process=OpenProcess(PROCESS_CREATE_THREAD|PROCESS_QUERY_INFORMATION|PROCESS_VM_OPERATION|PROCESS_VM_WRITE|PROCESS_VM_READ,FALSE,pid);
    if(!process){fprintf(stderr,"OpenProcess %lu: %lu\n",pid,GetLastError());return 3;}
    char image[MAX_PATH];DWORD length=sizeof(image);
    if(!QueryFullProcessImageNameA(process,0,image,&length) || !strstr(image,"th155.exe")){CloseHandle(process);return 4;}
    FILE* file=0;if(fopen_s(&file,image,"rb")){CloseHandle(process);return 5;}
    HCRYPTPROV provider=0;HCRYPTHASH hash=0;CryptAcquireContextA(&provider,0,0,PROV_RSA_AES,CRYPT_VERIFYCONTEXT);
    CryptCreateHash(provider,CALG_SHA_256,0,0,&hash);unsigned char bytes[65536];size_t n;
    while((n=fread(bytes,1,sizeof(bytes),file))!=0)CryptHashData(hash,bytes,DWORD(n),0);fclose(file);
    DWORD size=32;unsigned char digest[32];CryptGetHashParam(hash,HP_HASHVAL,digest,&size,0);CryptDestroyHash(hash);CryptReleaseContext(provider,0);
    char hex[65];for(unsigned i=0;i<32;++i)sprintf_s(hex+2*i,3,"%02x",digest[i]);
    if(strcmp(hex,"fc6708094b53afa3c00584ecb6e9be14bbf57c2fcd568ef8017af27f8b8ee1f8")){CloseHandle(process);return 6;}
    char dll[MAX_PATH];if(!GetFullPathNameA(argv[2],sizeof(dll),dll,0))return 7;
    void* remote=VirtualAllocEx(process,0,strlen(dll)+1,MEM_COMMIT|MEM_RESERVE,PAGE_READWRITE);
    if(!remote || !WriteProcessMemory(process,remote,dll,strlen(dll)+1,0))return 8;
    HANDLE thread=CreateRemoteThread(process,0,0,(LPTHREAD_START_ROUTINE)GetProcAddress(GetModuleHandleA("kernel32.dll"),"LoadLibraryA"),remote,0,0);
    if(!thread)return 9;WaitForSingleObject(thread,10000);DWORD result=0;GetExitCodeThread(thread,&result);
    printf("pid=%lu image=%s sha256=%s module=%08lx\n",pid,image,hex,result);
    CloseHandle(thread);VirtualFreeEx(process,remote,0,MEM_RELEASE);CloseHandle(process);return result?0:10;
}
#endif
