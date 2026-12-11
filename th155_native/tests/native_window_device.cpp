// Exercise the actual renderer's window/swap-chain branch without showing a
// window, starting a game, modifying player files or saving image captures.
#include "../src/native_renderer.h"
#include <cstdio>
#include <exception>
#include <cstring>
static_assert(_MSC_FULL_VER==190024210 && sizeof(void*)==4,"Original compiler required");
int main(int argc,char** argv) {
    if(argc!=2 && (argc!=3 || std::strcmp(argv[2],"--warp")))return 2;
    const bool warp=argc==3;
    const HWND window=CreateWindowW(L"STATIC",L"TH155 owned hidden device probe",WS_OVERLAPPEDWINDOW,
        0,0,1280,720,nullptr,nullptr,GetModuleHandleW(nullptr),nullptr);
    if(!window)return 3;
    int result=0;
    try{
        th155::NativeRenderer renderer(window,warp,argv[1]);
        renderer.set_window_mode(false,false);
        if(renderer.observe_fullscreen()!=0)return 6;
        renderer.update("MENU|[]");renderer.draw();renderer.present();
        // fopen cannot open an existing directory for writing. Retail4375a0
        // drops this snapshot and returns to the caller; the renderer remains usable.
        renderer.capture_png(".");renderer.present();
        if(IsWindowVisible(window) || renderer.missing_visuals())result=4;
    }catch(const std::exception& e){std::fprintf(stderr,"%s\n",e.what());result=5;}
    DestroyWindow(window);
    if(!result)std::printf("{\"passed\":true,\"warp\":%s,\"hidden_window\":true,\"actual_renderer_swap_chain\":true,\"rendered_frames\":1,\"png_open_failure_continued\":true,\"game_startup\":false}\n",warp?"true":"false");
    return result;
}
