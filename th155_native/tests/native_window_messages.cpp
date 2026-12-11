// Execute the original initialized window message branches in a private PE
// mapping. Only DefWindowProcA's imported dependency is replaced by a recorder;
// no original instruction bytes, live game or user windows are modified.
#include "retail_image.h"
#include "../src/native_window_messages.h"
static_assert(_MSC_FULL_VER==190024210 && sizeof(void*)==4,"Original compiler required");
static unsigned calls;
static HWND seen_window;
static UINT seen_message;
static WPARAM seen_key;
static LPARAM seen_param;
static LRESULT WINAPI record_default(HWND window,UINT message,WPARAM key,LPARAM param) {
    ++calls;seen_window=window;seen_message=message;seen_key=key;seen_param=param;return 0x5a17;
}
int main(int argc,char** argv) {
    if(argc!=2 || !map_retail(argv[1]))return 2;
    const unsigned char entry[]={0x55,0x8b,0xec,0x81,0xec,0x98,0,0,0};
    if(std::memcmp(retail+0x23a70,entry,sizeof entry))return 3;
    // The retail callback returns with ret14h. The fifth stack word is unused
    // by these branches; supply it explicitly instead of relying on OS fixups.
    typedef LRESULT(__stdcall* WindowProc)(HWND,UINT,WPARAM,LPARAM,DWORD);
    auto original=reinterpret_cast<WindowProc>(retail+0x23a70);
    *reinterpret_cast<void**>(retail+0x38846c)=reinterpret_cast<void*>(&record_default);
    retail[0x4dad03]=1; // initialized gate, private mapped state only
    struct Case {UINT message;WPARAM key;};
    const Case cases[]={
        {WM_KEYDOWN,VK_F10},{WM_KEYDOWN,'A'},{WM_KEYDOWN,VK_RETURN},
        {WM_SYSKEYDOWN,VK_MENU},{WM_SYSKEYDOWN,VK_RETURN},{WM_SYSKEYDOWN,VK_F10},
        {WM_SYSKEYDOWN,VK_F4},{WM_SYSKEYUP,VK_MENU},{WM_SYSKEYUP,VK_F4},
        {WM_SYSCOMMAND,SC_SCREENSAVE},{WM_SYSCOMMAND,SC_MONITORPOWER},
        {WM_SYSCOMMAND,SC_SCREENSAVE+1},{WM_SYSCOMMAND,SC_MONITORPOWER+1},
        {WM_SYSCOMMAND,SC_CLOSE},{WM_SYSCOMMAND,SC_KEYMENU},
        {WM_KEYUP,VK_F10},{WM_CHAR,'A'},{WM_APP+1,0}
    };
    unsigned blocked=0,forwarded=0;
    for(const auto& c:cases){
        calls=0;const HWND window=reinterpret_cast<HWND>(0x1234);const LPARAM param=0x20380001;
        const auto result=original(window,c.message,c.key,param,0);
        const bool suppress=th155::native_window_message_suppressed(c.message,c.key);
        if((calls==0)!=suppress || result!=(suppress?0:0x5a17))return 4;
        if(calls){
            if(calls!=1 || seen_window!=window || seen_message!=c.message || seen_key!=c.key || seen_param!=param)return 5;
            ++forwarded;
        }else ++blocked;
    }
    std::printf("{\"passed\":true,\"cases\":%u,\"suppressed\":%u,\"forwarded\":%u,\"original_entry\":\"0x423a70\",\"import_recorder\":\"DefWindowProcA\",\"instruction_patches\":false,\"game_startup\":false}\n",unsigned(sizeof cases/sizeof *cases),blocked,forwarded);
}
