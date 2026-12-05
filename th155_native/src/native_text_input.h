#ifndef TH155_NATIVE_TEXT_INPUT_H
#define TH155_NATIVE_TEXT_INPUT_H
#include <windows.h>
#include <squirrel.h>
#include <string>
#include <vector>

namespace NativeTextInputVM {
struct Snapshot {
    std::string text,composition;
    std::vector<signed char> attr;
    unsigned cursor=0;
    bool active=false,finished=false;
};
// Register NativeTextInputHost. The session maps its methods into manbow.
void register_api(HSQUIRRELVM vm);
void set_window(void* window);
void set_keys(const unsigned char* directInputKeys);
// Call on the game/UI thread from WndProc before its normal dispatch. Return
// true only when this service supplied *result and consumed the message.
bool handle_message(HWND window,UINT message,WPARAM wparam,LPARAM lparam,LRESULT* result);
Snapshot snapshot();
void reset();
void terminate();
}
#endif
