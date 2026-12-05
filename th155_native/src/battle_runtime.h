#ifndef TH155_BATTLE_RUNTIME_H
#define TH155_BATTLE_RUNTIME_H

#include "battle_state.h"
#include "native_audio_events.h"
#include "native_input_state.h"
#include "native_actor_draw.h"

extern "C" {
int start_battle();
int start_replay_battle(const int* seed);
int read_battle_ended();
const char* advance_battle(int left,int right,int fps);
int read_battle_state(th155::BattleState* output);
unsigned read_battle_random_state();
int read_battle_window_mode(int* fullscreen,int* vsync);
void set_battle_input(const th155::NativeRawInput* input);
int read_battle_binding_mask(int side,int device);
void take_battle_audio(th155::AudioEvents* events);
void read_battle_actor_draws(th155::NativeActorFrame* frame);
void stop_battle();
}

#endif
