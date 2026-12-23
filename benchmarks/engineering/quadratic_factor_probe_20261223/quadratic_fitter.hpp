#pragma once

// Standalone engineering prototype for a bounded, training-only quadratic
// equation proposal. This header is intentionally outside genetik/ and is not
// part of the production API.
#include <ConstructiveInitializer.hpp>
#include <RationalFunctionRegression.hpp>

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <numeric>
#include <optional>
#include <string>
#include <utility>
#include <vector>

namespace genetik_quadratic_probe {

enum class Decline {
    None, InvalidInput, ResourceLimit, FeatureLimit, RankDeficient,
    IllConditioned, CoefficientBound, GrammarOrExpressionLimit,
    UnstableScore, NumericalFitFailure
};

inline const char* declineName(Decline value) noexcept {
    switch (value) {
    case Decline::None: return "success";
    case Decline::InvalidInput: return "invalid_input";
    case Decline::ResourceLimit: return "resource_limit";
    case Decline::FeatureLimit: return "feature_limit";
    case Decline::RankDeficient: return "rank_deficient";
    case Decline::IllConditioned: return "ill_conditioned";
    case Decline::CoefficientBound: return "coefficient_bound";
    case Decline::GrammarOrExpressionLimit: return "grammar_or_expression_limit";
    case Decline::UnstableScore: return "unstable_score";
    case Decline::NumericalFitFailure: return "numerical_fit_failure";
    }
    return "unknown";
}

struct Config {
    std::uint64_t maximumWorkUnits = 100'000'000;
    std::size_t maximumWorkspaceBytes = 64 * 1024 * 1024;
    std::size_t maximumRows = 10'000;
    std::size_t maximumDimensions = 8; // Degree-two basis remains bounded to 45 columns.
    double maximumPivotRatio = 1e-10;
    double maximumNormalizedTrainingSse = 1e-12;
    bool allowOneSharedFactor = true;
};

struct Result {
    std::optional<Expression> expression;
    Decline decline = Decline::InvalidInput;
    std::string detail;
    std::size_t featureCount = 0;
    std::size_t retainedFeatures = 0;
    std::vector<std::size_t> retainedFeatureIndices;
    std::size_t nodes = 0;
    std::size_t depth = 0;
    std::size_t estimatedWorkspaceBytes = 0;
    std::uint64_t workUnits = 0;
    std::uint64_t firstSolveWork = 0;
    std::uint64_t refitWork = 0;
    double pivotRatio = 0;
    double normalizedTrainingSse = std::numeric_limits<double>::quiet_NaN();
    bool factored = false;
};

namespace detail {
struct Monomial { std::vector<unsigned> powers; std::size_t degree = 0; };

inline bool addWork(std::uint64_t& work, std::uint64_t amount, std::uint64_t limit) {
    if (amount > limit || work > limit - amount) return false;
    work += amount;
    return true;
}
inline bool product(std::uint64_t a, std::uint64_t b, std::uint64_t& out) {
    if (a && b > std::numeric_limits<std::uint64_t>::max() / a) return false;
    out = a * b; return true;
}

inline bool checkedAdd(std::size_t& total, std::size_t value) {
    if (value > std::numeric_limits<std::size_t>::max() - total) return false;
    total += value;
    return true;
}
inline bool checkedMul(std::size_t a, std::size_t b, std::size_t& out) {
    if (a && b > std::numeric_limits<std::size_t>::max() / a) return false;
    out = a * b; return true;
}

inline std::optional<std::size_t> workspaceEstimate(std::size_t rows,
                                                     std::size_t dimensions,
                                                     std::size_t columns,
                                                     std::size_t nodes) {
    // At either solve peak, account for a double design and long-double QR
    // copy, both row-header arrays, target/RHS, coefficient/permutation
    // vectors, monomial descriptors, and multiple simultaneous expression
    // copies used by constant replacement/factor construction. Input rows are
    // caller-owned. Add 25% for allocator metadata and short-lived scratch.
    std::size_t rd = 0, ld = 0, total = 0, temp = 0;
    if (!checkedMul(rows, columns, rd) || !checkedMul(rd, sizeof(double), temp) ||
        !checkedAdd(total, temp) || !checkedMul(rd, sizeof(long double), temp) ||
        !checkedAdd(total, temp) || !checkedMul(rows, sizeof(std::vector<double>) + sizeof(std::vector<long double>) +
                                                  sizeof(double) + sizeof(long double), temp) ||
        !checkedAdd(total, temp) || !checkedMul(columns, sizeof(double) + 3 * sizeof(long double) + sizeof(std::size_t), temp) ||
        !checkedAdd(total, temp) || !checkedMul(columns, dimensions * sizeof(unsigned) + sizeof(Monomial), temp) ||
        !checkedAdd(total, temp) || !checkedMul(nodes, 4 * (sizeof(ExpressionNode) + sizeof(Expression)), temp) ||
        !checkedAdd(total, temp) || !checkedMul(total, 5, ld)) return {};
    ld = (ld + 3) / 4;
    if (!checkedAdd(ld, 16 * 1024)) return {};
    return ld;
}

inline std::vector<Monomial> basis(std::size_t dimensions) {
    std::vector<Monomial> out;
    for (std::size_t i = 0; i < dimensions; ++i) {
        Monomial m; m.powers.assign(dimensions, 0); m.powers[i] = 1; m.degree = 1;
        out.push_back(std::move(m));
    }
    for (std::size_t i = 0; i < dimensions; ++i)
        for (std::size_t j = i; j < dimensions; ++j) {
            Monomial m; m.powers.assign(dimensions, 0); ++m.powers[i]; ++m.powers[j]; m.degree = 2;
            out.push_back(std::move(m));
        }
    return out;
}

inline std::optional<Expression> monomial(const Monomial& m, std::size_t dimensions,
                                           ExpressionLimits limits) {
    std::optional<Expression> current;
    for (std::size_t v = 0; v < dimensions; ++v)
        for (unsigned power = 0; power < m.powers[v]; ++power) {
            auto variable = Expression::variable(v, dimensions, limits);
            if (!current) current.emplace(std::move(variable));
            else current.emplace(Expression::binary(ExpressionKind::Multiply, *current, variable, limits));
        }
    return current;
}

struct Selected { std::size_t feature; double coefficient; long double score; };

inline std::optional<Expression> build(const std::vector<Monomial>& features,
                                       const std::vector<std::size_t>& selected,
                                       const std::vector<double>& coefficients,
                                       std::size_t dimensions, ExpressionLimits limits) {
    std::vector<Expression> terms;
    if (!selected.empty() && std::isfinite(coefficients[0]) && coefficients[0] != 0.0)
        terms.push_back(Expression::constant(std::copysign(1.0, coefficients[0]), dimensions, limits));
    for (const auto i : selected) {
        auto m = monomial(features[i], dimensions, limits);
        if (!m) return {};
        auto c = Expression::constant(std::copysign(1.0, coefficients[i + 1]), dimensions, limits);
        terms.push_back(Expression::binary(ExpressionKind::Multiply, c, *m, limits));
    }
    if (terms.empty()) return {};
    while (terms.size() > 1) {
        std::vector<Expression> next; next.reserve((terms.size() + 1) / 2);
        for (std::size_t i = 0; i < terms.size(); i += 2) {
            if (i + 1 == terms.size()) next.push_back(std::move(terms[i]));
            else next.push_back(Expression::binary(ExpressionKind::Add, terms[i], terms[i + 1], limits));
        }
        terms = std::move(next);
    }
    return std::move(terms.front());
}

inline std::optional<Expression> factorOnePair(const std::vector<Monomial>& features,
                                                const std::vector<std::size_t>& selected,
                                                const std::vector<double>& coefficients,
                                                std::size_t dimensions,
                                                ExpressionLimits limits) {
    auto constructionLimits = limits;
    constructionLimits.maxDepth = std::max(limits.maxDepth, limits.maxNodes);
    for (std::size_t a = 0; a < selected.size(); ++a)
        for (std::size_t b = a + 1; b < selected.size(); ++b)
            for (std::size_t v = 0; v < dimensions; ++v) {
                const auto ia = selected[a], ib = selected[b];
                if (!features[ia].powers[v] || !features[ib].powers[v]) continue;
                try {
                    auto term = [&](std::size_t i, std::size_t omit) {
                        auto f = features[i];
                        if (omit < dimensions) { --f.powers[omit]; --f.degree; }
                        if (f.degree == 0)
                            return Expression::constant(std::copysign(1.0, coefficients[i + 1]), dimensions, constructionLimits);
                        auto m = monomial(f, dimensions, constructionLimits);
                        auto c = Expression::constant(std::copysign(1.0, coefficients[i + 1]), dimensions, constructionLimits);
                        return Expression::binary(ExpressionKind::Multiply, c, *m, constructionLimits);
                    };
                    auto sum = Expression::binary(ExpressionKind::Add, term(ia, v), term(ib, v), constructionLimits);
                    auto x = Expression::variable(v, dimensions, constructionLimits);
                    std::vector<Expression> terms;
                    terms.push_back(Expression::binary(ExpressionKind::Multiply, x, sum, constructionLimits));
                    if (coefficients[0] != 0.0)
                        terms.push_back(Expression::constant(std::copysign(1.0, coefficients[0]), dimensions, constructionLimits));
                    for (std::size_t k = 0; k < selected.size(); ++k)
                        if (k != a && k != b) terms.push_back(term(selected[k], dimensions));
                    while (terms.size() > 1) {
                        std::stable_sort(terms.begin(), terms.end(), [](const auto& lhs, const auto& rhs) {
                            return lhs.depth() > rhs.depth();
                        });
                        auto merged = Expression::binary(ExpressionKind::Add,
                            terms[terms.size() - 2], terms.back(), constructionLimits);
                        terms.pop_back(); terms.back() = std::move(merged);
                    }
                    if (terms.front().depth() <= limits.maxDepth)
                        return std::move(terms.front());
                } catch (const std::length_error&) { }
            }
    return {};
}

inline bool finiteTraining(const RegressionProblem& problem) {
    if (!problem.dimensions() || problem.trainingRows().empty()) return false;
    for (const auto& row : problem.trainingRows()) {
        if (!std::isfinite(row.target) || row.inputs.size() != problem.dimensions()) return false;
        for (const auto value : row.inputs) if (!std::isfinite(value)) return false;
    }
    return true;
}
} // namespace detail

// Fits the complete degree <= 2 monomial family, then retains a compact
// training-ranked support. If that support exceeds the node ceiling by two,
// a single deterministic shared-factor proposal may recover legality.
inline Result fit(const RegressionProblem& problem, const ExpressionGrammar& grammar,
                  const Config& config = {}) {
    Result result;
    const auto dimensions = problem.dimensions();
    const auto& limits = problem.limits();
    if (!detail::finiteTraining(problem) || !config.maximumWorkUnits ||
        !config.maximumWorkspaceBytes || !std::isfinite(config.maximumPivotRatio) ||
        config.maximumPivotRatio < 0 || !std::isfinite(config.maximumNormalizedTrainingSse) ||
        config.maximumNormalizedTrainingSse < 0) {
        result.decline = Decline::InvalidInput; return result;
    }
    if (std::find(grammar.operators.begin(), grammar.operators.end(), ExpressionKind::Add) == grammar.operators.end() ||
        std::find(grammar.operators.begin(), grammar.operators.end(), ExpressionKind::Multiply) == grammar.operators.end() ||
        std::find(grammar.constants.begin(), grammar.constants.end(), -1.0) == grammar.constants.end() ||
        std::find(grammar.constants.begin(), grammar.constants.end(), 1.0) == grammar.constants.end()) {
        result.decline = Decline::GrammarOrExpressionLimit; return result;
    }
    const auto workLimit = std::min<std::uint64_t>(config.maximumWorkUnits, 100'000'000);
    const auto workspaceLimit = std::min<std::size_t>(config.maximumWorkspaceBytes, 64 * 1024 * 1024);
    if (problem.trainingRows().size() > config.maximumRows || dimensions > config.maximumDimensions) {
        result.decline = Decline::FeatureLimit; return result;
    }
    const auto features = detail::basis(dimensions);
    if (limits.maxNodes > std::numeric_limits<std::size_t>::max() - 3) {
        result.decline = Decline::ResourceLimit; return result;
    }
    const std::size_t columns = features.size() + 1;
    result.featureCount = features.size();
    if (columns > problem.trainingRows().size() || columns > 64) {
        result.decline = Decline::FeatureLimit; return result;
    }
    const auto workspace = detail::workspaceEstimate(problem.trainingRows().size(), dimensions,
                                                      columns, limits.maxNodes);
    if (!workspace || *workspace > workspaceLimit) {
        result.decline = Decline::ResourceLimit; return result;
    }
    result.estimatedWorkspaceBytes = *workspace;

    // Stable response and feature scaling keeps QR pivoting meaningful when
    // inputs or outputs use very different units.
    const auto n = problem.trainingRows().size();
    std::uint64_t work = 0;
    if (!detail::addWork(work, static_cast<std::uint64_t>(n), workLimit)) {
        result.decline = Decline::ResourceLimit; return result;
    }
    double responseScale = 0.0;
    for (const auto& row : problem.trainingRows()) responseScale = std::max(responseScale, std::abs(row.target));
    if (!(responseScale > 0) || !std::isfinite(responseScale)) {
        result.decline = Decline::UnstableScore; return result;
    }
    std::uint64_t featureUnitsPerRow = 0, featureUnits = 0, scalingUnits = 0;
    for (const auto& feature : features)
        if (!detail::addWork(featureUnitsPerRow, static_cast<std::uint64_t>(2 * feature.degree + 1), workLimit)) {
            result.decline = Decline::ResourceLimit; return result;
        }
    if (!detail::product(static_cast<std::uint64_t>(n), featureUnitsPerRow, featureUnits) ||
        !detail::product(static_cast<std::uint64_t>(n), static_cast<std::uint64_t>(columns), scalingUnits) ||
        !detail::addWork(work, featureUnits, workLimit) || !detail::addWork(work, scalingUnits, workLimit)) {
        result.decline = Decline::ResourceLimit; return result;
    }
    std::vector<std::vector<double>> design(n, std::vector<double>(columns, 0.0));
    std::vector<double> target(n);
    std::vector<double> columnScale(columns, 0.0);
    columnScale[0] = 1.0;
    for (std::size_t r = 0; r < n; ++r) {
        design[r][0] = 1.0;
        target[r] = problem.trainingRows()[r].target / responseScale;
        for (std::size_t j = 0; j < features.size(); ++j) {
            double value = 1.0;
            for (std::size_t v = 0; v < dimensions; ++v)
                for (unsigned p = 0; p < features[j].powers[v]; ++p)
                    value *= problem.trainingRows()[r].inputs[v];
            if (!std::isfinite(value)) { result.decline = Decline::NumericalFitFailure; return result; }
            design[r][j + 1] = value;
            columnScale[j + 1] = std::max(columnScale[j + 1], std::abs(value));
        }
    }
    for (std::size_t j = 1; j < columns; ++j) {
        if (!(columnScale[j] > 0) || !std::isfinite(columnScale[j])) {
            result.workUnits = work; result.decline = Decline::RankDeficient; return result;
        }
    }
    for (std::size_t j = 0; j < columns; ++j)
        for (std::size_t r = 0; r < n; ++r) design[r][j] /= columnScale[j];

    genetik_rational_detail::LeastSquaresResult first;
    try {
        first = genetik_rational_detail::householderLeastSquaresDetailed(
            design, target, config.maximumRows, 64, workspaceLimit,
            &work, workLimit);
    } catch (const genetik_rational_detail::LeastSquaresWorkLimitExceeded&) {
        result.workUnits = work; result.decline = Decline::ResourceLimit; return result;
    } catch (const std::length_error&) {
        result.workUnits = work; result.decline = Decline::ResourceLimit; return result;
    } catch (const std::invalid_argument&) {
        result.workUnits = work; result.decline = Decline::RankDeficient; return result;
    } catch (const std::exception&) {
        result.workUnits = work; result.decline = Decline::NumericalFitFailure; return result;
    }
    result.firstSolveWork = work - featureUnits - scalingUnits;
    result.pivotRatio = first.pivotRatio;
    if (!std::isfinite(first.pivotRatio) || first.pivotRatio < config.maximumPivotRatio) {
        result.workUnits = work; result.decline = Decline::IllConditioned; return result;
    }
    for (std::size_t j = 0; j < columns; ++j) {
        first.coefficients[j] *= responseScale / columnScale[j];
        if (!std::isfinite(first.coefficients[j])) {
            result.workUnits = work; result.decline = Decline::NumericalFitFailure; return result;
        }
    }
    std::vector<std::vector<double>>().swap(design);
    std::vector<double>().swap(target);

    double coefficientScale = 0.0;
    for (const auto c : first.coefficients) coefficientScale = std::max(coefficientScale, std::abs(c));
    const double zero = std::max(std::numeric_limits<double>::denorm_min(), coefficientScale * 1e-10);
    std::uint64_t rankingUnits = static_cast<std::uint64_t>(features.size()) * features.size();
    for (const auto& feature : features) {
        std::uint64_t one = 0;
        if (!detail::product(static_cast<std::uint64_t>(n), static_cast<std::uint64_t>(feature.degree + 1), one) ||
            !detail::addWork(rankingUnits, one, workLimit)) {
            result.workUnits = work; result.decline = Decline::ResourceLimit; return result;
        }
    }
    if (!detail::addWork(work, rankingUnits, workLimit)) {
        result.workUnits = work; result.decline = Decline::ResourceLimit; return result;
    }
    std::vector<detail::Selected> ranked;
    for (std::size_t j = 0; j < features.size(); ++j) {
        const auto c = first.coefficients[j + 1];
        if (std::abs(c) <= zero) continue;
        long double square = 0;
        for (const auto& row : problem.trainingRows()) {
            long double value = 1;
            for (std::size_t v = 0; v < dimensions; ++v)
                for (unsigned p = 0; p < features[j].powers[v]; ++p) value *= row.inputs[v];
            square += value * value;
        }
        const long double score = std::abs(static_cast<long double>(c)) * std::sqrt(square / n);
        if (!std::isfinite(score)) { result.workUnits = work; result.decline = Decline::NumericalFitFailure; return result; }
        ranked.push_back({j, c, score});
    }
    std::stable_sort(ranked.begin(), ranked.end(), [](const auto& a, const auto& b) {
        if (a.score != b.score) return a.score > b.score;
        return a.feature < b.feature;
    });
    const double intercept = first.coefficients[0];
    const bool hasIntercept = std::abs(intercept) > zero;
    auto modelCoefficients = first.coefficients;
    if (!hasIntercept) modelCoefficients[0] = 0.0;
    std::vector<std::size_t> selected;
    std::size_t nodes = hasIntercept ? 1 : 0;
    for (const auto& item : ranked) {
        // Cost of a scaled degree-d monomial is 2d+1 nodes; each new additive
        // term contributes one further node. Reserve exactly two extra nodes
        // for the one-pair factor opportunity.
        const auto termNodes = 2 * features[item.feature].degree + 1;
        const auto proposed = nodes + termNodes + ((selected.empty() && !hasIntercept) ? 0 : 1);
        if (proposed <= limits.maxNodes + 2) {
            selected.push_back(item.feature); nodes = proposed;
        }
    }
    if (selected.empty() && !hasIntercept) {
        result.workUnits = work; result.decline = Decline::GrammarOrExpressionLimit; return result;
    }
    std::uint64_t constructUnits = 0, constructBase = 0;
    if (!detail::product(static_cast<std::uint64_t>(selected.size()), static_cast<std::uint64_t>(selected.size()), constructBase) ||
        !detail::product(constructBase, static_cast<std::uint64_t>(dimensions), constructUnits) ||
        !detail::product(constructUnits, static_cast<std::uint64_t>(limits.maxNodes + 1), constructUnits) ||
        !detail::addWork(work, constructUnits, workLimit)) {
        result.workUnits = work; result.decline = Decline::ResourceLimit; return result;
    }
    std::optional<Expression> scaffold;
    if (nodes <= limits.maxNodes) {
        try { scaffold = detail::build(features, selected, modelCoefficients, dimensions, limits); }
        catch (const std::length_error&) { scaffold.reset(); }
    }
    result.retainedFeatures = selected.size();
    if (config.allowOneSharedFactor && !scaffold && nodes == limits.maxNodes + 2) {
        try { scaffold = detail::factorOnePair(features, selected, modelCoefficients, dimensions, limits); }
        catch (const std::length_error&) { scaffold.reset(); }
    }
    if (!scaffold || !genetik_constructive_detail::expressionAllowedBy(*scaffold, grammar, limits)) {
        // If a factored expansion cannot be built, retry the same ranked
        // support with terms that fit the unfactored limit.
        selected.clear(); nodes = hasIntercept ? 1 : 0;
        for (const auto& item : ranked) {
            const auto termNodes = 2 * features[item.feature].degree + 1;
            const auto proposed = nodes + termNodes + ((selected.empty() && !hasIntercept) ? 0 : 1);
            if (proposed <= limits.maxNodes) { selected.push_back(item.feature); nodes = proposed; }
        }
        scaffold = detail::build(features, selected, modelCoefficients, dimensions, limits);
        if (!scaffold || !genetik_constructive_detail::expressionAllowedBy(*scaffold, grammar, limits)) {
            result.workUnits = work; result.decline = Decline::GrammarOrExpressionLimit; return result;
        }
    } else result.factored = scaffold->nodeCount() + 2 == nodes;
    result.retainedFeatures = selected.size();
    result.retainedFeatureIndices = selected;
    const auto scaffoldNodes = scaffold->nodes();
    const auto constants = static_cast<std::size_t>(std::count_if(scaffoldNodes.begin(), scaffoldNodes.end(),
        [](const auto& node) { return node.kind() == ExpressionKind::Constant; }));
    if (!constants || constants > n) { result.workUnits = work; result.decline = Decline::RankDeficient; return result; }
    std::uint64_t replaceCount = 0, replaceUnits = 0;
    if (!detail::product(static_cast<std::uint64_t>(constants), 3, replaceCount) ||
        !detail::product(replaceCount, static_cast<std::uint64_t>(scaffold->nodeCount()), replaceUnits) ||
        !detail::addWork(work, replaceUnits, workLimit)) {
        result.workUnits = work; result.decline = Decline::ResourceLimit; return result;
    }
    std::uint64_t evalWork = 0, evalCount = 0;
    if (!detail::product(static_cast<std::uint64_t>(n), static_cast<std::uint64_t>(constants), evalCount) ||
        !detail::product(evalCount, static_cast<std::uint64_t>(scaffold->nodeCount()), evalWork) ||
        !detail::addWork(work, evalWork, workLimit)) {
        result.workUnits = work; result.decline = Decline::ResourceLimit; return result;
    }
    auto zeroExpression = *scaffold;
    std::vector<std::size_t> constantNodes;
    for (std::size_t i = 0; i < scaffoldNodes.size(); ++i)
        if (scaffoldNodes[i].kind() == ExpressionKind::Constant) {
            constantNodes.push_back(i); zeroExpression = zeroExpression.withConstant(i, 0.0);
        }
    std::vector<std::vector<double>> refitDesign(n, std::vector<double>(constants, 0.0));
    for (std::size_t c = 0; c < constants; ++c) {
        auto basisExpression = zeroExpression.withConstant(constantNodes[c], 1.0);
        for (std::size_t r = 0; r < n; ++r) {
            const auto value = basisExpression.evaluate(problem.trainingRows()[r].inputs);
            if (!value.valid() || !std::isfinite(value.value())) {
                result.workUnits = work; result.decline = Decline::NumericalFitFailure; return result;
            }
            refitDesign[r][c] = value.value();
        }
    }
    std::vector<double> refitTargets; refitTargets.reserve(n);
    for (const auto& row : problem.trainingRows()) refitTargets.push_back(row.target);
    std::uint64_t refitStartWork = work;
    std::vector<double> fittedCoefficients;
    try {
        const auto fit = genetik_rational_detail::householderLeastSquaresDetailed(
            refitDesign, refitTargets, config.maximumRows, 64,
            workspaceLimit, &work, workLimit);
        result.pivotRatio = std::min(result.pivotRatio, fit.pivotRatio);
        if (!std::isfinite(fit.pivotRatio) || fit.pivotRatio < config.maximumPivotRatio) {
            result.workUnits = work; result.decline = Decline::IllConditioned; return result;
        }
        fittedCoefficients = fit.coefficients;
    } catch (const genetik_rational_detail::LeastSquaresWorkLimitExceeded&) {
        result.workUnits = work; result.decline = Decline::ResourceLimit; return result;
    } catch (const std::length_error&) {
        result.workUnits = work; result.decline = Decline::ResourceLimit; return result;
    } catch (const std::invalid_argument&) {
        result.workUnits = work; result.decline = Decline::RankDeficient; return result;
    } catch (const std::exception&) {
        result.workUnits = work; result.decline = Decline::NumericalFitFailure; return result;
    }
    std::uint64_t scoreWork = 0;
    if (!detail::product(static_cast<std::uint64_t>(n), static_cast<std::uint64_t>(scaffold->nodeCount()), scoreWork) ||
        !detail::addWork(work, scoreWork, workLimit)) {
        result.workUnits = work; result.decline = Decline::ResourceLimit; return result;
    }
    result.refitWork = work - refitStartWork;
    auto fitted = zeroExpression;
    for (std::size_t c = 0; c < constants; ++c) {
        if (!std::isfinite(fittedCoefficients[c]) || std::abs(fittedCoefficients[c]) > limits.maxAbsConstant) {
            result.workUnits = work; result.decline = Decline::CoefficientBound; return result;
        }
        fitted = fitted.withConstant(constantNodes[c], fittedCoefficients[c]);
    }
    if (!genetik_constructive_detail::expressionAllowedBy(fitted, grammar, limits)) {
        result.workUnits = work; result.decline = Decline::GrammarOrExpressionLimit; return result;
    }

    long double mean = 0, m2 = 0, sse = 0;
    std::size_t count = 0;
    for (std::size_t r = 0; r < n; ++r) {
        const auto prediction = fitted.evaluate(problem.trainingRows()[r].inputs);
        if (!prediction.valid() || !std::isfinite(prediction.value())) {
            result.workUnits = work; result.decline = Decline::NumericalFitFailure; return result;
        }
        const auto y = static_cast<long double>(problem.trainingRows()[r].target);
        ++count; const auto delta = y - mean; mean += delta / count; m2 += delta * (y - mean);
        const auto error = y - static_cast<long double>(prediction.value()); sse += error * error;
    }
    if (!(m2 > 0) || !std::isfinite(m2) || !std::isfinite(sse)) {
        result.workUnits = work; result.decline = Decline::UnstableScore; return result;
    }
    const long double normalized = sse / m2;
    result.normalizedTrainingSse = static_cast<double>(normalized);
    if (!std::isfinite(normalized) || normalized > config.maximumNormalizedTrainingSse) {
        result.detail = "actual expression failed scale-aware training fit gate";
        result.workUnits = work; result.decline = Decline::NumericalFitFailure; return result;
    }
    result.nodes = fitted.nodeCount(); result.depth = fitted.depth();
    result.workUnits = work; result.expression.emplace(std::move(fitted));
    result.decline = Decline::None;
    return result;
}

} // namespace genetik_quadratic_probe
