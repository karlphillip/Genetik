#pragma once
#include <array>
#include <cmath>

namespace genetik_guarded_coefficient_detail {
// Two binary64 components for the QR model. Never used to score a candidate.
// The narrow input envelope avoids large exponents. These operations are
// approximations, not a general multiple-precision or interval library.
struct Wide {
    double hi = 0, lo = 0;
    Wide() = default;
    Wide(double h, double l = 0) : hi(h), lo(l) {}
    static Wide sum(double a, double b) {
        const double s = a + b;
        const double v = s - a;
        return {s, (a - (s - v)) + (b - v)};
    }
    friend Wide operator-(Wide a) {
        return {-a.hi, -a.lo};
    }
    friend Wide operator+(Wide a, Wide b) {
        auto t = sum(a.hi, b.hi);
        return sum(t.hi, t.lo + (a.lo + b.lo));
    }
    friend Wide operator-(Wide a, Wide b) {
        return a + (-b);
    }
    friend Wide operator*(Wide a, Wide b) {
        double p = a.hi * b.hi;
        return sum(p, std::fma(a.hi, b.hi, -p) + (a.hi * b.lo + a.lo * b.hi));
    }
    friend Wide operator/(Wide a, Wide b) {
        double q = a.hi / b.hi;
        return sum(q, (a - b * q).hi / b.hi);
    }
};
inline Wide root(Wide a) {
    double s = std::sqrt(a.hi);
    return Wide::sum(s, (a - Wide(s) * s).hi / (2 * s));
}

// On |x| <= 4, reduce to |x/16| <= 1/4. The first omitted
// Taylor term at degree 24 is below 6e-41 before doubling.
inline const std::array<Wide, 25>& coefficients() {
    static const auto table = []() {
        std::array<Wide, 25> v{};
        v[0] = 1;
        for (int i = 1; i <= 24; ++i)
            v[i] = v[i - 1] / double(i);
        return v;
    }();
    return table;
}
inline Wide exponential(Wide x) {
    const auto& reciprocalFactorials = coefficients();
    x = x * 0.0625;
    Wide v = reciprocalFactorials[24];
    for (int j = 23; j >= 0; --j)
        v = reciprocalFactorials[j] + x * v;
    for (int i = 0; i < 4; ++i)
        v = v * v;
    return v;
}
inline std::array<Wide, 2> sinCos(Wide x) {
    const auto& reciprocalFactorials = coefficients();
    x = x * 0.0625;
    Wide z = -(x * x);
    Wide s = reciprocalFactorials[23], c = reciprocalFactorials[24];
    for (int j = 21; j >= 1; j -= 2) {
        s = reciprocalFactorials[j] + z * s;
        c = reciprocalFactorials[j + 1] + z * c;
    }
    s = x * s;
    c = 1 + z * c;
    for (int i = 0; i < 4; i++) {
        Wide t = s * c * 2;
        c = c * c - s * s;
        s = t;
    }
    return {s, c};
}
} // namespace genetik_guarded_coefficient_detail
