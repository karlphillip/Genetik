#pragma once

#include "SymbolicRegression.hpp"
#include "RationalFunctionRegression.hpp"

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <ctime>
#include <limits>
#include <map>
#include <numeric>
#include <optional>
#include <queue>
#include <random>
#include <set>
#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

struct ConstructiveInitializerConfig {
    std::uint64_t seed = 0;
    std::size_t maximumFeatureNodes = 6;
    std::size_t maximumFeaturePool = 320;
    std::size_t retainedProducts = 96;
    double randomPairFraction = 0.25;
    std::size_t beamWidth = 4;
    std::uint64_t maximumWorkUnits = 100'000'000;
    std::size_t maximumFeatureBytes = 64 * 1024 * 1024;
    // Bounds sampled pair proposals (the full legal cross-family universe is
    // counted analytically and is never materialized).
    std::size_t maximumPairCandidates = 2'000'000;
    std::size_t maximumEnumeratedFeatures = 100'000;
};

namespace genetik_constructive_detail {
constexpr std::size_t kFeatureNodes = 6;
constexpr std::size_t kFeatureDepth = 4;
constexpr std::size_t kDiverseFeatures = 48;
constexpr std::size_t kBehaviorRows = 8;
inline std::size_t expressionDepth(const Expression& e) {
    std::vector<std::size_t> depths;
    for (const auto& n : e.nodes()) {
        const auto arity = expressionArity(n.kind());
        if (!arity)
            depths.push_back(1);
        else {
            std::size_t d = 0;
            for (std::size_t i = 0; i < arity; ++i) {
                d = std::max(d, depths.back());
                depths.pop_back();
            }
            depths.push_back(d + 1);
        }
    }
    return depths.back();
}

inline std::string structureKey(const Expression& e) {
    return genetik_detail::expressionStructureKey(e);
}
inline std::uint64_t structureFingerprint(std::string_view key) {
    std::uint64_t hash = 1469598103934665603ULL;
    for (unsigned char byte : key) {
        hash ^= byte;
        hash *= 1099511628211ULL;
    }
    return hash;
}
inline std::uint64_t structureFingerprint(const Expression& expression) {
    return structureFingerprint(structureKey(expression));
}

using FeatureTemplateCounts = std::vector<std::vector<std::uint64_t>>;
inline double processCpu();
inline FeatureTemplateCounts featureTemplateCounts(const ExpressionGrammar& g,
                                                   std::size_t dimensions, std::size_t maximumNodes,
                                                   std::size_t maximumDepth) {
    // Conservative count of ordered postfix templates. The feature grammar
    // supplies one canonical allowed constant terminal when available.
    std::vector<std::vector<std::uint64_t>> count(maximumNodes + 1,
                                                  std::vector<std::uint64_t>(maximumDepth + 1));
    constexpr auto maximum = std::numeric_limits<std::uint64_t>::max();
    const auto add = [](std::uint64_t a, std::uint64_t b) {
        return b > maximum - a ? maximum : a + b;
    };
    const auto multiply = [](std::uint64_t a, std::uint64_t b) {
        return a && b > maximum / a ? maximum : a * b;
    };
    const std::uint64_t terminals =
        static_cast<std::uint64_t>(dimensions) +
        ((!g.constants.empty() || g.continuousProbability > 0) ? 1u : 0u);
    for (std::size_t d = 1; d <= maximumDepth; ++d)
        count[1][d] = terminals;
    std::uint64_t unary = 0, binary = 0, constantPower = 0;
    const auto saturatedAdd = [](std::uint64_t a, std::uint64_t b) {
        return b > maximum - a ? maximum : a + b;
    };
    for (auto op : g.operators) {
        if (expressionArity(op) == 1) {
            const auto count = op == ExpressionKind::Powi           ? g.exponents.size()
                               : op == ExpressionKind::NegativePowi ? g.negativeExponents.size()
                                                                    : std::size_t{1};
            unary = saturatedAdd(unary, static_cast<std::uint64_t>(count));
        }
        if (expressionArity(op) == 2) {
            if (op == ExpressionKind::Pow && g.powerExponentsAreConstants)
                constantPower = saturatedAdd(constantPower, g.realExponents.size());
            else
                binary = saturatedAdd(binary, 1);
        }
    }
    for (std::size_t n = 2; n <= maximumNodes; ++n)
        for (std::size_t d = 2; d <= maximumDepth; ++d) {
            count[n][d] = multiply(unary, count[n - 1][d - 1]);
            for (std::size_t left = 1; left + 1 < n; ++left)
                count[n][d] =
                    add(count[n][d],
                        multiply(binary, multiply(count[left][d - 1], count[n - 1 - left][d - 1])));
            // In constant-exponent mode Pow contributes a two-node postfix
            // suffix (operator plus exponent terminal), unlike ordinary
            // binary operators whose two child subtrees plus operator use
            // n = left + right + 1.
            if (n >= 3)
                count[n][d] = add(count[n][d], multiply(constantPower, count[n - 2][d - 1]));
        }
    return count;
}

inline std::vector<std::size_t> nodesBySize(const ExpressionGrammar& g, std::size_t dimensions,
                                            std::size_t maximumNodes, std::size_t maximumDepth) {
    const auto count = featureTemplateCounts(g, dimensions, maximumNodes, maximumDepth);
    std::vector<std::size_t> result;
    for (std::size_t n = 1; n <= maximumNodes; ++n)
        result.push_back(count[n][maximumDepth] > std::numeric_limits<std::size_t>::max()
                             ? std::numeric_limits<std::size_t>::max()
                             : static_cast<std::size_t>(count[n][maximumDepth]));
    return result;
}

class FeatureFactory {
public:
    FeatureFactory(std::size_t dimensions, ExpressionLimits limits,
                   const ExpressionGrammar& grammar)
        : dimensions_(dimensions), limits_(limits), grammar_(grammar),
          terminalConstant_(canonicalTerminal(grammar)) {}

    std::vector<Expression> enumerate(std::size_t maximumNodes, std::size_t maximumDepth,
                                      std::size_t reserveExpressions = 0) {
        std::vector<Expression> all;
        if (reserveExpressions)
            all.reserve(reserveExpressions);
        forEach(maximumNodes, maximumDepth, [&](Expression&& expression) {
            all.push_back(std::move(expression));
            return true;
        });
        return all;
    }

    template <class Callback>
    bool forEach(std::size_t maximumNodes, std::size_t maximumDepth, Callback&& callback,
                 double* generationCpu = nullptr) {
        for (std::size_t n = 1; n <= maximumNodes; ++n) {
            // A depth-maximum level is never used as a child: recursive
            // construction always decrements depth. Process and release it
            // before generating the next node count.
            const double levelStart = processCpu();
            auto& cached = exact(n, maximumDepth);
            if (generationCpu)
                *generationCpu += processCpu() - levelStart;
            std::vector<Expression> level;
            level.swap(cached);
            // Node count is part of the structure, so deduplication need only
            // retain keys for this level rather than every prior level.
            std::set<std::string> seen;
            for (auto& e : level)
                if (seen.insert(structureKey(e)).second)
                    if (!callback(std::move(e))) {
                        memo_.clear();
                        return false;
                    }
        }
        memo_.clear();
        return true;
    }

private:
    using Key = std::pair<std::size_t, std::size_t>;
    std::map<Key, std::vector<Expression>> memo_;
    std::size_t dimensions_;
    ExpressionLimits limits_;
    const ExpressionGrammar& grammar_;
    std::optional<double> terminalConstant_;

    static std::optional<double> canonicalTerminal(const ExpressionGrammar& grammar) {
        if (!grammar.constants.empty())
            return *std::min_element(grammar.constants.begin(), grammar.constants.end(),
                                     [](double a, double b) {
                                         const auto da = std::abs(a - 1.0);
                                         const auto db = std::abs(b - 1.0);
                                         return da == db ? a < b : da < db;
                                     });
        if (grammar.continuousProbability > 0)
            return std::clamp(1.0, grammar.continuousLower, grammar.continuousUpper);
        return {};
    }

