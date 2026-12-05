#ifndef TH155_NATIVE_FADE_VM_H
#define TH155_NATIVE_FADE_VM_H
#include <squirrel.h>

namespace NativeFadeVM {
struct State {float alpha,red,green,blue;bool visible;};
// Register a private fade-only Rectangle class, preserving the caller's stack.
// This owns no renderer/world object and has no render-slot registration API.
void register_api(HSQUIRRELVM vm);
// object must be a live, externally retained HSQOBJECT. Does not touch a VM
// stack, perform property lookup, invoke callbacks, or modify output on false.
bool snapshot(const HSQOBJECT& object,State& output);
}
#endif
