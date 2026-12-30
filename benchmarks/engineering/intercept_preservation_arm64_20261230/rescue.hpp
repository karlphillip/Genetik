// Benchmark only. Zero-based slot indices refer to the first eight starts.
#pragma once
#include <array>
#include <cmath>
#include <cstddef>
#include <optional>
#include <stdexcept>

namespace rescue {
enum class Mode { ranked, uniform };

struct Start {
    std::size_t attempts;
    double relative;
};

inline std::optional<std::size_t> choose(const std::array<Start, 8>& starts, std::size_t spent,
                                         bool admitted, Mode mode, unsigned draw) {
    if (spent > 1152 || draw >= 840 || (mode != Mode::ranked && mode != Mode::uniform))
        throw std::invalid_argument("invalid route or budget");
    std::array<std::size_t, 8> eligible{};
    std::size_t used = 0, count = 0, best = 0;
    for (std::size_t i = 0; i < starts.size(); ++i) {
        const auto& s = starts[i];
        if (!s.attempts || s.attempts > 128)
            throw std::invalid_argument("invalid ordinary start cost");
        used += s.attempts;
        if (s.attempts != 128 || !std::isfinite(s.relative) || s.relative < 0)
            continue;
        if (!count || s.relative < starts[best].relative)
            best = i;
        eligible[count++] = i;
    }
    if (spent < used || spent - used > 128)
        throw std::invalid_argument("inconsistent retry accounting");
    if (admitted || spent > 1024 || !count)
        return std::nullopt;
    // 840 is divisible by every possible nonzero eligible count.
    return mode == Mode::ranked ? best : eligible[draw % count];
}
} // namespace rescue
