#pragma once
#include <Expression.hpp>
#include <Regression.hpp>
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <numeric>
#include <random>
#include <stdexcept>
#include <utility>
#include <vector>

namespace comparison {
using Points = std::vector<std::vector<double>>;

// Probe only coordinates whose observed training range contains zero.
// Anchor the other coordinates at training midranges, independent of responses.
inline Points probes(const std::vector<RegressionRow>& rows) {
    if (rows.empty() || rows.front().inputs.empty()) throw std::invalid_argument("empty input");
    auto lo = rows.front().inputs;
    auto hi = lo;
    for (const auto& row : rows) {
        if (row.inputs.size() != lo.size()) throw std::invalid_argument("ragged input");
        for (std::size_t j = 0; j < lo.size(); ++j) {
            if (!std::isfinite(row.inputs[j])) throw std::invalid_argument("nonfinite input");
            lo[j] = std::min(lo[j], row.inputs[j]);
            hi[j] = std::max(hi[j], row.inputs[j]);
        }
    }
    auto center = lo;
    for (std::size_t j = 0; j < lo.size(); ++j) center[j] = std::midpoint(lo[j], hi[j]);
    Points out{center};
    for (double zero : {0.0, -0.0}) {
        auto joint = center;
        bool projected = false;
        for (std::size_t j = 0; j < lo.size(); ++j) {
            if (lo[j] > 0 || hi[j] < 0) continue;
            auto p = center;
            joint[j] = p[j] = zero;
            projected = true;
            out.push_back(std::move(p));
        }
        if (projected) out.push_back(std::move(joint));
    }
    return out;
}

inline bool valid(const Expression& e, const Points& points) {
    for (const auto& p : points) {
        const auto v = e.evaluate(p);
        if (!v.valid() || !std::isfinite(v.value())) return false;
    }
    return true;
}

// Only used for diversity. Preserve the argument tree and variable indices.
using Shape = std::vector<std::pair<ExpressionKind, std::size_t>>;
inline Shape shape(const Expression& e) {
    Shape key;
    for (const auto& n : e.nodes()) {
        key.emplace_back(n.kind(), n.kind() == ExpressionKind::Variable ? n.variableIndex() : 0);
    }
    return key;
}

// Same proposal count in both variants. Draw a control operator once per
// variable pair per dataset. Keep it fixed across generations and wrappers.
template<class Emit>
void propose(std::size_t dims, std::uint64_t seed, bool randomControl,
             ExpressionLimits limits, Emit emit) {
    if (dims < 2 || dims > 3) throw std::invalid_argument("screen supports 2 or 3 variables");
    using K = ExpressionKind;
    constexpr std::array binary{K::Add, K::Subtract, K::Multiply};
    std::mt19937_64 rng(seed ^ 0xA64D18B232FCEE51ULL);
    std::uniform_int_distribution<std::size_t> pick(0, binary.size()-1);
    for (std::size_t i = 0; i < dims; ++i) {
        for (std::size_t j = i+1; j < dims; ++j) {
            const auto inner = randomControl ? binary[pick(rng)] : K::Multiply;
            const auto arg = Expression::binary(inner, Expression::variable(i, dims, limits),
                                               Expression::variable(j, dims, limits), limits);
            for (const auto op : {K::Sin, K::Cos, K::Exp}) {
                emit(Expression::unary(op, arg, limits), i, j, inner, op);
            }
        }
    }
}
} // namespace comparison
