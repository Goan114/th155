#pragma once

#include <algorithm>
#include <cstdint>
#include <stdexcept>
#include <vector>

namespace th155 {

// PAT v17 durations are in logical updates. Controller time uses hundredths.
class PatTake {
public:
    PatTake(const std::vector<std::uint16_t>& durations, bool loop) : loop_(loop) {
        if (durations.empty() || durations.size() > 255)
            throw std::invalid_argument("invalid PAT key count");
        std::uint32_t end = 0;
        for (auto duration : durations) {
            end += 100u * duration;
            ends_.push_back(end);
        }
        if (end == 0) throw std::invalid_argument("empty PAT timeline");
    }

    std::size_t key_at(std::uint32_t raw) const {
        if (!loop_ && raw >= length()) throw std::out_of_range("finished PAT take");
        const auto phase = loop_ ? raw % length() : raw;
        return std::upper_bound(ends_.begin(), ends_.end(), phase) - ends_.begin();
    }

    std::uint32_t length() const { return ends_.back(); }
    bool loops() const { return loop_; }

private:
    std::vector<std::uint32_t> ends_;
    bool loop_;
};

struct PatCursor {
    std::size_t take = 0;
    std::uint32_t raw = 0;

    // Caller handles script callbacks and motion changes on completion.
    // This path models a single normal-speed update, or a suspended update.
    bool advance(const std::vector<PatTake>& motion, bool suspended) {
        const auto& clip = motion.at(take);
        if (suspended) return false;
        raw += 100;
        if (clip.loops() || raw < clip.length()) return false;
        if (take + 1 == motion.size()) return true;
        ++take;
        raw = 0;
        return false;
    }
};

}  // namespace th155
