// Original4cba10 global latch and4c75a0 post-refresh root flag filtering.
#ifndef TH155_NATIVE_EFFECT_MASK_H
#define TH155_NATIVE_EFFECT_MASK_H
#include <cstdint>
namespace th155 {
struct NativeEffectMask {
    std::uint32_t value=~std::uint32_t(0);
    void set(std::uint32_t mask){value=mask;}
    std::uint32_t flags(std::uint32_t group,std::uint32_t before)const {
        return (group&value)?before:before|1u;
    }
};
}
#endif
