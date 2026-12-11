// Original private-PE mouse/timer dispatch versus the production cursor policy.
// All cursor/position dependencies are recorded; no user cursor is read or changed.
#include "retail_image.h"
#include "../src/native_window_cursor.h"
#include <cstring>
static_assert(_MSC_FULL_VER==190024210 && sizeof(void*)==4,"Original compiler required");
namespace {
struct Call {
    unsigned code,a,b,c,d;
    bool operator==(const Call& other)const{return code==other.code && a==other.a && b==other.b && c==other.c && d==other.d;}
};
struct Context {
    std::vector<Call> log;
    int visible=0;
    bool fullscreen=false,real_timer=false;
    POINT screen={110,220};
};
Context* context;
void log(unsigned code,unsigned a=0,unsigned b=0,unsigned c=0,unsigned d=0){context->log.push_back({code,a,b,c,d});}
BOOL WINAPI position(LPPOINT point){*point=context->screen;log(1,point->x,point->y);return TRUE;}
BOOL WINAPI to_client(HWND window,LPPOINT point){point->x-=100;point->y-=200;log(2,unsigned(window),point->x,point->y);return TRUE;}
BOOL WINAPI kill_timer(HWND window,UINT_PTR id){log(3,unsigned(window),id);return context->real_timer?KillTimer(window,id):TRUE;}
UINT_PTR WINAPI set_timer(HWND window,UINT_PTR id,UINT interval,TIMERPROC proc){log(4,unsigned(window),id,interval,unsigned(proc));return context->real_timer?SetTimer(window,id,interval,proc):id;}
LONG WINAPI instance(HWND window,int index){log(5,unsigned(window),unsigned(index));return 0x1111;}
HCURSOR WINAPI load_cursor(HINSTANCE module,LPCSTR name){log(6,unsigned(module),unsigned(name));return nullptr;}
HCURSOR WINAPI set_cursor(HCURSOR cursor){log(7,unsigned(cursor));return nullptr;}
int WINAPI show_cursor(BOOL show){context->visible+=show?1:-1;log(8,show,unsigned(context->visible));return context->visible;}
HRESULT WINAPI fullscreen(void*,BOOL* value,void*){*value=context->fullscreen?TRUE:FALSE;log(9,*value);return S_OK;}
struct API {
    static BOOL position(LPPOINT p){return ::position(p);}
    static BOOL to_client(HWND w,LPPOINT p){return ::to_client(w,p);}
    static BOOL kill_timer(HWND w,UINT_PTR id){return ::kill_timer(w,id);}
    static UINT_PTR set_timer(HWND w,UINT_PTR id,UINT ms,TIMERPROC p){return ::set_timer(w,id,ms,p);}
    static LONG_PTR instance(HWND w){return ::instance(w,GWLP_HINSTANCE);}
    static HCURSOR load_cursor(HINSTANCE m,LPCSTR n){return ::load_cursor(m,n);}
    static HCURSOR set_cursor(HCURSOR c){return ::set_cursor(c);}
    static int show_cursor(BOOL b){return ::show_cursor(b);}
};
bool query_fullscreen(){BOOL state;fullscreen(nullptr,&state,nullptr);return state==TRUE;}
th155::NativeWindowCursor<API> timer_cursor;
unsigned real_ticks=0;
LRESULT CALLBACK timer_window(HWND window,UINT message,WPARAM key,LPARAM param){
    if(message==WM_TIMER)++real_ticks;
    if(timer_cursor.handle(window,message,key,param,query_fullscreen))return 0;
    return DefWindowProcW(window,message,key,param);
}
}
int main(int argc,char** argv){
    if(argc!=2 || !map_retail(argv[1]))return 2;
    const unsigned char entry[]={0x55,0x8b,0xec,0x81,0xec,0x98,0,0,0};
    if(std::memcmp(retail+0x23a70,entry,sizeof entry))return 3;
    auto patch=[](unsigned address,void* value){*reinterpret_cast<void**>(retail+address-0x400000)=value;};
    patch(0x7883f0,position);patch(0x788458,to_client);patch(0x7884a0,kill_timer);patch(0x788464,set_timer);
    patch(0x788468,instance);patch(0x788454,load_cursor);patch(0x7883ec,set_cursor);patch(0x7883f4,show_cursor);
    void* vtable[12]={};vtable[11]=fullscreen;struct Swap{void** table;};Swap object={vtable};
    *reinterpret_cast<Swap**>(retail+0x4daea0)=&object;retail[0x4dad03]=1;
    typedef LRESULT(__stdcall* WindowProc)(HWND,UINT,WPARAM,LPARAM,DWORD);
    auto original=reinterpret_cast<WindowProc>(retail+0x23a70);
    th155::NativeWindowCursor<API> native;
    Context retail_state,native_state;
    unsigned events=0,calls=0;
    auto check=[&](UINT message,WPARAM key,LPARAM param){
        const HWND window=reinterpret_cast<HWND>(0x1234);
        retail_state.log.clear();native_state.log.clear();
        context=&retail_state;const auto result=original(window,message,key,param,0);
        context=&native_state;const bool handled=native.handle(window,message,key,param,query_fullscreen);
        POINT anchor=*reinterpret_cast<POINT*>(retail+0x49af04);
        if(result || !handled || native.ticks!=*reinterpret_cast<int*>(retail+0x4dad10) ||
            native.anchor.x!=anchor.x || native.anchor.y!=anchor.y || retail_state.visible!=native_state.visible ||
            retail_state.log!=native_state.log){std::fprintf(stderr,"cursor difference at event%u\n",events+1);return false;}
        calls+=unsigned(retail_state.log.size());++events;return true;
    };
    if(native.anchor.x!=reinterpret_cast<POINT*>(retail+0x49af04)->x || native.anchor.y!=reinterpret_cast<POINT*>(retail+0x49af04)->y)return 4;
    if(!check(WM_TIMER,2,0) || !check(WM_MOUSEMOVE,0,MAKELPARAM(0,0)))return 5;
    for(unsigned i=0;i<9;++i)if(!check(WM_TIMER,1,0))return 6;
    if(!check(WM_MOUSEMOVE,0,MAKELPARAM(1,1)))return 7; // reset countdown without restarting timer
    for(unsigned i=0;i<10;++i)if(!check(WM_TIMER,1,0))return 8;
    if(!check(WM_MOUSEMOVE,0,MAKELPARAM(19,29)) || !check(WM_MOUSEMOVE,0,MAKELPARAM(20,29)))return 9;
    retail_state.fullscreen=native_state.fullscreen=true;
    if(!check(WM_MOUSEMOVE,0,MAKELPARAM(100,100)))return 10; // active countdown skips the mode query
    for(unsigned i=0;i<10;++i)if(!check(WM_TIMER,1,0))return 11;
    if(!check(WM_MOUSEMOVE,0,MAKELPARAM(-200,-200)))return 12;
    retail_state.fullscreen=native_state.fullscreen=false;
    retail_state.visible=native_state.visible=-3;
    if(!check(WM_MOUSEMOVE,0,MAKELPARAM(10,30)))return 13; // y boundary, negative show count
    for(unsigned i=0;i<10;++i)if(!check(WM_TIMER,1,0))return 14;
    retail_state.visible=native_state.visible=3;
    if(!check(WM_MOUSEMOVE,0,MAKELPARAM(10,20)) || !check(WM_TIMER,1,0))return 15;
    // A real hidden HWND verifies SetTimer/KillTimer delivery. Cursor calls and
    // positions remain recorded so this never changes the desktop cursor.
    Context real;real.real_timer=true;context=&real;
    WNDCLASSW wc={};wc.lpfnWndProc=timer_window;wc.hInstance=GetModuleHandleW(nullptr);wc.lpszClassName=L"TH155OwnedCursorTimer";
    if(!RegisterClassW(&wc))return 16;
    HWND window=CreateWindowW(wc.lpszClassName,L"",WS_OVERLAPPED,0,0,100,100,nullptr,nullptr,wc.hInstance,nullptr);
    if(!window)return 17;
    SendMessageW(window,WM_MOUSEMOVE,0,MAKELPARAM(0,0));
    const DWORD start=GetTickCount();
    while(real_ticks<10 && GetTickCount()-start<3000){MSG message;while(PeekMessageW(&message,nullptr,0,0,PM_REMOVE)){TranslateMessage(&message);DispatchMessageW(&message);}Sleep(1);}
    const bool real_pass=real_ticks==10 && timer_cursor.ticks==0 && timer_cursor.anchor.x==10 && timer_cursor.anchor.y==20;
    DestroyWindow(window);if(!real_pass)return 18;
    std::printf("{\"passed\":true,\"original_events\":%u,\"matched_api_calls\":%u,\"real_hidden_timer_ticks\":%u,\"original_entry\":\"0x423a70\",\"instruction_patches\":false,\"cursor_dependencies_recorded\":true,\"game_startup\":false}\n",events,calls,real_ticks);
}
