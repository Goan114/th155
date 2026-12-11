// Retail40e6e0 caches the requested mode and ignores SetFullscreenState's
// HRESULT. A refused request still updates the cache and the vsync setting.
#ifndef TH155_NATIVE_WINDOW_MODE_H
#define TH155_NATIVE_WINDOW_MODE_H
#include <windows.h>
namespace th155 {
template<class SwapChain> inline void native_window_mode_apply(SwapChain* swap,bool& fullscreen,bool& vsync,bool requested,bool sync){
    const bool changed=requested!=fullscreen;fullscreen=requested;
    if(swap && changed)swap->SetFullscreenState(requested?TRUE:FALSE,nullptr);
    vsync=sync;
}
}
#endif
