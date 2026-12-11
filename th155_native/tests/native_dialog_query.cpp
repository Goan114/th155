// Inspect and acknowledge one OS modal in a private Wine prefix, not the VM.
#include <windows.h>
#include <cstdio>
#include <cstdlib>
#include <cwchar>
#include <vector>
static_assert(_MSC_FULL_VER==190024210 && sizeof(void*)==4,"Original x86 compiler required");
static BOOL CALLBACK dialogs(HWND w,LPARAM p){
    wchar_t cls[64];GetClassNameW(w,cls,64);
    if(IsWindowVisible(w) && !std::wcscmp(cls,L"#32770"))reinterpret_cast<std::vector<HWND>*>(p)->push_back(w);
    return TRUE;
}
static void text(HWND w){
    wchar_t value[2048]={};DWORD_PTR result=0;
    SendMessageTimeoutW(w,WM_GETTEXT,2048,reinterpret_cast<LPARAM>(value),SMTO_ABORTIFHUNG,1000,&result);
    std::putchar('[');for(unsigned i=0;value[i];++i)std::printf("%s%u",i?",":"",unsigned(value[i]));std::putchar(']');
}
static BOOL CALLBACK child(HWND w,LPARAM p){
    auto count=reinterpret_cast<unsigned*>(p);wchar_t cls[64];GetClassNameW(w,cls,64);
    std::printf("%s{\"id\":%d,\"class_utf16\":[",(*count)++?",":"",GetDlgCtrlID(w));
    for(unsigned i=0;cls[i];++i)std::printf("%s%u",i?",":"",unsigned(cls[i]));
    std::printf("],\"text_utf16\":");text(w);std::putchar('}');return TRUE;
}
int main(int argc,char** argv){
    const DWORD timeout=argc>1?std::strtoul(argv[1],nullptr,10):90000;const DWORD began=GetTickCount();
    std::fprintf(stderr,"dialog query entered: tick=%lu timeout=%lu ss_attributes=%lu\n",began,timeout,GetFileAttributesA("ss"));
    std::vector<HWND> found;
    do{found.clear();EnumWindows(dialogs,reinterpret_cast<LPARAM>(&found));if(!found.empty())break;Sleep(20);}while(GetTickCount()-began<timeout);
    if(found.size()!=1){std::printf("{\"found\":false,\"count\":%u}\n",unsigned(found.size()));return 2;}
    HWND w=found[0];DWORD pid=0;GetWindowThreadProcessId(w,&pid);
    std::printf("{\"found\":true,\"pid\":%u,\"ansi_code_page\":%u,\"title_utf16\":",unsigned(pid),GetACP());text(w);
    std::printf(",\"children\":[");unsigned count=0;EnumChildWindows(w,child,reinterpret_cast<LPARAM>(&count));
    std::printf("],\"acknowledged_OK\":true}\n");std::fflush(stdout);
    PostMessageW(w,WM_COMMAND,MAKEWPARAM(IDOK,BN_CLICKED),0);return 0;
}
