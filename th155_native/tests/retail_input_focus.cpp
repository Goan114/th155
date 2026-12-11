// Observe real original XInput calls across focus changes. Forward the SDK
// call and its result unchanged; never write VM, actor or input-state values.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <Xinput.h>
#include <cstdio>
using Query=DWORD(WINAPI*)(DWORD,XINPUT_STATE*);
static Query original=nullptr;
static volatile LONG active=0,background=0;
static DWORD WINAPI observe_query(DWORD slot,XINPUT_STATE* state){
    const DWORD result=original(slot,state);
    const HWND window=*reinterpret_cast<HWND*>(0x8dad30);
    InterlockedIncrement(window && GetForegroundWindow()==window?&active:&background);
    return result;
}
static DWORD WINAPI observe(void*){
    for(unsigned wait=0;wait<200 && !GetModuleHandleA("xinput9_1_0.dll");++wait)Sleep(100);
    if(!GetModuleHandleA("xinput9_1_0.dll"))return 1;
    auto entry=reinterpret_cast<Query*>(0x788520);original=*entry;
    DWORD protection;if(!VirtualProtect(entry,sizeof *entry,PAGE_READWRITE,&protection))return 2;
    InterlockedExchangePointer(reinterpret_cast<void* volatile*>(entry),reinterpret_cast<void*>(observe_query));
    DWORD ignored;VirtualProtect(entry,sizeof *entry,protection,&ignored);
    FILE* file=std::fopen("retail-replay-state.tsv","wb");if(!file)return 3;
    for(;;){
        const HWND window=*reinterpret_cast<HWND*>(0x8dad30),foreground=GetForegroundWindow();
        std::fprintf(file,"INPUT_FOCUS %lu %08lx %08lx %ld %ld\n",GetTickCount(),reinterpret_cast<unsigned long>(window),reinterpret_cast<unsigned long>(foreground),active,background);
        std::fflush(file);Sleep(100);
    }
}
BOOL WINAPI DllMain(HINSTANCE instance,DWORD reason,LPVOID){
    if(reason==DLL_PROCESS_ATTACH){DisableThreadLibraryCalls(instance);auto thread=CreateThread(nullptr,0,observe,nullptr,0,nullptr);if(thread)CloseHandle(thread);}
    return TRUE;
}
