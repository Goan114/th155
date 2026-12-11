// Initialized retail window procedure423a70: preserve DirectInput ownership of
// ordinary/system keys and ignore the two exact power-management commands.
#ifndef TH155_NATIVE_WINDOW_MESSAGES_H
#define TH155_NATIVE_WINDOW_MESSAGES_H
#include <windows.h>
namespace th155 {
inline bool native_window_message_suppressed(UINT message,WPARAM key) {
    if(message==WM_KEYDOWN || message==WM_SYSKEYUP)return true;
    if(message==WM_SYSKEYDOWN)return key!=VK_F4;
    // Retail compares the complete WPARAM; it does not mask its low bits.
    return message==WM_SYSCOMMAND && (key==SC_SCREENSAVE || key==SC_MONITORPOWER);
}
}
#endif