    std::vector<Expression>& exact(std::size_t nodes, std::size_t depth) {
        const Key key{nodes, depth};
        if (auto it = memo_.find(key); it != memo_.end())
            return it->second;
        std::vector<Expression> result;
        if (!nodes || !depth)
            return memo_.emplace(key, std::move(result)).first->second;
        if (nodes == 1) {
            for (std::size_t i = 0; i < dimensions_; ++i)
                result.push_back(Expression::variable(i, dimensions_, limits_));
            if (terminalConstant_)
                result.push_back(Expression::constant(*terminalConstant_, dimensions_, limits_));
        } else if (depth > 1) {
            for (auto op : grammar_.operators) {
                if (expressionArity(op) == 1 && nodes > 1) {
                    for (const auto& child : exact(nodes - 1, depth - 1)) {
                        if (op == ExpressionKind::Powi) {
                            for (auto exponent : grammar_.exponents)
                                result.push_back(Expression::power(child, exponent, limits_));
                        } else if (op == ExpressionKind::NegativePowi) {
                            for (auto exponent : grammar_.negativeExponents)
                                result.push_back(Expression::integerPower(
                                    child, -static_cast<int>(exponent), limits_));
                        } else if (!isCustomScalarOperator(op)) {
                            result.push_back(Expression::unary(op, child, limits_));
                        }
                    }
                } else if (op == ExpressionKind::Pow && grammar_.powerExponentsAreConstants) {
                    // Match ExpressionVariation's constant-exponent grammar mode.
                    if (nodes >= 3)
                        for (const auto& base : exact(nodes - 2, depth - 1))
                            for (double exponent : grammar_.realExponents) {
                                if (std::abs(exponent) > limits_.maxAbsConstant)
                                    continue;
                                const auto exponentExpression =
                                    Expression::constant(exponent, dimensions_, limits_);
                                result.push_back(Expression::binary(ExpressionKind::Pow, base,
                                                                    exponentExpression, limits_));
                            }
                } else if (expressionArity(op) == 2) {
                    for (std::size_t leftNodes = 1; leftNodes + 1 < nodes; ++leftNodes) {
                        const auto& left = exact(leftNodes, depth - 1);
                        const auto& right = exact(nodes - 1 - leftNodes, depth - 1);
                        for (const auto& a : left)
                            for (const auto& b : right)
                                if (!isCustomScalarOperator(op))
                                    result.push_back(Expression::binary(op, a, b, limits_));
                    }
                }
            }
        }
        return memo_.emplace(key, std::move(result)).first->second;
    }
};

struct Feature {
    Expression expression;
    std::vector<double> values;
    bool valid = true;
    std::optional<std::pair<std::size_t, std::size_t>> productFactors;
};
struct BuilderStats {
    std::array<std::uint64_t, kFeatureNodes + 1> generatedByNodes{}, evaluatedByNodes{},
        validByNodes{}, invalidByNodes{};
    std::array<std::uint64_t, kFeatureDepth + 1> generatedByDepths{};
    std::uint64_t generated = 0, evaluated = 0, valid = 0, invalid = 0;
    std::uint64_t featureRows = 0, expressionOperations = 0, screeningOperations = 0;
    std::uint64_t compositionAttempts = 0, compositionCandidates = 0, compositionRejected = 0,
                  constructionCandidates = 0, uniquePairScores = 0, reusedPairScores = 0;
    std::uint64_t pairDraws = 0, pairScoreRows = 0;
    std::uint64_t usefulFeatures = 0;
    std::uint64_t initializerWorkUnits = 0;
    std::uint64_t diversityComparisons = 0, duplicateTemplates = 0, duplicateStructures = 0;
    std::size_t peakFeatureBytes = 0, estimatedWorkspaceBytes = 0, uniqueFinalEquations = 0;
    std::uint64_t estimatedTemplates = 0, estimatedPairCount = 0;
    long double estimatedWork = 0;
    double generationCpu = 0, featureCpu = 0, constructionCpu = 0;
    double diversityCpu = 0, pairCardinalityCpu = 0, pairSamplingCpu = 0;
    double compositionCpu = 0, screeningCpu = 0;
    std::vector<std::string> selectedEquations;
    std::vector<std::string> selectedFeatureExpressions, selectedProductExpressions;
};

inline double processCpu() {
    return static_cast<double>(std::clock()) / CLOCKS_PER_SEC;
}
inline std::vector<Feature> evaluateFeatures(std::vector<Expression>&& expressions,
                                             const RegressionProblem& problem, BuilderStats& stats,
                                             double cpuLimit, std::size_t maximumFeatureBytes,
                                             std::size_t reservedProductSlots, bool& deadlineHit,
                                             bool& memoryLimitHit) {
    const auto& rows = problem.trainingRows();
    std::vector<Feature> features;
    std::size_t remainingNodeBytes = 0;
    for (const auto& expression : expressions)
        remainingNodeBytes +=
            expression.nodeCount() * (sizeof(ExpressionNode) + sizeof(std::size_t));
    std::size_t retainedValueBytes = 0;
    genetik_detail::EvaluationWorkspace evaluationWorkspace;
    const double startCpu = processCpu();
    // The final feature count is known from the enumerated expression list.
    // Reserve its shell storage once when that fixed allocation fits; this
    // avoids a peak where vector growth temporarily keeps old and new Feature
    // arrays alive at the same time. Prediction vectors remain incrementally
    // bounded below.
    if (reservedProductSlots > std::numeric_limits<std::size_t>::max() - expressions.size()) {
        memoryLimitHit = true;
        return features;
    }
    const auto featureCapacity = expressions.size() + reservedProductSlots;
    const long double fixedShellBytes =
        static_cast<long double>(expressions.capacity()) * sizeof(Expression) + remainingNodeBytes +
        static_cast<long double>(featureCapacity) * sizeof(Feature);
    if (fixedShellBytes > maximumFeatureBytes) {
        memoryLimitHit = true;
        return features;
    }
    features.reserve(featureCapacity);
    for (auto& expression : expressions) {
        if (cpuLimit > 0 && processCpu() - startCpu >= cpuLimit) {
            deadlineHit = true;
            break;
        }
        const auto nodes = expression.nodeCount();
        const auto nodeBytes =
            expression.nodeCount() * (sizeof(ExpressionNode) + sizeof(std::size_t));
        ++stats.evaluated;
        if (nodes < stats.evaluatedByNodes.size())
            ++stats.evaluatedByNodes[nodes];
        const auto nextFeatureCapacity = features.capacity();
        const auto prospectiveBytes = expressions.capacity() * sizeof(Expression) +
                                      remainingNodeBytes + (nextFeatureCapacity * sizeof(Feature)) +
                                      retainedValueBytes + rows.size() * sizeof(double) +
                                      kFeatureNodes * sizeof(double) + 32;
        if (prospectiveBytes > maximumFeatureBytes) {
            // Invalid-domain templates do not need a retained prediction
            // vector. Check those without storage before deciding whether the
            // bounded cache is genuinely exhausted.
            bool valid = true;
            for (const auto& row : rows) {
                const auto value = evaluationWorkspace.evaluate(expression, row.inputs);
                ++stats.featureRows;
                if (!value.valid()) {
                    valid = false;
                    break;
                }
                stats.expressionOperations += value.arithmeticOperations();
            }
            if (!valid) {
                Expression discarded = std::move(expression);
                remainingNodeBytes -= nodeBytes;
                ++stats.invalid;
                if (nodes < stats.invalidByNodes.size())
                    ++stats.invalidByNodes[nodes];
                continue;
            }
            memoryLimitHit = true;
            break;
        }
        stats.peakFeatureBytes =
            std::max(stats.peakFeatureBytes, static_cast<std::size_t>(prospectiveBytes));
        Feature f{std::move(expression), {}, true, {}};
        f.values.reserve(rows.size());
        for (const auto& row : rows) {
            const auto v = evaluationWorkspace.evaluate(f.expression, row.inputs);
            ++stats.featureRows;
            if (v.valid()) {
                f.values.push_back(v.value());
                stats.expressionOperations += v.arithmeticOperations();
            } else {
                f.valid = false;
                break;
            }
        }
        if (f.valid) {
            ++stats.valid;
            if (nodes < stats.validByNodes.size())
                ++stats.validByNodes[nodes];
            features.push_back(std::move(f));
            retainedValueBytes += rows.size() * sizeof(double) + 32;
            stats.peakFeatureBytes =
                std::max(stats.peakFeatureBytes,
                         static_cast<std::size_t>(
                             expressions.capacity() * sizeof(Expression) + remainingNodeBytes +
                             features.capacity() * sizeof(Feature) + retainedValueBytes +
                             kFeatureNodes * sizeof(double)));
        } else {
            remainingNodeBytes -= nodeBytes;
            ++stats.invalid;
            if (nodes < stats.invalidByNodes.size())
                ++stats.invalidByNodes[nodes];
        }
    }
    return features;
}

inline std::vector<std::size_t> behaviorallyDiverse(const std::vector<Feature>& features,
                                                    std::size_t rows, std::uint64_t& comparisons,
                                                    std::size_t limit = kDiverseFeatures) {
    std::vector<std::size_t> usable;
    std::vector<std::vector<double>> signatures;
    std::vector<double> variances;
    const std::size_t signatureCount = std::min<std::size_t>(kBehaviorRows, rows);
    for (std::size_t i = 0; i < features.size(); ++i) {
        std::vector<double> v;
        double mean = 0;
        for (std::size_t j = 0; j < signatureCount; ++j) {
            const auto row = signatureCount == rows ? j : j * (rows - 1) / (signatureCount - 1);
            v.push_back(features[i].values[row]);
            mean += v.back();
        }
        mean /= static_cast<double>(signatureCount);
        double norm = 0;
        for (auto& x : v) {
            x -= mean;
            norm += x * x;
        }
        if (norm <= 1e-24L)
            continue;
        variances.push_back(norm);
        norm = std::sqrt(norm);
        for (auto& x : v)
            x /= norm;
        usable.push_back(i);
        signatures.push_back(std::move(v));
    }
    if (usable.empty())
        return {};
    std::vector<std::size_t> selected;
    std::vector<bool> used(usable.size());
    std::vector<std::size_t> position(features.size(), usable.size());
    for (std::size_t i = 0; i < usable.size(); ++i)
        position[usable[i]] = i;
    // Start from maximum sampled variance, then maximize distance modulo sign.
    // This is a bounded diversity heuristic, never equivalence.
    std::size_t first = 0;
    for (std::size_t i = 1; i < usable.size(); ++i)
        if (variances[i] > variances[first] ||
            (variances[i] == variances[first] &&
             structureKey(features[usable[i]].expression) <
                 structureKey(features[usable[first]].expression)))
            first = i;
    selected.push_back(usable[first]);
    used[first] = true;
    while (selected.size() < limit && selected.size() < usable.size()) {
        double bestDistance = -1;
        std::size_t best = usable.size();
        for (std::size_t i = 0; i < usable.size(); ++i) {
            if (used[i])
                continue;
            double nearest = 2;
            for (auto chosen : selected) {
                const auto k = position[chosen];
                double dot = 0;
                for (std::size_t j = 0; j < signatureCount; ++j)
                    dot += signatures[i][j] * signatures[k][j];
                comparisons += signatureCount;
                nearest = std::min(nearest, 1 - std::abs(dot));
            }
            if (nearest > bestDistance || (nearest == bestDistance && best != usable.size() &&
                                           structureKey(features[usable[i]].expression) <
                                               structureKey(features[usable[best]].expression))) {
                bestDistance = nearest;
                best = i;
            }
        }
        if (best == usable.size())
            break;
        selected.push_back(usable[best]);
        used[best] = true;
    }
    return selected;
}

struct Model {
    Expression expression;
    double screenedMse = std::numeric_limits<double>::infinity();
    std::size_t featureCount = 0;
};

struct BeamState {
    std::vector<std::size_t> selected;
    std::vector<std::vector<double>> q;
    std::vector<double> residual;
    double mse = std::numeric_limits<double>::infinity();
};

inline std::vector<Expression> scaledFeatureVariants(const Feature& feature, double coefficient,
                                                     const RegressionProblem& problem,
                                                     const std::vector<Feature>& features) {
    std::vector<Expression> result;
    if (coefficient == 1.0)
        return {feature.expression};
    try {
        const auto scale =
            Expression::constant(coefficient, problem.dimensions(), problem.limits());
        result.push_back(Expression::binary(ExpressionKind::Multiply, scale, feature.expression,
                                            problem.limits()));
        result.push_back(Expression::binary(ExpressionKind::Multiply, feature.expression, scale,
                                            problem.limits()));
        if (feature.productFactors) {
            const auto& [leftIndex, rightIndex] = *feature.productFactors;
            const auto& left = features[leftIndex].expression;
            const auto& right = features[rightIndex].expression;
            for (const auto* target : {&left, &right}) {
                auto scaled =
                    Expression::binary(ExpressionKind::Multiply, scale, *target, problem.limits());
                const auto& other = target == &left ? right : left;
                result.push_back(
                    Expression::binary(ExpressionKind::Multiply, scaled, other, problem.limits()));
                scaled =
                    Expression::binary(ExpressionKind::Multiply, *target, scale, problem.limits());
                result.push_back(
                    Expression::binary(ExpressionKind::Multiply, scaled, other, problem.limits()));
            }
        }
    } catch (const std::length_error&) {}
    return result;
}

inline bool betterModel(const Model& a, const Model& b) {
    if (a.screenedMse != b.screenedMse)
        return a.screenedMse < b.screenedMse;
    if (a.expression.nodeCount() != b.expression.nodeCount())
        return a.expression.nodeCount() < b.expression.nodeCount();
    if (a.expression.depth() != b.expression.depth())
        return a.expression.depth() < b.expression.depth();
    return a.expression.toString() < b.expression.toString();
}

inline bool expressionAllowedBy(const Expression& expression, const ExpressionGrammar& grammar,
                                ExpressionLimits limits) {
    const auto nodes = expression.nodes();
    for (std::size_t i = 0; i < nodes.size(); ++i) {
        const auto kind = nodes[i].kind();
        if (kind == ExpressionKind::Constant) {
            if (!std::isfinite(nodes[i].constantValue()) ||
                std::abs(nodes[i].constantValue()) > limits.maxAbsConstant)
                return false;
        } else if (kind != ExpressionKind::Variable) {
            if (std::find(grammar.operators.begin(), grammar.operators.end(), kind) ==
                grammar.operators.end())
                return false;
            if (kind == ExpressionKind::Powi &&
                std::find(grammar.exponents.begin(), grammar.exponents.end(),
                          nodes[i].exponent()) == grammar.exponents.end())
                return false;
            if (kind == ExpressionKind::NegativePowi &&
                std::find(grammar.negativeExponents.begin(), grammar.negativeExponents.end(),
                          nodes[i].exponent()) == grammar.negativeExponents.end())
                return false;
            if (kind == ExpressionKind::Pow && grammar.powerExponentsAreConstants &&
                (i == 0 || nodes[i - 1].kind() != ExpressionKind::Constant))
                return false;
        }
    }
    return expression.nodeCount() <= limits.maxNodes && expression.depth() <= limits.maxDepth;
}

inline std::optional<Model> fitBeamState(const BeamState& state,
                                         const std::vector<Feature>& features,
                                         const RegressionProblem& problem, std::uint64_t& work) {
    if (state.selected.empty())
        return {};
    const auto& rows = problem.trainingRows();
    const std::size_t n = rows.size(), columns = state.selected.size() + 1;
    std::vector<std::vector<double>> design(n, std::vector<double>(columns, 1.0));
    std::vector<double> y(n);
    for (std::size_t r = 0; r < n; ++r)
        y[r] = rows[r].target;
    for (std::size_t c = 0; c < state.selected.size(); ++c)
        for (std::size_t r = 0; r < n; ++r)
            design[r][c + 1] = features[state.selected[c]].values[r];
    std::vector<double> beta;
    try {
        beta = genetik_rational_detail::householderLeastSquares(design, y, n, columns, 1024 * 1024);
    } catch (const std::invalid_argument&) {
        return {};
    } catch (const std::length_error&) {
        return {};
    }
    work += n * columns * columns;
    for (double coefficient : beta)
        if (!std::isfinite(coefficient) || std::abs(coefficient) > problem.limits().maxAbsConstant)
            return {};
    try {
        std::vector<std::vector<Expression>> termOptions;
        for (std::size_t i = 0; i < state.selected.size(); ++i) {
            const auto coefficient = beta[i + 1];
            if (coefficient == 0.0)
                continue;
            termOptions.push_back(
                scaledFeatureVariants(features[state.selected[i]], coefficient, problem, features));
            if (termOptions.back().empty())
                return {};
        }
        if (termOptions.empty())
            return {};
        std::vector<std::vector<Expression>> terms(1);
        for (const auto& options : termOptions) {
            std::vector<std::vector<Expression>> expanded;
            for (const auto& prefix : terms)
                for (const auto& option : options) {
                    auto next = prefix;
                    next.push_back(option);
                    expanded.push_back(std::move(next));
                }
            terms = std::move(expanded);
        }
        std::optional<Model> best;
        for (auto& choice : terms) {
            // Balance additions by repeatedly joining the shallowest pair.
            while (choice.size() > 1) {
                std::stable_sort(choice.begin(), choice.end(), [](const auto& a, const auto& b) {
                    if (a.depth() != b.depth())
                        return a.depth() < b.depth();
                    return a.toString() < b.toString();
                });
                auto left = std::move(choice[0]), right = std::move(choice[1]);
                choice.erase(choice.begin(), choice.begin() + 2);
                choice.push_back(
                    Expression::binary(ExpressionKind::Add, left, right, problem.limits()));
            }
            Expression base = std::move(choice.front());
            const double intercept = beta.front();
            std::vector<Expression> interceptOptions{base};
            if (intercept != 0.0) {
                const auto constant =
                    Expression::constant(intercept, problem.dimensions(), problem.limits());
                try {
                    interceptOptions.push_back(
                        Expression::binary(ExpressionKind::Add, base, constant, problem.limits()));
                    interceptOptions.push_back(
                        Expression::binary(ExpressionKind::Add, constant, base, problem.limits()));
                } catch (const std::length_error&) {}
            }
            for (auto& expression : interceptOptions) {
                if (expression.nodeCount() > problem.limits().maxNodes ||
                    expression.depth() > problem.limits().maxDepth)
                    continue;
                const auto measured = problem.measure(expression).loss;
                work += n;
                if (measured.state() != FitnessState::Valid)
                    continue;
                Model model{std::move(expression), measured.score(), state.selected.size()};
                if (!best || betterModel(model, *best))
                    best = std::move(model);
            }
        }
        return best;
    } catch (const std::length_error&) {
        return {};
    }
}

inline std::vector<Model> constructBeamModels(const std::vector<Feature>& features,
                                              const RegressionProblem& problem, std::uint64_t& work,
                                              std::size_t beamWidth,
                                              const std::vector<std::size_t>& seedPool) {
    const auto& rows = problem.trainingRows();
    const std::size_t n = rows.size();
    if (n < 2 || beamWidth == 0)
        return {};
    double mean = 0;
    for (const auto& row : rows)
        mean += row.target;
    mean /= n;
    BeamState root;
    root.residual.resize(n);
    double total = 0;
    for (std::size_t i = 0; i < n; ++i) {
        root.residual[i] = rows[i].target - mean;
        total += root.residual[i] * root.residual[i];
    }
    root.mse = total / n;
    std::vector<BeamState> beam;
    // Keep only per-feature means and norms. The previous n-by-feature
    // centered matrix duplicated every cached prediction. Reconstructing the
    // same centered binary64 value as (prediction - mean) in the inner loops
    // preserves its operation order without retaining that second matrix.
    std::vector<double> featureMeans(features.size());
    std::vector<double> featureNorm2(features.size());
    for (std::size_t k = 0; k < features.size(); ++k) {
        if (!features[k].valid || features[k].values.size() != n)
            continue;
        double fm = 0;
        for (double x : features[k].values)
            fm += x;
        fm /= n;
        featureMeans[k] = fm;
        for (std::size_t r = 0; r < n; ++r) {
            const double centered = features[k].values[r] - fm;
            featureNorm2[k] += centered * centered;
        }
    }
    struct PairChoice {
        double gain;
        std::size_t a, b;
    };
    auto pairBetter = [](const PairChoice& a, const PairChoice& b) {
        if (a.gain != b.gain)
            return a.gain > b.gain;
        return std::pair{a.a, a.b} < std::pair{b.a, b.b};
    };
    std::map<std::pair<unsigned, unsigned>, PairChoice> familyBest;
    std::vector<PairChoice> topPairs;
    for (std::size_t ai = 0; ai < seedPool.size(); ++ai)
        for (std::size_t bi = ai + 1; bi < seedPool.size(); ++bi) {
            const auto a = seedPool[ai], b = seedPool[bi];
            double uv = 0, uy = 0, vy = 0, meanA = 0, meanB = 0;
            for (std::size_t r = 0; r < n; ++r) {
                const double u = features[a].values[r] - featureMeans[a];
                const double v = features[b].values[r] - featureMeans[b];
                uv += u * v;
                uy += u * root.residual[r];
                vy += v * root.residual[r];
                meanA += features[a].values[r];
                meanB += features[b].values[r];
            }
            const double uu = featureNorm2[a], vv = featureNorm2[b], det = uu * vv - uv * uv;
            work += n;
            if (!(det > 1024 * std::numeric_limits<double>::epsilon() * uu * vv) ||
                !std::isfinite(det))
                continue;
            const double ba = (uy * vv - vy * uv) / det, bb = (vy * uu - uy * uv) / det;
            const double intercept =
                mean - static_cast<double>(meanA / n) * ba - static_cast<double>(meanB / n) * bb;
            if (!std::isfinite(ba) || !std::isfinite(bb) || !std::isfinite(intercept) ||
                std::abs(ba) > problem.limits().maxAbsConstant ||
                std::abs(bb) > problem.limits().maxAbsConstant ||
                std::abs(intercept) > problem.limits().maxAbsConstant)
                continue;
            const double gain = (uy * uy * vv + vy * vy * uu - 2 * uy * vy * uv) / det;
            if (!(gain > 0) || !std::isfinite(gain))
                continue;
            PairChoice candidate{gain, a, b};
            auto ka = static_cast<unsigned>(features[a].expression.nodes().back().kind());
            auto kb = static_cast<unsigned>(features[b].expression.nodes().back().kind());
            if (ka > kb)
                std::swap(ka, kb);
            auto it = familyBest.find({ka, kb});
            if (it == familyBest.end() || pairBetter(candidate, it->second))
                familyBest[{ka, kb}] = candidate;
            auto pos =
                std::lower_bound(topPairs.begin(), topPairs.end(), candidate,
                                 [](const auto& x, const auto& y) { return x.gain > y.gain; });
            topPairs.insert(pos, candidate);
            if (topPairs.size() > beamWidth * 8)
                topPairs.pop_back();
        }
    for (const auto& [family, candidate] : familyBest) {
        (void)family;
        topPairs.push_back(candidate);
    }
    std::sort(topPairs.begin(), topPairs.end(), pairBetter);
    std::set<std::pair<unsigned, unsigned>> pairFamilies;
    std::set<std::pair<std::size_t, std::size_t>> pairSeen;
    for (const auto& candidate : topPairs) {
        if (!pairSeen.insert({candidate.a, candidate.b}).second)
            continue;
        auto ka = static_cast<unsigned>(features[candidate.a].expression.nodes().back().kind());
        auto kb = static_cast<unsigned>(features[candidate.b].expression.nodes().back().kind());
        if (ka > kb)
            std::swap(ka, kb);
        if (!pairFamilies.insert({ka, kb}).second)
            continue;
        std::vector<double> q1(n), q2(n);
        for (std::size_t r = 0; r < n; ++r) {
            q1[r] = features[candidate.a].values[r] - featureMeans[candidate.a];
            q2[r] = features[candidate.b].values[r] - featureMeans[candidate.b];
        }
        const double normA = std::sqrt(featureNorm2[candidate.a]);
        if (!(normA > 0))
            continue;
        for (auto& x : q1)
            x /= normA;
        for (int pass = 0; pass < 2; ++pass) {
            double p = 0;
            for (std::size_t r = 0; r < n; ++r)
                p += q2[r] * q1[r];
            for (std::size_t r = 0; r < n; ++r)
                q2[r] -= p * q1[r];
        }
        const double normB = std::sqrt(std::inner_product(q2.begin(), q2.end(), q2.begin(), 0.0));
        if (!(normB > 0))
            continue;
        for (auto& x : q2)
            x /= normB;
        BeamState state;
        state.selected = {candidate.a, candidate.b};
        std::sort(state.selected.begin(), state.selected.end());
        state.q = {std::move(q1), std::move(q2)};
        state.residual = root.residual;
        for (const auto& q : state.q) {
            double p = 0;
            for (std::size_t r = 0; r < n; ++r)
                p += state.residual[r] * q[r];
            for (std::size_t r = 0; r < n; ++r)
                state.residual[r] -= p * q[r];
        }
        double error = 0;
        for (double x : state.residual)
            error += x * x;
        state.mse = error / n;
        beam.push_back(std::move(state));
        if (beam.size() >= beamWidth)
            break;
    }
    std::vector<Model> models;
    std::set<std::string> modelKeys;
    const std::size_t maxTerms = std::min<std::size_t>(3, n > 1 ? n - 1 : 0);
    for (auto index : seedPool) {
        BeamState state;
        state.selected = {index};
        auto model = fitBeamState(state, features, problem, work);
        if (model && modelKeys.insert(structureKey(model->expression)).second)
            models.push_back(std::move(*model));
    }
    for (const auto& state : beam) {
        auto model = fitBeamState(state, features, problem, work);
        if (model && modelKeys.insert(structureKey(model->expression)).second)
            models.push_back(std::move(*model));
    }
    for (std::size_t depth = 3; depth <= maxTerms; ++depth) {
        std::vector<BeamState> nextBeam;
        for (const auto& state : beam) {
            struct Scored {
                double gain;
                std::size_t index;
                std::vector<double> q;
            };
            std::vector<Scored> top;
            top.reserve(beamWidth * 2);
            for (std::size_t k = 0; k < features.size(); ++k) {
                if (!features[k].valid || std::find(state.selected.begin(), state.selected.end(),
                                                    k) != state.selected.end())
                    continue;
                const auto& featureValues = features[k].values;
                double norm2 = featureNorm2[k], dot = 0;
                for (std::size_t r = 0; r < n; ++r)
                    dot += (featureValues[r] - featureMeans[k]) * state.residual[r];
                for (const auto& q : state.q) {
                    double projection = 0;
                    for (std::size_t r = 0; r < n; ++r)
                        projection += (featureValues[r] - featureMeans[k]) * q[r];
                    norm2 -= projection * projection;
                }
                work += n * (state.q.size() + 1);
                if (!(norm2 > 1024 * std::numeric_limits<double>::epsilon() * featureNorm2[k]) ||
                    !std::isfinite(norm2))
                    continue;
                const double gain = dot * dot / norm2;
                if (!(gain > 0) || !std::isfinite(gain))
                    continue;
                const auto position = std::lower_bound(
                    top.begin(), top.end(), gain,
                    [](const Scored& item, double value) { return item.gain > value; });
                top.insert(position, Scored{gain, k, {}});
                if (top.size() > beamWidth)
                    top.pop_back();
            }
            for (auto& scored : top) {
                scored.q.resize(n);
                for (std::size_t r = 0; r < n; ++r)
                    scored.q[r] = features[scored.index].values[r] - featureMeans[scored.index];
                for (int pass = 0; pass < 2; ++pass)
                    for (const auto& prior : state.q) {
                        double projection = 0;
                        for (std::size_t r = 0; r < n; ++r)
                            projection += scored.q[r] * prior[r];
                        for (std::size_t r = 0; r < n; ++r)
                            scored.q[r] -= projection * prior[r];
                    }
                const auto norm = std::sqrt(
                    std::inner_product(scored.q.begin(), scored.q.end(), scored.q.begin(), 0.0));
                if (!(norm > 0) || !std::isfinite(norm))
                    continue;
                for (auto& x : scored.q)
                    x /= norm;
                BeamState child = state;
                child.selected.push_back(scored.index);
                child.q.push_back(std::move(scored.q));
                double projection = 0, residual2 = 0;
                for (std::size_t r = 0; r < n; ++r)
                    projection += child.residual[r] * child.q.back()[r];
                for (std::size_t r = 0; r < n; ++r) {
                    child.residual[r] -= projection * child.q.back()[r];
                    residual2 += child.residual[r] * child.residual[r];
                }
                child.mse = residual2 / n;
                nextBeam.push_back(std::move(child));
            }
        }
        std::sort(nextBeam.begin(), nextBeam.end(), [&](const auto& a, const auto& b) {
            if (a.mse != b.mse)
                return a.mse < b.mse;
            std::vector<std::string> ak, bk;
            for (auto i : a.selected)
                ak.push_back(structureKey(features[i].expression));
            for (auto i : b.selected)
                bk.push_back(structureKey(features[i].expression));
            return ak < bk;
        });
        std::set<std::vector<std::size_t>> seenStates;
        beam.clear();
        for (auto& state : nextBeam)
            if (seenStates.insert(state.selected).second) {
                beam.push_back(std::move(state));
                if (beam.size() == beamWidth)
                    break;
            }
        for (const auto& state : beam) {
            auto model = fitBeamState(state, features, problem, work);
            if (model && modelKeys.insert(structureKey(model->expression)).second)
                models.push_back(std::move(*model));
        }
        if (beam.empty())
            break;
    }
    std::sort(models.begin(), models.end(), betterModel);
    return models;
}

struct BuiltBatch {
    InitialExpressionBatch batch;
    BuilderStats stats;
};
inline std::vector<std::size_t> jointFeaturePool(const std::vector<Feature>& features,
                                                 std::size_t cap, std::uint64_t seed) {
    std::vector<std::size_t> valid;
    for (std::size_t i = 0; i < features.size(); ++i)
        if (features[i].valid)
            valid.push_back(i);
    std::set<std::size_t> terminals;
    for (auto i : valid)
        if (features[i].expression.nodeCount() == 1)
            terminals.insert(i);

    std::mt19937 engine(static_cast<std::uint32_t>(seed ^ 0x7f4a7c15U));
    std::shuffle(valid.begin(), valid.end(), engine);
    std::vector<std::size_t> result(terminals.begin(), terminals.end());
    std::set<std::size_t> included = terminals;
    for (auto i : valid) {
        if (result.size() >= cap)
            break;
        if (included.insert(i).second)
            result.push_back(i);
    }
    std::sort(result.begin(), result.end());
    return result;
}

inline BuiltBatch buildJointCandidates(const RegressionProblem& problem,
                                       const ExpressionGrammar& sourceGrammar, std::uint64_t seed,
                                       std::size_t maximumExpressions,
                                       const ConstructiveInitializerConfig& config,
                                       double cpuLimit = 0) {
    const std::size_t featurePoolLimit =
        std::min(config.maximumFeaturePool, config.maximumEnumeratedFeatures);
    const std::size_t productRetain =
        std::min(config.retainedProducts, config.maximumPairCandidates);
    const std::size_t featureNodeLimit = config.maximumFeatureNodes;
    const double pairFraction = config.randomPairFraction;
    if (featurePoolLimit == 0 || productRetain == 0 || featureNodeLimit == 0 ||
        featureNodeLimit > kFeatureNodes || !(pairFraction > 0.0 && pairFraction <= 1.0))
        throw std::invalid_argument("invalid experimental constructor resource setting");
    BuiltBatch built;
    auto& stats = built.stats;
    auto accountedWork = [&] {
        constexpr auto maximum = std::numeric_limits<std::uint64_t>::max();
        const auto add = [](std::uint64_t a, std::uint64_t b) {
            return b > maximum - a ? maximum : a + b;
        };
        const auto multiply = [](std::uint64_t a, std::uint64_t b) {
            return a && b > maximum / a ? maximum : a * b;
        };
        auto total = multiply(stats.generated, featureNodeLimit + 1);
        total = add(total, stats.featureRows);
        total = add(total, stats.screeningOperations);
        total = add(total, stats.pairDraws);
        return add(total, stats.pairScoreRows);
    };
    const double wholeCpu = processCpu();
    const auto limits = problem.limits();
    const auto hasOperator = [&](ExpressionKind kind) {
        return std::find(sourceGrammar.operators.begin(), sourceGrammar.operators.end(), kind) !=
               sourceGrammar.operators.end();
    };
    if (!hasOperator(ExpressionKind::Add) || !hasOperator(ExpressionKind::Multiply)) {
        built.batch.status = "unsupported_grammar";
        built.batch.detail = "constructive equations require Add and Multiply in the grammar";
        return built;
    }
    ExpressionLimits featureLimits{featureNodeLimit, kFeatureDepth, limits.maxAbsConstant,
                                   limits.maxArithmeticOperations};
    auto featureGrammar = sourceGrammar;
    if (!sourceGrammar.constants.empty()) {
        const auto terminal = *std::min_element(
            sourceGrammar.constants.begin(), sourceGrammar.constants.end(), [](double a, double b) {
                const auto da = std::abs(a - 1.0);
                const auto db = std::abs(b - 1.0);
                return da == db ? a < b : da < db;
            });
        featureGrammar.constants = {terminal};
    } else if (sourceGrammar.continuousProbability > 0) {
        featureGrammar.constants = {
            std::clamp(1.0, sourceGrammar.continuousLower, sourceGrammar.continuousUpper)};
    } else {
        featureGrammar.constants.clear();
    }
    featureGrammar.continuousProbability = 0;
    featureGrammar.initialMaxDepth = kFeatureDepth;
    const auto startGen = processCpu();
    FeatureFactory factory(problem.dimensions(), featureLimits, featureGrammar);
    const auto templateCounts = featureTemplateCounts(featureGrammar, problem.dimensions(),
                                                      featureNodeLimit, kFeatureDepth);
    std::uint64_t estimatedFeatures = 0;
    for (std::size_t nodes = 1; nodes <= featureNodeLimit; ++nodes) {
        const auto count = templateCounts[nodes][kFeatureDepth];
        if (count > std::numeric_limits<std::uint64_t>::max() - estimatedFeatures) {
            built.batch.status = "resource_limit";
            built.batch.detail = "feature-count preflight overflow";
            return built;
        }
        estimatedFeatures += count;
    }
    if (productRetain > std::numeric_limits<std::size_t>::max() - estimatedFeatures) {
        built.batch.status = "resource_limit";
        built.batch.detail = "joint feature capacity arithmetic overflow";
        built.batch.workUnits = 1;
        return built;
    }
    // Bound enumeration and its result separately. The factory releases its
    // memo before evaluation; the old estimate charged eight full expression
    // copies and three prediction matrices simultaneously, although that peak
    // cannot occur after ownership transfer and lazy centering.
    const long double rowCount = static_cast<long double>(problem.sampleCount());
    long double memoObjects = 0, memoNodes = 0, outputNodes = 0, maxLevelObjects = 0;
    long double maxLevelNodes = 0, maxLevel = 0;
    for (std::size_t nodes = 1; nodes <= featureNodeLimit; ++nodes) {
        const auto outputCount = templateCounts[nodes][kFeatureDepth];
        maxLevel = std::max(maxLevel, static_cast<long double>(outputCount));
        maxLevelObjects = std::max(maxLevelObjects, static_cast<long double>(outputCount));
        outputNodes += static_cast<long double>(nodes) * outputCount;
        maxLevelNodes = std::max(maxLevelNodes, static_cast<long double>(nodes) * outputCount);
        for (std::size_t depth = 1; depth < kFeatureDepth; ++depth) {
            const auto count = templateCounts[nodes][depth];
            memoObjects += count;
            memoNodes += static_cast<long double>(nodes) * count;
        }
    }
    const long double nodeDynamicBytes = sizeof(ExpressionNode) + sizeof(std::size_t);
    const long double memoBytes =
        2 * memoObjects * sizeof(Expression) + memoNodes * nodeDynamicBytes;
    const long double maxLevelBytes = 2 * maxLevelObjects * sizeof(Expression) +
                                      maxLevelNodes * nodeDynamicBytes +
                                      maxLevel * (sizeof(std::string) + 32 * featureNodeLimit + 32);
    const long double enumerationBytes =
        memoBytes + maxLevelBytes +
        static_cast<long double>(estimatedFeatures) * sizeof(Expression) +
        outputNodes * nodeDynamicBytes;
    // This is the worst case if every enumerated expression is valid. Invalid
    // domains are checked without retaining a full prediction vector once the
    // configured workspace limit would otherwise be crossed.
    const long double predictionBytes =
        static_cast<long double>(estimatedFeatures) * rowCount * sizeof(double);
    const long double featureBytes =
        predictionBytes + static_cast<long double>(estimatedFeatures) *
                              (sizeof(Feature) + featureNodeLimit * nodeDynamicBytes + 32);
    const long double enumerationWorkEstimate =
        static_cast<long double>(estimatedFeatures) * (rowCount + featureNodeLimit + 2);
    const long double peakStaticEstimate = std::max(enumerationBytes, featureBytes);
    stats.estimatedWorkspaceBytes = peakStaticEstimate > std::numeric_limits<std::size_t>::max()
                                        ? std::numeric_limits<std::size_t>::max()
                                        : static_cast<std::size_t>(peakStaticEstimate);
    stats.estimatedTemplates = estimatedFeatures;
    if (estimatedFeatures > config.maximumEnumeratedFeatures ||
        enumerationBytes > config.maximumFeatureBytes ||
        enumerationWorkEstimate > config.maximumWorkUnits) {
        built.batch.status = "resource_limit";
        built.batch.detail = "feature enumeration exceeds configured count, memory or work bound";
        built.batch.workUnits = 1;
        return built;
    }
    std::vector<Expression> expressions;
    try {
        expressions = factory.enumerate(featureNodeLimit, kFeatureDepth,
                                        static_cast<std::size_t>(estimatedFeatures));
    } catch (const std::length_error&) {
        built.batch.status = "resource_limit";
        built.batch.detail = "feature enumeration exceeds configured expression limits";
        built.batch.workUnits = accountedWork();
        return built;
    }
    stats.generationCpu = processCpu() - startGen;
    stats.generated = expressions.size();
    for (const auto& expression : expressions)
        if (expression.nodeCount() < stats.generatedByNodes.size())
            ++stats.generatedByNodes[expression.nodeCount()];
    bool deadline = false;
    bool featureMemoryLimit = false;
    const double startEval = processCpu();
    auto features =
        evaluateFeatures(std::move(expressions), problem, stats, cpuLimit,
                         config.maximumFeatureBytes, productRetain, deadline, featureMemoryLimit);
    stats.featureCpu = processCpu() - startEval;
    if (featureMemoryLimit) {
        built.batch.status = "resource_limit";
        built.batch.detail = "feature prediction cache exceeds configured memory allowance";
        built.batch.workUnits = accountedWork();
        return built;
    }
    // evaluateFeatures takes a reference. Its peak includes the source vector's
    // storage on every recorded sample. Release that storage before the pool
    // stage. Keep all node and prediction charges in the remaining upper bound.
    const std::size_t sourceBytes = expressions.capacity() * sizeof(Expression);
    std::vector<Expression>().swap(expressions);
    const auto retainedFeatureBytes = stats.peakFeatureBytes >= sourceBytes
                                          ? stats.peakFeatureBytes - sourceBytes
                                          : stats.peakFeatureBytes;
    const long double prePoolWork =
        static_cast<long double>(stats.generated) * (featureNodeLimit + 1) + stats.featureRows +
        static_cast<long double>(features.size()) * 3;
    if (prePoolWork > config.maximumWorkUnits) {
        built.batch.status = "resource_limit";
        built.batch.detail = "feature scoring exceeds configured work allowance";
        built.batch.workUnits = accountedWork();
        return built;
    }
    const std::size_t inputPool = std::min(featurePoolLimit, features.size());
    const long double terminalBound = static_cast<long double>(problem.dimensions()) + 1;
    const long double poolOutputBound =
        std::max(static_cast<long double>(inputPool), terminalBound);
    const long double featurePoolScratchBytes =
        3 * static_cast<long double>(features.size()) * sizeof(std::size_t) +
        3 * poolOutputBound * sizeof(std::size_t) +
        (poolOutputBound + terminalBound) *
            (sizeof(std::size_t) + 3 * sizeof(void*));
    if (static_cast<long double>(retainedFeatureBytes) + featurePoolScratchBytes >
        config.maximumFeatureBytes) {
        built.batch.status = "resource_limit";
        built.batch.detail = "feature-pool working set exceeds configured memory allowance";
        built.batch.workUnits = accountedWork();
        return built;
    }
    const double diversityStart = processCpu();
    auto pool = jointFeaturePool(features, inputPool, seed);
    stats.diversityCpu = processCpu() - diversityStart;
    stats.screeningOperations += features.size() * 3;
    for (auto index : pool)
        stats.selectedFeatureExpressions.push_back(features[index].expression.toString());
    const auto& rows = problem.trainingRows();
    const std::size_t n = rows.size();
    using NodeDepthCounts =
        std::array<std::array<std::uint64_t, kFeatureDepth + 1>, kFeatureNodes + 1>;
    const double pairCountStart = processCpu();
    std::map<ExpressionKind, NodeDepthCounts> unaryCounts;
    std::map<ExpressionKind, NodeDepthCounts> unaryPoolCounts;
    for (const auto& feature : features) {
        const auto root = feature.expression.nodes().back().kind();
        if (expressionArity(root) == 1) {
            auto& count =
                unaryCounts[root][feature.expression.nodeCount()][feature.expression.depth()];
            if (count != std::numeric_limits<std::uint64_t>::max())
                ++count;
        }
    }
    for (const auto index : pool) {
        const auto root = features[index].expression.nodes().back().kind();
        if (expressionArity(root) == 1) {
            auto& count = unaryPoolCounts[root][features[index].expression.nodeCount()]
                                         [features[index].expression.depth()];
            if (count != std::numeric_limits<std::uint64_t>::max())
                ++count;
        }
    }
    auto legalCrossFamilyPairs = [&](const NodeDepthCounts& left, const NodeDepthCounts& right) {
        long double count = 0;
        for (std::size_t na = 1; na <= featureNodeLimit; ++na)
            for (std::size_t da = 1; da <= kFeatureDepth; ++da)
                for (std::size_t nb = 1; nb <= featureNodeLimit; ++nb)
                    for (std::size_t db = 1; db <= kFeatureDepth; ++db)
                        if (na + nb + 1 <= limits.maxNodes &&
                            std::max(da, db) + 1 <= limits.maxDepth)
                            count += static_cast<long double>(left[na][da]) * right[nb][db];
        return count;
    };
    long double crossFamilyPairs = 0, pooledCrossFamilyPairs = 0;
    for (auto first = unaryCounts.begin(); first != unaryCounts.end(); ++first)
        for (auto second = std::next(first); second != unaryCounts.end(); ++second) {
            crossFamilyPairs += legalCrossFamilyPairs(first->second, second->second);
            const auto poolFirst = unaryPoolCounts.find(first->first);
            const auto poolSecond = unaryPoolCounts.find(second->first);
            if (poolFirst != unaryPoolCounts.end() && poolSecond != unaryPoolCounts.end())
                pooledCrossFamilyPairs +=
                    legalCrossFamilyPairs(poolFirst->second, poolSecond->second);
        }
    const long double poolPairs =
        static_cast<long double>(pool.size()) * (pool.size() > 0 ? pool.size() - 1 : 0) / 2;
    // The historical pair vector was the union of every pool pair and every
    // legal pair from distinct unary-root families. Count that union exactly,
    // subtracting its overlap, instead of materializing/sorting up to millions
    // of pairs that the subsequent sampling loop immediately discarded.
    const long double sourcePairEstimate = poolPairs + crossFamilyPairs - pooledCrossFamilyPairs;
    stats.estimatedPairCount = sourcePairEstimate > std::numeric_limits<std::uint64_t>::max()
                                   ? std::numeric_limits<std::uint64_t>::max()
                                   : static_cast<std::uint64_t>(sourcePairEstimate);
    stats.pairCardinalityCpu = processCpu() - pairCountStart;
    if (!std::isfinite(sourcePairEstimate) || sourcePairEstimate < 0) {
        built.batch.status = "resource_limit";
        built.batch.detail = "feature-pair count overflow";
        built.batch.workUnits = accountedWork();
        return built;
    }
    const long double beamPool = static_cast<long double>(pool.size()) + productRetain;
    const long double beamPairs = beamPool * (beamPool > 0 ? beamPool - 1 : 0) / 2;
    const long double maxTerms = std::min<std::size_t>(3, n > 1 ? n - 1 : 0);
    // maxTerms is capped at three, so the only beam-expansion stage scans the
    // complete feature set, including every reserved product, against two existing
    // orthogonal columns and the residual: three row passes per candidate.
    const long double expansionWork =
        maxTerms >= 3
            ? (static_cast<long double>(features.size()) + productRetain) * config.beamWidth * 3 * n
            : 0;
    const long double screeningWork = beamPairs * n + expansionWork;
    // A plain feature has two scale placements. A product feature has those
    // two plus four factor-preserving placements, so the true worst case is
    // six. Each term set has at most three intercept orientations.
    constexpr long double maximumVariantsPerFeature = 6;
    constexpr long double maximumInterceptVariants = 3;
    const long double beamWidth = static_cast<long double>(config.beamWidth);
    // At most beamWidth states are fitted at the two-term and three-term
    // stages: nextBeam is sorted and pruned before fitting. Bound each stage
    // separately by its actual maximum arity instead of charging every
    // unpruned beamWidth-squared extension as a three-term fit.
    // A one-feature fit performs one QR solve (up to 4 row operations) and
    // may materialize six coefficient placements for a product feature,
    // each with up to three intercept orientations.
    long double fitWorkPerRow =
        beamPool * (4 + maximumVariantsPerFeature * maximumInterceptVariants);
    if (maxTerms >= 2)
        fitWorkPerRow += beamWidth * (9 + maximumVariantsPerFeature * maximumVariantsPerFeature *
                                              maximumInterceptVariants);
    if (maxTerms >= 3)
        fitWorkPerRow +=
            beamWidth * (16 + maximumVariantsPerFeature * maximumVariantsPerFeature *
                                  maximumVariantsPerFeature * maximumInterceptVariants);
    // The feature-count scan and pool shuffle are linear, not a second full
    // prediction/diversity pass. Bound every non-pair stage, then reserve a
    // worst-case 64 rejected draws and two row passes per sampled pair. The
    // sample count is capped by both declared pair and work allowances.
    const long double fixedWork =
        static_cast<long double>(stats.generated) * (featureNodeLimit + 1) + stats.featureRows +
        static_cast<long double>(features.size()) * 3 +
        static_cast<long double>(productRetain) * n + screeningWork + fitWorkPerRow * n + 1024;
    if (fixedWork >= config.maximumWorkUnits) {
        built.batch.status = "resource_limit";
        built.batch.detail = "feature screening and beam work exceeds configured allowance";
        built.batch.workUnits = accountedWork();
        return built;
    }
    const long double perSampleWorstCase = 64 + 2 * static_cast<long double>(n);
    const long double sampleCapacityByWork =
        std::floor((config.maximumWorkUnits - fixedWork) / perSampleWorstCase);
    const long double requestedSamples =
        std::max<long double>(1, std::floor(sourcePairEstimate * pairFraction));
    const long double sampledPairEstimate =
        std::min({requestedSamples, static_cast<long double>(config.maximumPairCandidates),
                  sampleCapacityByWork});
    const bool sampleCapped = sampledPairEstimate < requestedSamples;
    if (sampledPairEstimate < 1) {
        built.batch.status = "resource_limit";
        built.batch.detail = "no pair sample fits the declared work and pair limits";
        built.batch.workUnits = accountedWork();
        return built;
    }
    if (sampleCapped) {
        built.batch.status = "bounded_pair_sampling";
        built.batch.detail = "pair proposals capped by configured work and pair allowances";
    }
    const long double estimatedPairBytes =
        sampledPairEstimate * sizeof(std::pair<std::size_t, std::size_t>);
    const long double estimatedWork = fixedWork + sampledPairEstimate * perSampleWorstCase;
    stats.estimatedWork = estimatedWork;
    const long double structuralKeyBytes =
        static_cast<long double>(features.size() + productRetain) *
        sizeof(std::pair<std::uint64_t, std::size_t>);
    struct PairScore {
        double gain;
        std::size_t a, b;
    };
    const long double productBytes =
        static_cast<long double>(productRetain) *
        (n * sizeof(double) + (2 * featureNodeLimit + 1) * nodeDynamicBytes);
    // evaluateFeatures reserved enough shell slots for every retained product,
    // so joint.reserve below is a no-op and cannot create an old+new peak.
    const long double transientJointShellBytes = 0;
    // Both the priority_queue backing vector and selectedPairs may grow to
    // nearly twice the requested count. They coexist while draining/sorting.
    const long double pairSelectionBytes =
        4 * static_cast<long double>(productRetain) * sizeof(PairScore);
    const long double jointPoolBytes =
        (static_cast<long double>(pool.size()) * 4 +
         static_cast<long double>(productRetain) * 2) *
        sizeof(std::size_t);
    const long double candidateExpressionBytes =
        sizeof(Expression) + static_cast<long double>(limits.maxNodes) * nodeDynamicBytes;
    // fitBeamState builds a Cartesian set of at most 6^3 placement variants
    // before scoring them. Returned model trees remain live through ordering;
    // ordering uses indices so it does not deep-copy those trees again.
    const long double fitMaterializationBytes = (252 + 54) * candidateExpressionBytes;
    const long double retainedModelBytes =
        (beamPool + 2 * beamWidth) *
        (candidateExpressionBytes + sizeof(double) + sizeof(std::size_t));
    // The model/family/expression sets retain formatted keys while each
    // candidate is compared. Their count is bounded by the same model count.
    const long double candidateTextBytes =
        (beamPool + 2 * beamWidth + pool.size() + productRetain + maximumExpressions + 1) *
        (32 * static_cast<long double>(limits.maxNodes) + 128);
    const long double beamShellBytes =
        (2 * static_cast<long double>(config.beamWidth) +
         static_cast<long double>(config.beamWidth) * config.beamWidth) *
        sizeof(BeamState);
    const long double modelIndexBytes =
        3 * (beamPool + 2 * beamWidth) * sizeof(std::size_t) +
        static_cast<long double>(maximumExpressions) * sizeof(std::size_t);
    const long double pairAndBeamWorkspaceBytes =
        retainedFeatureBytes + structuralKeyBytes + estimatedPairBytes + productBytes +
        transientJointShellBytes + pairSelectionBytes + jointPoolBytes + fitMaterializationBytes +
        retainedModelBytes + candidateTextBytes + beamShellBytes +
        modelIndexBytes +
        static_cast<long double>(features.size()) * sizeof(double) * 2 +
        (4 * static_cast<long double>(config.beamWidth) * config.beamWidth +
         8 * static_cast<long double>(config.beamWidth)) *
            n * sizeof(double) +
        static_cast<long double>(n) * (sizeof(double) * 4 + sizeof(std::size_t) * 8);
    const long double workspaceBytes =
        std::max({enumerationBytes, static_cast<long double>(stats.peakFeatureBytes),
                  static_cast<long double>(retainedFeatureBytes) + featurePoolScratchBytes,
                  pairAndBeamWorkspaceBytes});
    stats.estimatedWorkspaceBytes = workspaceBytes > std::numeric_limits<std::size_t>::max()
                                        ? std::numeric_limits<std::size_t>::max()
                                        : static_cast<std::size_t>(workspaceBytes);
    if (sampledPairEstimate > config.maximumPairCandidates ||
        beamPairs > config.maximumPairCandidates || workspaceBytes > config.maximumFeatureBytes ||
        estimatedWork > config.maximumWorkUnits) {
        built.batch.status = "resource_limit";
        built.batch.detail = "feature pairing exceeds configured work, memory or pair bound";
        built.batch.workUnits = accountedWork();
        return built;
    }
    double ymean = 0;
    for (const auto& row : rows)
        ymean += row.target;
    ymean /= n;
    const std::size_t targetPairs = static_cast<std::size_t>(sampledPairEstimate);
    std::mt19937 engine(static_cast<std::uint32_t>(seed ^ 0x85ebca6bU));
    std::uniform_int_distribution<std::size_t> pick(0, features.empty() ? 0 : features.size() - 1);
    std::vector<std::pair<std::size_t, std::size_t>> pairs;
    pairs.reserve(targetPairs);
    const std::size_t maxDraws = targetPairs > (std::numeric_limits<std::size_t>::max() - 1024) / 64
                                     ? std::numeric_limits<std::size_t>::max()
                                     : targetPairs * 64 + 1024;
    std::size_t draws = 0;
    const double sampleStart = processCpu();
    while (pairs.size() < targetPairs && draws < maxDraws) {
        ++draws;
        auto a = pick(engine), b = pick(engine);
        if (a == b)
            continue;
        if (a > b)
            std::swap(a, b);
        if (features[a].expression.nodeCount() + features[b].expression.nodeCount() + 1 >
                limits.maxNodes ||
            std::max(features[a].expression.depth(), features[b].expression.depth()) + 1 >
                limits.maxDepth)
            continue;
        pairs.emplace_back(a, b);
    }
    stats.pairSamplingCpu = processCpu() - sampleStart;
    stats.pairDraws = draws;
    if (pairs.size() < targetPairs) {
        built.batch.status = "partial_pair_sampling";
        built.batch.detail = "bounded random pair sampling produced a partial candidate set";
    }

    stats.compositionAttempts = pairs.size();
    auto pairHigher = [](const PairScore& a, const PairScore& b) {
        if (a.gain != b.gain)
            return a.gain > b.gain;
        return std::pair{a.a, a.b} < std::pair{b.a, b.b};
    };
    std::priority_queue<PairScore, std::vector<PairScore>, decltype(pairHigher)> topPairs(
        pairHigher);
    const double pairStart = processCpu();
    // Reuse one row buffer for the exact binary64 products used by both
    // screening passes. The previous loop recomputed every product for the
    // centered covariance pass. Keeping the multiply and accumulation order
    // unchanged makes this a behavior-preserving implementation optimization.
    std::vector<double> pairProduct(n);
    // The random control samples pairs with replacement. Sort those pairs into
    // groups and score each distinct pair once, while preserving the number of
    // identical entries that would have entered the bounded top-K heap. The
    // heap comparator defines a total order by score and pair index, so this
    // produces the same selected multiset and final sorted candidate order.
    std::sort(pairs.begin(), pairs.end());
    for (std::size_t pairBegin = 0; pairBegin < pairs.size();) {
        std::size_t pairEnd = pairBegin + 1;
        while (pairEnd < pairs.size() && pairs[pairEnd] == pairs[pairBegin])
            ++pairEnd;
        const auto multiplicity = pairEnd - pairBegin;
        const auto [a, b] = pairs[pairBegin];
        ++stats.uniquePairScores;
        stats.reusedPairScores += multiplicity - 1;
        // Charge the bounded two-row-pass cost before scoring. Invalid pairs
        // can stop early, but never make the accounting larger than its cap.
        stats.pairScoreRows += 2 * n;
        pairBegin = pairEnd;
        if (cpuLimit > 0 && processCpu() - wholeCpu >= cpuLimit) {
            deadline = true;
            break;
        }
        try {
            if (features[a].expression.nodeCount() + features[b].expression.nodeCount() + 1 >
                    limits.maxNodes ||
                std::max(features[a].expression.depth(), features[b].expression.depth()) + 1 >
                    limits.maxDepth) {
                stats.compositionRejected += multiplicity;
                continue;
            }
            double mean = 0, maxAbs = 0;
            bool valid = true;
            for (std::size_t r = 0; r < n; ++r) {
                volatile double p = features[a].values[r] * features[b].values[r];
                const double value = p;
                if (!std::isfinite(value)) {
                    valid = false;
                    break;
                }
                pairProduct[r] = value;
                mean += value;
                maxAbs = std::max(maxAbs, std::abs(value));
            }
            // Keep the historical logical-work accounting, including repeated
            // random draws, while recording actual pair computations above.
            if (!valid) {
                stats.invalid += multiplicity;
                continue;
            }
            mean /= n;
            double centered = 0, covariance = 0;
            for (std::size_t r = 0; r < n; ++r) {
                const double p = pairProduct[r] - mean;
                centered += p * p;
                covariance += p * (rows[r].target - ymean);
            }
            stats.compositionCandidates += multiplicity;
            const double tolerance =
                128 * std::numeric_limits<double>::epsilon() * n * maxAbs * maxAbs;
            if (!(centered > tolerance) || !std::isfinite(centered))
                continue;
            const double gain = covariance * covariance / centered;
            if (!std::isfinite(gain))
                continue;
            PairScore scored{gain, a, b};
            for (std::size_t copy = 0; copy < std::min(multiplicity, productRetain); ++copy) {
                if (topPairs.size() < productRetain)
                    topPairs.push(scored);
                else if (pairHigher(scored, topPairs.top())) {
                    topPairs.pop();
                    topPairs.push(scored);
                }
            }
        } catch (const std::length_error&) {
            ++stats.compositionRejected;
        }
    }
    stats.compositionCpu = processCpu() - pairStart;
    std::vector<std::pair<std::uint64_t, std::size_t>> seen;
    seen.reserve(features.size() + productRetain);
    for (std::size_t index = 0; index < features.size(); ++index)
        seen.emplace_back(structureFingerprint(features[index].expression), index);
    std::sort(seen.begin(), seen.end());
    const std::size_t baseFeatureCount = features.size();
    std::vector<Feature> joint = std::move(features);
    // Capacity was already included in the conservative workspace check.
    // Reserving here prevents the unaccounted 2x vector growth peak while
    // retaining every feature and the same deterministic append order.
    joint.reserve(joint.size() + productRetain);
    std::vector<PairScore> selectedPairs;
    while (!topPairs.empty()) {
        selectedPairs.push_back(topPairs.top());
        topPairs.pop();
    }
    std::sort(selectedPairs.begin(), selectedPairs.end(),
              [&](const auto& a, const auto& b) { return pairHigher(a, b); });
    for (auto& pair : selectedPairs) {
        try {
            auto expression = Expression::binary(ExpressionKind::Multiply, joint[pair.a].expression,
                                                 joint[pair.b].expression, limits);
            const auto key = structureKey(expression);
            const auto fingerprint = structureFingerprint(key);
            const auto first = std::lower_bound(
                seen.begin(), seen.end(), fingerprint,
                [](const auto& entry, std::uint64_t value) { return entry.first < value; });
            bool duplicate = false;
            for (auto match = first; match != seen.end() && match->first == fingerprint; ++match)
                if (structureKey(joint[match->second].expression) == key) {
                    duplicate = true;
                    break;
                }
            if (duplicate) {
                ++stats.duplicateStructures;
                continue;
            }
            std::vector<double> values;
            values.reserve(n);
            for (std::size_t r = 0; r < n; ++r) {
                volatile double value = joint[pair.a].values[r] * joint[pair.b].values[r];
                if (!std::isfinite(value)) {
                    values.clear();
                    break;
                }
                values.push_back(static_cast<double>(value));
                ++stats.featureRows;
            }
            if (values.size() != n) {
                ++stats.invalid;
                continue;
            }
            Feature f{std::move(expression), std::move(values), true, {}};
            stats.selectedProductExpressions.push_back(f.expression.toString());
            f.productFactors = std::make_pair(pair.a, pair.b);
            const auto featureIndex = joint.size();
            joint.push_back(std::move(f));
            const auto insertAt =
                std::upper_bound(seen.begin(), seen.end(), std::pair{fingerprint, featureIndex});
            seen.insert(insertAt, {fingerprint, featureIndex});
            ++stats.compositionCandidates;
        } catch (const std::length_error&) {
            ++stats.compositionRejected;
        }
    }
    const double constructStart = processCpu();
    auto jointPool = pool;
    for (std::size_t i = baseFeatureCount; i < joint.size(); ++i)
        jointPool.push_back(i);
    auto models =
        constructBeamModels(joint, problem, stats.screeningOperations, config.beamWidth, jointPool);
    stats.screeningCpu = processCpu() - constructStart;
    stats.constructionCpu =
        stats.generationCpu + stats.featureCpu + stats.compositionCpu + stats.screeningCpu;
    std::set<std::string> equations;
    std::set<std::string> equationFamilies;
    std::vector<std::size_t> orderedModelIndices;
    orderedModelIndices.reserve(models.size() * 2);
    // Keep the best member of each coarse operator-count/variable family
    // before filling remaining slots by training loss. This prevents a set of
    // syntactic variants of one equation family from occupying every slot.
    auto familyKey = [](const Model& model) {
        std::vector<std::size_t> counts(64);
        std::uint64_t variables = 0;
        for (const auto& node : model.expression.nodes()) {
            const auto kind = static_cast<unsigned>(node.kind());
            if (kind < counts.size())
                ++counts[kind];
            if (node.kind() == ExpressionKind::Variable && node.variableIndex() < 64)
                variables |= std::uint64_t{1} << node.variableIndex();
        }
        std::string family = std::to_string(variables) + ':';
        for (std::size_t i = 0; i < counts.size(); ++i)
            if (counts[i])
                family += std::to_string(i) + '=' + std::to_string(counts[i]) + ',';
        family += ':' + std::to_string(model.expression.depth());
        return family;
    };
    for (std::size_t i = 0; i < models.size(); ++i) {
        const auto& model = models[i];
        if (equationFamilies.insert(familyKey(model)).second)
            orderedModelIndices.push_back(i);
    }
    for (std::size_t i = 0; i < models.size(); ++i)
        orderedModelIndices.push_back(i);
    std::vector<std::size_t> selectedModelIndices;
    selectedModelIndices.reserve(std::min(maximumExpressions, orderedModelIndices.size()));
    for (const auto index : orderedModelIndices) {
        const auto& model = models[index];
        if (!expressionAllowedBy(model.expression, sourceGrammar, limits))
            continue;
        const auto text = model.expression.toString();
        if (equations.insert(text).second) {
            stats.selectedEquations.push_back(text);
            selectedModelIndices.push_back(index);
            ++stats.constructionCandidates;
            if (selectedModelIndices.size() >= maximumExpressions)
                break;
        }
    }
    for (const auto index : selectedModelIndices)
        built.batch.expressions.push_back(std::move(models[index].expression));
    stats.uniqueFinalEquations = built.batch.expressions.size();
    built.batch.workUnits = accountedWork();
    stats.initializerWorkUnits = built.batch.workUnits;
    if (deadline) {
        built.batch.status = "partial_cpu_limit";
        built.batch.detail = "joint constructor reached initializer CPU limit";
    }
    return built;
}
} // namespace genetik_constructive_detail

