// Initialized retail423a70 mouse/timer branches. The API seam keeps the actual
// cursor calls observable in component checks without touching the user's cursor.
#ifndef TH155_NATIVE_WINDOW_CURSOR_H
#define TH155_NATIVE_WINDOW_CURSOR_H
#include <windows.h>
#include <cstdlib>
namespace th155 {
struct NativeWindowCursorAPI {
    static BOOL position(LPPOINT point){return GetCursorPos(point);}
    static BOOL to_client(HWND window,LPPOINT point){return ScreenToClient(window,point);}
    static BOOL kill_timer(HWND window,UINT_PTR id){return KillTimer(window,id);}
    static UINT_PTR set_timer(HWND window,UINT_PTR id,UINT interval,TIMERPROC proc){return SetTimer(window,id,interval,proc);}
    static LONG_PTR instance(HWND window){return GetWindowLongPtrW(window,GWLP_HINSTANCE);}
    static HCURSOR load_cursor(HINSTANCE module,LPCSTR name){return LoadCursorA(module,name);}
    static HCURSOR set_cursor(HCURSOR cursor){return SetCursor(cursor);}
    static int show_cursor(BOOL show){return ShowCursor(show);}
};
template<class API=NativeWindowCursorAPI> struct NativeWindowCursor {
    int ticks=0;
    POINT anchor={-90,-90}; // retail89af04 initial value
    static void hide(){API::set_cursor(nullptr);while(API::show_cursor(FALSE)>0){}}
    template<class Fullscreen> bool handle(HWND window,UINT message,WPARAM key,LPARAM param,Fullscreen fullscreen){
        if(message==WM_TIMER){
            if(key==1 && (ticks=int(unsigned(ticks)-1))<=0){
                API::position(&anchor);API::to_client(window,&anchor);API::kill_timer(window,1);hide();
            }
            return true;
        }
        if(message!=WM_MOUSEMOVE)return false;
        if(ticks>0){ticks=10;return true;}
        const int x=short(LOWORD(param)),y=short(HIWORD(param));
        if(fullscreen() || (std::abs(int(anchor.x)-x)<10 && std::abs(int(anchor.y)-y)<10)){hide();return true;}
        API::set_timer(window,1,100,nullptr);
        API::set_cursor(API::load_cursor(reinterpret_cast<HINSTANCE>(API::instance(window)),MAKEINTRESOURCEA(32512)));
        ticks=10;
        while(API::show_cursor(TRUE)<0){}
        return true;
    }
};
}
#endif
