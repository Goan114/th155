#pragma once

#include <cstdint>

namespace th155 {

struct FightClockResult {
    std::int32_t remaining;
    bool flash_and_play_warning;
    bool begin_time_up;
};

// VS PLAYER, after both teams pass CheckKO. time_unit is positive.
// The caller owns the gauge, sound and round transitions.
constexpr FightClockResult advance_fight_clock(
    std::int32_t remaining, std::int32_t time_unit, bool time_stopped,
    bool counting, bool time_up_enabled) {
    if (time_stopped || !counting || remaining < 0) {
        return {remaining, false, false};
    }
    const auto next = remaining > 0 ? remaining - 1 : 0;
    const bool warn = next > 0 && next < 10LL * time_unit && next % time_unit == 0;
    return {next, warn, next == 0 && time_up_enabled};
}

}  // namespace th155
