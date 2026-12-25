#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <stdexcept>
#include <vector>

namespace reserved {
struct Pair {
    std::size_t a{}, b{};
    double mse{}, rounded{};
};
inline bool less(const Pair& x, const Pair& y) {
    if (x.rounded != y.rounded) return x.rounded < y.rounded;
    if (x.a != y.a) return x.a < y.a;
    return x.b < y.b;
}

struct Ranking {
    std::array<Pair, 8> entries{};
    std::size_t size{}, finite{};
    void insert(const Pair& p) {
        ++finite;
        if (size == entries.size() && !less(p, entries.back())) return;
        if (size < entries.size()) ++size;
        auto at = size - 1;
        while (at && less(p, entries[at-1])) {
            entries[at] = entries[at-1];
            --at;
        }
        entries[at] = p;
    }
};

struct Both {
    Ranking original, augmented;
    std::size_t projections{};
};

// The augmented feature ordering contains the original order as a subsequence.
// Indices in either ranking point into that same array. No QR solves here.
template<class Score>
Both rank(const std::vector<bool>& original, Score score) {
    const auto n = original.size();
    if (n > 2000) throw std::length_error("pair candidate limit exceeded");
    Both out;
    for (std::size_t i = 0; i < n; ++i) {
        for (std::size_t j = i+1; j < n; ++j) {
            ++out.projections;
            const auto v = score(i,j);
            if (!std::isfinite(v)) continue;
            const Pair p{i,j,v,std::round(v*1e14)/1e14};
            out.augmented.insert(p);
            if (original[i] && original[j]) out.original.insert(p);
        }
    }
    return out;
}
} // namespace reserved
