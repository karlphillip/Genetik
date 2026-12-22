// Regression: the isolated constructor diagnostic must use exactly the same
// training rows as the production engineering benchmark for all three modes.
#define main equation_discovery_driver_main
#include "driver.cpp"
#undef main

#include <cassert>
#include <cmath>
#include <cstdint>

namespace {
std::vector<RegressionRow> diagnosticRows(const Law &law, std::uint64_t dataSeed, unsigned mode) {
    std::mt19937_64 g(dataSeed);
    constexpr double lo = 0.15, hi = 1.6;
    std::vector<RegressionRow> out;
    out.reserve(128);
    for (std::size_t i = 0; i < 128; ++i) {
        std::vector<double> x(2);
        for (auto &v : x) {
            std::uniform_real_distribution<double> u(lo, hi);
            v = u(g);
            if (mode == 1) {
                v = 0.5 * (u(g) + u(g));
            } else if (mode == 2) {
                // Match driver.cpp::rows: instantiate per coordinate, so its
                // cached normal variate cannot alter the next coordinate.
                std::normal_distribution<double> q((lo + hi) / 2, (hi - lo) / 5);
                v = std::clamp(q(g), lo, hi);
            }
        }
        out.push_back({x, f(5, law, x)});
    }
    return out;
}
} // namespace

int main() {
    for (unsigned mode = 0; mode < 3; ++mode) {
        const std::uint64_t dataSeed = 77121 + mode;
        assert(dataSeed % 3 == mode);
        const auto law = makeLaw(5, dataSeed - 0x10000);
        const auto expected = rows(5, law, 128, dataSeed, false);
        const auto actual = diagnosticRows(law, dataSeed, mode);
        assert(actual.size() == expected.size());
        for (std::size_t i = 0; i < actual.size(); ++i) {
            assert(actual[i].inputs == expected[i].inputs);
            assert(actual[i].target == expected[i].target);
        }
    }
}