inline InitialExpressionProvider
constructiveInitialExpressionProvider(ExpressionGrammar grammar,
                                      ConstructiveInitializerConfig config = {}) {
    if (!config.maximumFeatureNodes || config.maximumFeatureNodes > 6 ||
        !config.maximumFeaturePool || !config.retainedProducts || !config.beamWidth ||
        !std::isfinite(config.randomPairFraction) || config.randomPairFraction <= 0.0 ||
        config.randomPairFraction > 1.0 || config.beamWidth > 64 || !config.maximumWorkUnits ||
        !config.maximumFeatureBytes || !config.maximumPairCandidates ||
        !config.maximumEnumeratedFeatures)
        throw std::invalid_argument("invalid constructive initializer configuration");
    return [grammar = std::move(grammar), config = std::move(config)](
               const RegressionProblem& problem, std::size_t maximumExpressions,
               std::uint64_t availableWorkUnits) {
        if (maximumExpressions == 0 || availableWorkUnits == 0)
            return InitialExpressionBatch{{}, 0, "resource_limit", "no initializer allowance"};
        auto effective = config;
        effective.maximumWorkUnits = std::min(effective.maximumWorkUnits, availableWorkUnits);
        auto built = genetik_constructive_detail::buildJointCandidates(
            problem, grammar, effective.seed, maximumExpressions, effective, 0.0);
        return std::move(built.batch);
    };
}
