#ifndef TH155_NATIVE_INPUT_H
#define TH155_NATIVE_INPUT_H
#include <windows.h>
#include <memory>
#include "native_input_state.h"
namespace th155 {
class NativeInput {
    struct Impl;std::unique_ptr<Impl> impl;
public:
    explicit NativeInput(HWND window);~NativeInput();
    const NativeRawInput& poll();
};
}
#endif
