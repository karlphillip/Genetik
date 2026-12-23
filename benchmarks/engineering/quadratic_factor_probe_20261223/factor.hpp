#pragma once
#include <ConstructiveInitializer.hpp>
#include <algorithm>
#include <cmath>
#include <optional>
#include <vector>

// Research helper for the frozen fixture. Use only on its quadratic monomial basis.
// Refit and evaluate the actual returned tree. Factoring may change binary64 rounding.
namespace quadratic_probe {
inline std::optional<Expression> tryPair(
    const std::vector<std::vector<unsigned>>& powers, const std::vector<double>& coefficients,
    const std::vector<std::pair<double, std::size_t>>& ranked, bool intercept,
    std::size_t dimensions, ExpressionLimits limits) {
    // At most eight active monomials. Each pair can save exactly two tree nodes.
    if (ranked.size() < 2 || ranked.size() > 8 || dimensions == 0 || dimensions > 8 ||
        coefficients.size() != powers.size() + 1)
        return {};
    std::size_t expanded = ranked.size() - 1 + (intercept ? 2 : 0);
    for (const auto& entry : ranked) {
        const auto i = entry.second;
        if (i >= powers.size() || powers[i].size() != dimensions)
            return {};
        std::size_t degree = 0;
        for (auto k : powers[i]) {
            if (k > 2)
                return {};
            degree += k;
        }
        if (degree < 1 || degree > 2)
            return {};
        expanded += 1 + 2 * degree;
    }
    if (expanded <= limits.maxNodes || expanded - 2 > limits.maxNodes)
        return {};
    auto unit = [&](double value) { return Expression::constant(std::copysign(1., value), dimensions, limits); };
    auto variable = [&](std::size_t v) { return Expression::variable(v, dimensions, limits); };
    auto mul = [&](const Expression& a, const Expression& b) {
        return Expression::binary(ExpressionKind::Multiply, a, b, limits);
    };
    auto add = [&](const Expression& a, const Expression& b) {
        return Expression::binary(ExpressionKind::Add, a, b, limits);
    };
    auto term = [&](std::size_t index, std::size_t omit) {
        auto expr = unit(coefficients.at(index + 1));
        for (std::size_t v = 0; v < dimensions; ++v)
            for (unsigned k = (v == omit ? 1u : 0u); k < powers[index][v]; ++k)
                expr = mul(expr, variable(v));
        return expr;
    };
    // First legal pair in ranked order, then ascending variable order.
    for (std::size_t a = 0; a < ranked.size(); ++a) {
        for (std::size_t b = a + 1; b < ranked.size(); ++b) {
            const auto i = ranked[a].second, j = ranked[b].second;
            for (std::size_t v = 0; v < dimensions; ++v) {
                if (!powers[i][v] || !powers[j][v])
                    continue;
                try {
                    std::vector<Expression> terms;
                    terms.push_back(mul(variable(v), add(term(i, v), term(j, v))));
                    if (intercept)
                        terms.push_back(unit(coefficients[0]));
                    for (std::size_t k = 0; k < ranked.size(); ++k)
                        if (k != a && k != b)
                            terms.push_back(term(ranked[k].second, dimensions));
                    // Join shallowest terms first to give the deep subtree room.
                    while (terms.size() > 1) {
                        std::stable_sort(terms.begin(), terms.end(), [](const auto& x, const auto& y) {
                            return x.depth() > y.depth();
                        });
                        auto merged = add(terms.back(), terms[terms.size() - 2]);
                        terms.pop_back();
                        terms.back() = std::move(merged);
                    }
                    if (terms.front().nodeCount() != expanded - 2)
                        throw std::logic_error("unexpected factorization size");
                    return terms.front();
                } catch (const std::length_error&) {
                    // This grouping cannot be materialized within the tree limits.
                }
            }
        }
    }
    return {};
}
} // namespace quadratic_probe
