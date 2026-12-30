#pragma once

// Benchmark-local implementation for the nine built-in scalar operators in the V2 panel.
#include <Expression.hpp>
#include <algorithm>
#include <bit>
#include <cfenv>
#include <cmath>
#include <cstdint>
#include <limits>
#include <numeric>
#include <optional>
#include <stdexcept>
#include <vector>

namespace postprocess {
using K = ExpressionKind;
enum class Policy { ExactArithmetic, CheckedBinary64 };
struct Result {
    Expression expression;
    std::vector<std::size_t> source; // Original postfix index for each surviving node.
};

namespace detail {
static_assert(std::numeric_limits<double>::is_iec559 && std::numeric_limits<double>::digits == 53);
struct Factor {
    std::uint64_t odd;
    int exponent;
};

// The magnitude of a finite nonzero double is odd * 2^exponent.
inline Factor factor(double x) {
    auto u = std::bit_cast<std::uint64_t>(x);
    int biased = static_cast<int>((u >> 52) & 2047);
    auto significand = u & ((std::uint64_t{1} << 52) - 1);
    if (biased)
        significand |= std::uint64_t{1} << 52;
    int shift = std::countr_zero(significand);
    return {significand >> shift, std::max(1, biased) - 1075 + shift};
}

// Check the already evaluated result. Integer division avoids overflow of
// the product of two 53-bit significands and works for subnormals too.
inline bool product(double a, double b, double r) {
    if (a == 0 || b == 0)
        return r == 0;
    if (r == 0 || (std::signbit(a) != std::signbit(b)) != std::signbit(r))
        return false;
    auto x = factor(a), y = factor(b), z = factor(r);
    return x.exponent + y.exponent == z.exponent && z.odd % x.odd == 0 && z.odd / x.odd == y.odd;
}
inline bool exact(K op, double a, double b, double r) {
    if (op == K::Multiply)
        return product(a, b, r);
    if (op == K::Divide)
        return b != 0 && product(r, b, a);
    if (op != K::Add && op != K::Subtract)
        return false;
    if (op == K::Subtract)
        b = -b;
    if (std::abs(a) < std::abs(b))
        std::swap(a, b);
    // FastTwoSum with the greater magnitude first. Here r is the native
    // rounded sum. A zero residual is equivalent to exact addition.
    volatile double recovered = r - a;
    return recovered == b;
}

inline bool supported(K k) {
    return k == K::Constant || k == K::Variable || k == K::Add || k == K::Subtract ||
           k == K::Multiply || k == K::Divide || k == K::Sin || k == K::Cos || k == K::Log ||
           k == K::Sqrt || k == K::Exp;
}
struct Frame {
    std::size_t first;
    std::optional<double> value;
};
} // namespace detail

// Strict round-to-nearest binary64 with gradual underflow, the same math
// environment at use time, and no trapping FP exceptions are assumed.
// The optional interval restricts NEW literals only. Never refit a rewritten tree here.
inline Result fold(const Expression& input, Policy policy,
                   double lower = -std::numeric_limits<double>::max(),
                   double upper = std::numeric_limits<double>::max()) {
    if (!std::isfinite(lower) || !std::isfinite(upper) || lower > upper)
        throw std::invalid_argument("invalid new-literal interval");
    if (std::fegetround() != FE_TONEAREST)
        throw std::invalid_argument("round-to-nearest required");
    if (input.nodeCount() > 63)
        throw std::length_error("probe supports up to 63 nodes");
    const auto original = input.nodes();
    for (const auto& node : original)
        if (!detail::supported(node.kind()))
            throw std::invalid_argument("unsupported operation");
    const auto limits = input.limits();
    std::vector<ExpressionNode> out;
    std::vector<std::size_t> source;
    std::vector<detail::Frame> stack;
    out.reserve(original.size());
    source.reserve(original.size());
    stack.reserve(original.size());
    for (std::size_t i = 0; i < original.size(); ++i) {
        const auto& node = original[i];
        const auto k = node.kind();
        detail::Frame here{out.size(), {}};
        if (k == K::Constant)
            here.value = node.constantValue();
        else if (k != K::Variable) {
            const auto arity = expressionArity(k);
            const auto first = stack.size() - arity;
            here.first = stack[first].first;
            auto left = stack[first].value;
            auto right = stack.back().value;
            stack.resize(first);
            if (left && right) {
                if (arity == 2) {
                    here.value = genetik_detail::scalarBinary(k, *left, *right, [] {});
                    if (here.value && policy == Policy::ExactArithmetic &&
                        !detail::exact(k, *left, *right, *here.value))
                        here.value.reset();
                } else if (policy == Policy::CheckedBinary64) {
                    here.value = genetik_detail::scalarUnary(k, *left, 0, [] {});
                }
            }
        }
        // Keep a valid intermediate value even if it cannot be a literal.
        // Its parent may still be admissible, e.g. (2*2)-2 with a bound of 2.
        if (k != K::Constant && here.value && std::isfinite(*here.value) &&
            std::abs(*here.value) <= limits.maxAbsConstant && *here.value >= lower &&
            *here.value <= upper) {
            out.erase(out.begin() + here.first, out.end());
            source.resize(here.first);
            out.push_back(ExpressionNode::constant(*here.value));
        } else
            out.push_back(node);
        source.push_back(i);
        stack.push_back(here);
    }
    return {Expression(out, input.variableCount(), limits), std::move(source)};
}
} // namespace postprocess
