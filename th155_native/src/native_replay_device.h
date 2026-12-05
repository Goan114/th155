#pragma once
#include "native_player_input.h"

namespace th155 {
// Retail5698b0 updates counters from one16-bit recording word. Analog fields
// remain as initialized by BeginPlay;past EOF the device data is unchanged.
inline void native_replay_decode(NativePlayerInputData& data,unsigned word) {
    for(unsigned axis=0;axis<2;++axis){
        int& held=data.held[axis];int& released=data.released[axis];
        if(word&(1u<<(axis*2))){held=NativeSingleInput::decrement(held>0?0:held);released=0;}
        else if(word&(2u<<(axis*2))){held=NativeSingleInput::increment(held<0?0:held);released=0;}
        else{released=held;held=0;}
    }
    for(unsigned i=0;i<12;++i){
        int& held=data.held[2+i];int& released=data.released[2+i];
        if(word&(16u<<i)){held=NativeSingleInput::increment(held);released=0;}
        else{released=held;held=0;}
    }
}
inline unsigned native_replay_encode(const NativePlayerInputData& data) {
    unsigned word=data.held[0]<0?1:data.held[0]>0?2:0;
    word|=data.held[1]<0?4:data.held[1]>0?8:0;
    for(unsigned i=0;i<12;++i)if(data.held[2+i]>0)word|=16u<<i;
    return word;
}
}
