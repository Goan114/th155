#ifndef TH155_NATIVE_AUDIO_VM_H
#define TH155_NATIVE_AUDIO_VM_H
#include <squirrel.h>
#include "native_audio_events.h"
namespace NativeAudioVM {
void register_api(HSQUIRRELVM vm);
void advance_clock();
void take_events(th155::AudioEvents& events);
}
#endif
