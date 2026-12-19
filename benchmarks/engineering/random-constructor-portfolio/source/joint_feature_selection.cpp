#include <SymbolicRegression.hpp>
#include <RationalFunctionRegression.hpp>

#include <algorithm>
#include <array>
#include <bit>
#include <chrono>
#include <cmath>
#include <ctime>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <map>
#include <numeric>
#include <queue>
#include <set>
#include <sstream>
#include <sys/resource.h>

namespace {
using Clock = std::chrono::steady_clock;
constexpr std::size_t kFeatureNodes = 6;
constexpr std::size_t kFeatureDepth = 4;
constexpr std::size_t kDiverseFeatures = 48;
constexpr std::size_t kBehaviorRows = 8;
constexpr std::uint64_t kInitializerWorkLimit = 100'000'000;
constexpr std::size_t kInitializerMemoryLimit = 64 * 1024 * 1024;
constexpr std::uint64_t kFinalReserve = 1200;

double target(int w, double x, double z) {
    switch (w) {
    case 0:
        return 1.5 * x - .75;
    case 1:
        return .5 * x * x + 1.25 * z - .5;
    case 2:
        return (1.7 * x + .7) * (x - 1.2);
    case 3:
        return std::sin(1.2 * x) + .3;
    case 4:
        return std::sin(x * z) + .4 * x - .2 * z;
    case 5:
        return std::cos(x + .6 * z) * std::sin(z - x) + .2;
    case 6:
        return x / (1. + z * z) + .3 * z;
    case 7:
        return std::exp(-.4 * x) * std::cos(z) + .1 * x;
    case 9:
        return std::sin(.7 * x) * std::exp(.2 * z) + .15;
    case 10:
        return (x + .4) / (1. + .6 * z * z) + .2;
    default:
        return std::log(x + 2.) + .4 * std::sqrt(z * z + .25);
    }
}

ExpressionGrammar grammar(int w) {
    ExpressionGrammar g;
    g.initialMaxDepth = 4;
    if (w == 3)
        g.operators = {ExpressionKind::Add, ExpressionKind::Subtract, ExpressionKind::Multiply,
                       ExpressionKind::Sin, ExpressionKind::Cos};
    if (w == 4 || w == 5) {
        g.operators = {ExpressionKind::Add, ExpressionKind::Subtract, ExpressionKind::Multiply,
                       ExpressionKind::Sin, ExpressionKind::Cos};
        g.initialMaxDepth = 5;
        g.mutationMaxDepth = 4;
    }
    if (w == 6)
        g.operators = {ExpressionKind::Add, ExpressionKind::Multiply, ExpressionKind::Divide};
    if (w == 7)
        g.operators = {ExpressionKind::Add, ExpressionKind::Subtract, ExpressionKind::Multiply,
                       ExpressionKind::Exp, ExpressionKind::Cos};
    if (w == 8)
        g.operators = {ExpressionKind::Add, ExpressionKind::Multiply, ExpressionKind::Log,
                       ExpressionKind::Sqrt};
    if (w == 9)
        g.operators = {ExpressionKind::Add, ExpressionKind::Multiply, ExpressionKind::Sin,
                       ExpressionKind::Exp};
    if (w == 10)
        g.operators = {ExpressionKind::Add, ExpressionKind::Multiply, ExpressionKind::Divide};
    return g;
}

std::size_t expressionDepth(const Expression& e) {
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

std::string structureKey(const Expression& e) {
    std::string key;
    for (const auto& n : e.nodes()) {
        key += std::to_string(static_cast<unsigned>(n.kind())) + ':';
        if (n.kind() == ExpressionKind::Variable)
            key += "v" + std::to_string(n.variableIndex());
        else if (n.kind() == ExpressionKind::Constant)
            key += "c"; // constant value is a fitted parameter, not structure
        else if (expressionPowerMetadata(n.kind()))
            key += "p" + std::to_string(n.exponent());
        else if (isCustomScalarOperator(n.kind()))
            key += n.customOperator().id;
        key += ';';
    }
    return key;
}

std::vector<std::size_t> nodesBySize(const ExpressionGrammar& g, std::size_t dimensions,
                                     std::size_t maximumNodes, std::size_t maximumDepth) {
    // Counts ordered postfix syntax trees. A single fitted constant placeholder
    // is counted separately from the five concrete terminals in the baseline.
    std::vector<std::vector<std::uint64_t>> count(maximumNodes + 1,
                                                  std::vector<std::uint64_t>(maximumDepth + 1));
    for (std::size_t d = 1; d <= maximumDepth; ++d)
        count[1][d] = dimensions + 1;
    std::size_t unary = 0, binary = 0;
    for (auto op : g.operators) {
        unary += expressionArity(op) == 1;
        binary += expressionArity(op) == 2;
    }
    for (std::size_t n = 2; n <= maximumNodes; ++n)
        for (std::size_t d = 2; d <= maximumDepth; ++d) {
            count[n][d] = unary * count[n - 1][d - 1];
            for (std::size_t left = 1; left + 1 < n; ++left)
                count[n][d] += binary * count[left][d - 1] * count[n - 1 - left][d - 1];
        }
    std::vector<std::size_t> result;
    for (std::size_t n = 1; n <= maximumNodes; ++n)
        result.push_back(static_cast<std::size_t>(count[n][maximumDepth]));
    return result;
}

class FeatureFactory {
public:
    FeatureFactory(std::size_t dimensions, ExpressionLimits limits,
                   const ExpressionGrammar& grammar)
        : dimensions_(dimensions), limits_(limits), grammar_(grammar),
          terminalConstant_(grammar.constants.empty() ? 0.0 : 1.0) {
        if (std::find(grammar.constants.begin(), grammar.constants.end(), terminalConstant_) ==
            grammar.constants.end())
            throw std::invalid_argument("enumeration requires grammar constant 1.0");
    }

    std::vector<Expression> enumerate(std::size_t maximumNodes, std::size_t maximumDepth) {
        std::vector<Expression> all;
        std::set<std::string> seen;
        for (std::size_t n = 1; n <= maximumNodes; ++n) {
            const auto& level = exact(n, maximumDepth);
            for (const auto& e : level)
                if (seen.insert(structureKey(e)).second)
                    all.push_back(e);
        }
        return all;
    }

private:
    using Key = std::pair<std::size_t, std::size_t>;
    std::map<Key, std::vector<Expression>> memo_;
    std::size_t dimensions_;
    ExpressionLimits limits_;
    const ExpressionGrammar& grammar_;
    double terminalConstant_;

    const std::vector<Expression>& exact(std::size_t nodes, std::size_t depth) {
        const Key key{nodes, depth};
        if (auto it = memo_.find(key); it != memo_.end())
            return it->second;
        std::vector<Expression> result;
        if (!nodes || !depth)
            return memo_.emplace(key, std::move(result)).first->second;
        if (nodes == 1) {
            for (std::size_t i = 0; i < dimensions_; ++i)
                result.push_back(Expression::variable(i, dimensions_, limits_));
            result.push_back(Expression::constant(terminalConstant_, dimensions_, limits_));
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

struct Workload {
    std::shared_ptr<const RegressionProblem> training, testing;
    ExpressionGrammar grammar;
};
Workload makeWorkload(int w) {
    const std::size_t n = w == 0 ? 32 : 96;
    std::vector<RegressionRow> rows, test;
    const bool two = w == 1 || w >= 4;
    for (std::size_t i = 0; i < n; ++i) {
        const double x = -1.5 + 3. * i / (n - 1);
        const double z = -1. + 2. * ((i * 37) % n) / (n - 1);
        rows.push_back({two ? std::vector<double>{x, z} : std::vector<double>{x}, target(w, x, z)});
    }
    for (std::size_t i = 0; i < 41; ++i) {
        const double x = -1.47 + 2.94 * (i + .37) / 41.;
        const double z = -.93 + 1.86 * ((i * 19 + 7) % 41) / 40.;
        test.push_back({two ? std::vector<double>{x, z} : std::vector<double>{x}, target(w, x, z)});
    }
    ExpressionLimits limits{31, 6, 2};
    return {RegressionProblem::create(rows, limits), RegressionProblem::create(test, limits),
            grammar(w)};
}

struct Feature {
    Expression expression;
    std::string key;
    std::vector<double> values;
    bool valid = true;
    std::optional<std::pair<Expression, Expression>> productFactors;
};
struct BuilderStats {
    std::array<std::uint64_t, kFeatureNodes + 1> generatedByNodes{}, evaluatedByNodes{},
        validByNodes{}, invalidByNodes{};
    std::array<std::uint64_t, kFeatureDepth + 1> generatedByDepths{};
    std::uint64_t generated = 0, evaluated = 0, valid = 0, invalid = 0;
    std::uint64_t featureRows = 0, expressionOperations = 0, screeningOperations = 0;
    std::uint64_t compositionAttempts = 0, compositionCandidates = 0, compositionRejected = 0,
                  constructionCandidates = 0, uniquePairScores = 0, reusedPairScores = 0;
    std::uint64_t usefulFeatures = 0;
    std::uint64_t initializerWorkUnits = 0;
    std::uint64_t diversityComparisons = 0, duplicateTemplates = 0, duplicateStructures = 0;
    std::size_t peakFeatureBytes = 0, estimatedWorkspaceBytes = 0, uniqueFinalEquations = 0;
    double generationCpu = 0, featureCpu = 0, constructionCpu = 0;
    double diversityCpu = 0, compositionCpu = 0, screeningCpu = 0;
    std::vector<std::string> selectedEquations;
    std::vector<std::string> selectedFeatureExpressions, selectedProductExpressions;
};

double processCpu() {
    return static_cast<double>(std::clock()) / CLOCKS_PER_SEC;
}
double scoreOrInfinity(const Fitness& fitness) {
    return fitness.state() == FitnessState::Valid ? fitness.score()
                                                  : std::numeric_limits<double>::infinity();
}
std::size_t peakRssBytes() {
    rusage usage{};
    if (getrusage(RUSAGE_SELF, &usage) != 0)
        return 0;
#if defined(__APPLE__)
    return static_cast<std::size_t>(usage.ru_maxrss);
#else
    return static_cast<std::size_t>(usage.ru_maxrss) * 1024;
#endif
}
std::uint64_t rngDigest(const std::mt19937& engine) {
    std::ostringstream stream;
    stream << engine;
    std::uint64_t hash = 1469598103934665603ULL;
    for (const unsigned char byte : stream.str()) {
        hash ^= byte;
        hash *= 1099511628211ULL;
    }
    return hash;
}

std::vector<Feature> evaluateFeatures(const std::vector<Expression>& expressions,
                                      const RegressionProblem& problem, BuilderStats& stats,
                                      double cpuLimit, bool& deadlineHit) {
    const auto& rows = problem.trainingRows();
    std::vector<Feature> features;
    features.reserve(expressions.size());
    const double startCpu = processCpu();
    for (const auto& expression : expressions) {
        if (cpuLimit > 0 && processCpu() - startCpu >= cpuLimit) {
            deadlineHit = true;
            break;
        }
        Feature f{expression, structureKey(expression), {}, true};
        f.values.reserve(rows.size());
        ++stats.evaluated;
        if (expression.nodeCount() < stats.evaluatedByNodes.size())
            ++stats.evaluatedByNodes[expression.nodeCount()];
        for (const auto& row : rows) {
            const auto v = expression.evaluate(row.inputs);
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
            if (expression.nodeCount() < stats.validByNodes.size())
                ++stats.validByNodes[expression.nodeCount()];
            features.push_back(std::move(f));
        } else {
            ++stats.invalid;
            if (expression.nodeCount() < stats.invalidByNodes.size())
                ++stats.invalidByNodes[expression.nodeCount()];
        }
    }
    return features;
}

std::vector<std::size_t> behaviorallyDiverse(const std::vector<Feature>& features, std::size_t rows,
                                             std::uint64_t& comparisons,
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
             features[usable[i]].key < features[usable[first]].key))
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
                                           features[usable[i]].key < features[usable[best]].key)) {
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

void addComposedFeatures(std::vector<Feature>& features, const std::vector<std::size_t>& diverse,
                         std::size_t rows, ExpressionLimits limits, BuilderStats& stats,
                         double cpuLimit, double startCpu, bool& deadlineHit) {
    std::set<std::string> seen;
    for (const auto& f : features)
        seen.insert(f.key);
    for (std::size_t i = 0; i < diverse.size(); ++i)
        for (std::size_t j = i + 1; j < diverse.size(); ++j) {
            ++stats.compositionAttempts;
            if (cpuLimit > 0 && processCpu() - startCpu >= cpuLimit) {
                deadlineHit = true;
                return;
            }
            const auto& a = features[diverse[i]];
            const auto& b = features[diverse[j]];
            try {
                auto expression = Expression::binary(ExpressionKind::Multiply, a.expression,
                                                     b.expression, limits);
                if (expression.nodeCount() > 31 || expressionDepth(expression) > 6) {
                    ++stats.compositionRejected;
                    continue;
                }
                auto key = structureKey(expression);
                if (!seen.insert(key).second) {
                    ++stats.duplicateStructures;
                    ++stats.compositionRejected;
                    continue;
                }
                Feature f{std::move(expression), std::move(key), {}, true};
                f.values.reserve(rows);
                for (std::size_t r = 0; r < rows; ++r) {
                    volatile double value = a.values[r] * b.values[r];
                    if (!std::isfinite(value)) {
                        f.valid = false;
                        break;
                    }
                    f.values.push_back(static_cast<double>(value));
                    ++stats.featureRows;
                    ++stats.expressionOperations;
                }
                ++stats.compositionCandidates;
                if (f.valid)
                    features.push_back(std::move(f));
                else
                    ++stats.invalid;
            } catch (const std::length_error&) {
                ++stats.invalid;
                ++stats.compositionRejected;
            }
        }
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

std::vector<Expression> scaledFeatureVariants(const Feature& feature, double coefficient,
                                              const RegressionProblem& problem) {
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
            const auto& [left, right] = *feature.productFactors;
            for (const auto* target : {&left, &right}) {
                auto scaled =
                    Expression::binary(ExpressionKind::Multiply, scale, *target, problem.limits());
                auto other = target == &left ? right : left;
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

bool betterModel(const Model& a, const Model& b) {
    if (a.screenedMse != b.screenedMse)
        return a.screenedMse < b.screenedMse;
    if (a.expression.nodeCount() != b.expression.nodeCount())
        return a.expression.nodeCount() < b.expression.nodeCount();
    if (a.expression.depth() != b.expression.depth())
        return a.expression.depth() < b.expression.depth();
    return a.expression.toString() < b.expression.toString();
}

std::optional<Model> fitBeamState(const BeamState& state, const std::vector<Feature>& features,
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
        if (!std::isfinite(coefficient) || std::abs(coefficient) > 2.0)
            return {};
    try {
        std::vector<std::vector<Expression>> termOptions;
        for (std::size_t i = 0; i < state.selected.size(); ++i) {
            const auto coefficient = beta[i + 1];
            if (coefficient == 0.0)
                continue;
            termOptions.push_back(
                scaledFeatureVariants(features[state.selected[i]], coefficient, problem));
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

std::vector<Model> constructBeamModels(const std::vector<Feature>& features,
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
    // Center each feature once. This contiguous cache avoids a temporary vector
    // allocation for every feature/beam expansion and stays well below the
    // initializer's 64 MiB retained-workspace bound on the reference workloads.
    std::vector<double> centered(features.size() * n);
    std::vector<double> featureNorm2(features.size());
    for (std::size_t k = 0; k < features.size(); ++k) {
        if (!features[k].valid || features[k].values.size() != n)
            continue;
        double fm = 0;
        for (double x : features[k].values)
            fm += x;
        fm /= n;
        auto* row = centered.data() + k * n;
        for (std::size_t r = 0; r < n; ++r) {
            row[r] = features[k].values[r] - fm;
            featureNorm2[k] += row[r] * row[r];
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
            const auto* u = centered.data() + a * n;
            const auto* v = centered.data() + b * n;
            double uv = 0, uy = 0, vy = 0, meanA = 0, meanB = 0;
            for (std::size_t r = 0; r < n; ++r) {
                uv += u[r] * v[r];
                uy += u[r] * root.residual[r];
                vy += v[r] * root.residual[r];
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
                std::abs(ba) > 2 || std::abs(bb) > 2 || std::abs(intercept) > 2)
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
        const auto* u = centered.data() + candidate.a * n;
        const auto* v = centered.data() + candidate.b * n;
        std::vector<double> q1(u, u + n), q2(v, v + n);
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
                const auto* featureVector = centered.data() + k * n;
                double norm2 = featureNorm2[k], dot = 0;
                for (std::size_t r = 0; r < n; ++r)
                    dot += featureVector[r] * state.residual[r];
                for (const auto& q : state.q) {
                    double projection = 0;
                    for (std::size_t r = 0; r < n; ++r)
                        projection += featureVector[r] * q[r];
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
                scored.q.assign(centered.begin() + scored.index * n,
                                centered.begin() + (scored.index + 1) * n);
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
                ak.push_back(features[i].key);
            for (auto i : b.selected)
                bk.push_back(features[i].key);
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
        if (std::getenv("GENETIK_TRACE_FEATURES"))
            for (const auto& state : beam) {
                std::cerr << "BEAMTRACE\t" << depth << '\t' << std::setprecision(17) << state.mse;
                for (auto index : state.selected)
                    std::cerr << '\t' << features[index].expression.toString();
                std::cerr << '\n';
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

std::optional<Model> constructModel(const std::vector<Feature>& features,
                                    const RegressionProblem& problem, std::uint64_t& screeningWork,
                                    std::size_t maximumTerms) {
    const auto& rows = problem.trainingRows();
    const std::size_t n = rows.size();
    if (n < 2)
        return {};
    long double yMean = 0;
    for (const auto& row : rows)
        yMean += row.target;
    yMean /= static_cast<long double>(n);
    std::vector<long double> y(n);
    for (std::size_t i = 0; i < n; ++i) {
        y[i] = static_cast<long double>(rows[i].target) - yMean;
    }
    std::vector<std::vector<long double>> q;
    std::vector<std::size_t> selected;
    for (std::size_t step = 0; step < maximumTerms; ++step) {
        long double bestGain = -1;
        std::size_t best = features.size();
        std::vector<long double> bestV;
        long double bestNorm = 0;
        for (std::size_t k = 0; k < features.size(); ++k) {
            if (!features[k].valid ||
                std::find(selected.begin(), selected.end(), k) != selected.end())
                continue;
            std::vector<long double> v(n);
            long double mean = 0;
            for (double x : features[k].values)
                mean += x;
            mean /= static_cast<long double>(n);
            for (std::size_t i = 0; i < n; ++i)
                v[i] = features[k].values[i] - mean;
            for (const auto& basis : q) {
                long double projection = 0;
                for (std::size_t i = 0; i < n; ++i)
                    projection += v[i] * basis[i];
                for (std::size_t i = 0; i < n; ++i)
                    v[i] -= projection * basis[i];
            }
            long double norm2 = 0, dot = 0;
            for (std::size_t i = 0; i < n; ++i) {
                norm2 += v[i] * v[i];
                dot += v[i] * y[i];
            }
            screeningWork += static_cast<std::uint64_t>(n * (q.size() + 1));
            if (!(norm2 > 128 * std::numeric_limits<long double>::epsilon()) ||
                !std::isfinite(static_cast<double>(norm2)))
                continue;
            const long double gain = dot * dot / norm2;
            if (gain > bestGain || (gain == bestGain && best != features.size() &&
                                    features[k].key < features[best].key)) {
                bestGain = gain;
                best = k;
                bestNorm = norm2;
                bestV = std::move(v);
            }
        }
        if (best == features.size() || bestGain <= 0)
            break;
        const auto norm = std::sqrt(bestNorm);
        for (auto& x : bestV)
            x /= norm;
        q.push_back(std::move(bestV));
        selected.push_back(best);
    }
    if (selected.empty())
        return {};
    std::vector<std::vector<double>> design(n, std::vector<double>(selected.size() + 1, 1.0));
    std::vector<double> targetValues(n);
    for (std::size_t row = 0; row < n; ++row)
        targetValues[row] = rows[row].target;
    for (std::size_t column = 0; column < selected.size(); ++column)
        for (std::size_t row = 0; row < n; ++row)
            design[row][column + 1] = features[selected[column]].values[row];
    std::vector<double> beta;
    try {
        beta = genetik_rational_detail::householderLeastSquares(design, targetValues, n,
                                                                selected.size() + 1, 1024 * 1024);
    } catch (const std::invalid_argument&) {
        return {};
    } catch (const std::length_error&) {
        return {};
    }
    double intercept = beta.front();
    std::vector<std::pair<Expression, double>> terms;
    for (std::size_t i = 0; i < selected.size(); ++i) {
        const double coefficient = beta[i + 1];
        if (!std::isfinite(coefficient) || std::abs(coefficient) > 2.0)
            return {};
        if (coefficient == 0.0)
            continue;
        Expression term = features[selected[i]].expression;
        if (coefficient != 1.0) {
            const auto scale =
                Expression::constant(coefficient, problem.dimensions(), problem.limits());
            term = Expression::binary(ExpressionKind::Multiply, scale, term, problem.limits());
        }
        terms.push_back({std::move(term), coefficient});
    }
    const double bias = intercept;
    if (!std::isfinite(bias) || std::abs(bias) > 2.0)
        return {};
    if (bias != 0.0)
        terms.push_back({Expression::constant(bias, problem.dimensions(), problem.limits()), bias});
    if (terms.empty())
        return {};
    // Combine shallow branches first to keep the ordinary depth limit.
    try {
        while (terms.size() > 1) {
            std::stable_sort(terms.begin(), terms.end(), [](const auto& a, const auto& b) {
                if (a.first.depth() != b.first.depth())
                    return a.first.depth() < b.first.depth();
                return a.first.toString() < b.first.toString();
            });
            auto left = std::move(terms[0].first), right = std::move(terms[1].first);
            terms.erase(terms.begin(), terms.begin() + 2);
            terms.push_back(
                {Expression::binary(ExpressionKind::Add, left, right, problem.limits()), 0});
        }
    } catch (const std::length_error&) {
        return {};
    }
    auto expression = terms.front().first;
    if (expression.nodeCount() > problem.limits().maxNodes ||
        expression.depth() > problem.limits().maxDepth)
        return {};
    double mse = problem.measure(expression).loss.score();
    if (!std::isfinite(mse))
        return {};
    return Model{std::move(expression), mse, selected.size()};
}

struct BuiltBatch {
    InitialExpressionBatch batch;
    BuilderStats stats;
};

BuiltBatch buildCandidates(const RegressionProblem& problem, const ExpressionGrammar& sourceGrammar,
                           bool systematic, std::uint64_t seed, std::size_t maximumExpressions,
                           double cpuLimit = 0) {
    BuiltBatch built;
    auto& stats = built.stats;
    const double wholeCpu = processCpu();
    const auto wallStart = Clock::now();
    const auto limits = problem.limits();
    ExpressionLimits featureLimits{static_cast<std::size_t>(kFeatureNodes),
                                   static_cast<std::size_t>(kFeatureDepth), limits.maxAbsConstant,
                                   limits.maxArithmeticOperations};
    auto featureGrammar = sourceGrammar;
    featureGrammar.constants = {1.0};
    featureGrammar.continuousProbability = 0;
    featureGrammar.initialMaxDepth = kFeatureDepth;
    const auto levels =
        nodesBySize(featureGrammar, problem.dimensions(), kFeatureNodes, kFeatureDepth);
    const auto expectedCount = std::accumulate(levels.begin(), levels.end(), std::size_t{0});
    const auto expectedPairs = std::min(kDiverseFeatures, expectedCount) *
                               (std::min(kDiverseFeatures, expectedCount) - 1) / 2;
    const long double estimatedBytes =
        2.0L * expectedCount *
            (sizeof(Expression) + kFeatureNodes * sizeof(ExpressionNode) +
             problem.sampleCount() * sizeof(double)) +
        static_cast<long double>(expectedPairs) * problem.sampleCount() * sizeof(double);
    const long double estimatedWork =
        static_cast<long double>(expectedCount) * problem.sampleCount() * (3 * kFeatureNodes + 12) +
        static_cast<long double>(expectedPairs) * problem.sampleCount() +
        static_cast<long double>(expectedCount) * expectedPairs * kBehaviorRows;
    stats.estimatedWorkspaceBytes = estimatedBytes > std::numeric_limits<std::size_t>::max()
                                        ? std::numeric_limits<std::size_t>::max()
                                        : static_cast<std::size_t>(estimatedBytes);
    if (expectedCount + expectedPairs > 100'000 || estimatedBytes > kInitializerMemoryLimit ||
        estimatedWork > kInitializerWorkLimit) {
        built.batch.status = "initializer_resource_limit";
        built.batch.detail = "preflight feature count, memory or mathematical-work bound";
        return built;
    }
    std::vector<Expression> expressions;
    const double generationStart = processCpu();
    if (systematic) {
        FeatureFactory factory(problem.dimensions(), featureLimits, featureGrammar);
        expressions = factory.enumerate(kFeatureNodes, kFeatureDepth);
    } else {
        const auto count = expectedCount;
        std::mt19937 local(static_cast<std::uint32_t>(seed ^ 0x9e3779b9U));
        expressions.reserve(count);
        for (std::size_t i = 0; i < count; ++i) {
            expressions.push_back(genetik_detail::generateExpression(
                local, kFeatureDepth, problem.dimensions(), featureLimits, featureGrammar));
        }
    }
    stats.generated = expressions.size();
    {
        std::set<std::string> uniqueTemplates;
        for (const auto& expression : expressions) {
            if (expression.nodeCount() < stats.generatedByNodes.size())
                ++stats.generatedByNodes[expression.nodeCount()];
            const auto depth = expressionDepth(expression);
            if (depth < stats.generatedByDepths.size())
                ++stats.generatedByDepths[depth];
            if (!uniqueTemplates.insert(structureKey(expression)).second)
                ++stats.duplicateTemplates;
        }
    }
    stats.generationCpu = processCpu() - generationStart;
    bool deadlineHit = false;
    const double featureStart = processCpu();
    auto features = evaluateFeatures(expressions, problem, stats, cpuLimit, deadlineHit);
    stats.featureCpu = processCpu() - featureStart;
    stats.peakFeatureBytes = features.size() * problem.sampleCount() * sizeof(double);
    if (deadlineHit) {
        built.batch.status = "initializer_cpu_limit";
        built.batch.detail = "feature evaluation stopped at the cooperative CPU deadline";
    }
    const double constructionStart = processCpu();
    const double diversityStart = processCpu();
    const auto diverse =
        behaviorallyDiverse(features, problem.sampleCount(), stats.diversityComparisons);
    stats.diversityCpu = processCpu() - diversityStart;
    const double compositionStart = processCpu();
    addComposedFeatures(features, diverse, problem.sampleCount(), limits, stats, cpuLimit, wholeCpu,
                        deadlineHit);
    stats.compositionCpu = processCpu() - compositionStart;
    stats.peakFeatureBytes =
        std::max(stats.peakFeatureBytes, features.size() * problem.sampleCount() * sizeof(double));
    if (!deadlineHit) {
        const double screeningStart = processCpu();
        std::set<std::string> seenModels;
        for (std::size_t terms = 1; terms <= 3; ++terms) {
            auto model = constructModel(features, problem, stats.screeningOperations, terms);
            if (model && seenModels.insert(structureKey(model->expression)).second) {
                ++stats.constructionCandidates;
                stats.usefulFeatures =
                    std::max<std::uint64_t>(stats.usefulFeatures, model->featureCount);
                stats.selectedEquations.push_back(model->expression.toString());
                built.batch.expressions.push_back(std::move(model->expression));
            }
        }
        stats.screeningCpu = processCpu() - screeningStart;
    }
    stats.constructionCpu = processCpu() - constructionStart;
    stats.uniqueFinalEquations = built.batch.expressions.size();
    built.batch.workUnits = stats.featureRows + stats.expressionOperations +
                            stats.screeningOperations + stats.diversityComparisons +
                            stats.generated + stats.compositionCandidates * problem.sampleCount();
    stats.initializerWorkUnits = built.batch.workUnits;
    if (built.batch.workUnits == 0 && !built.batch.expressions.empty())
        built.batch.workUnits = 1;
    if (built.batch.expressions.size() > maximumExpressions)
        built.batch.expressions.erase(built.batch.expressions.begin() + maximumExpressions,
                                      built.batch.expressions.end());
    if (built.batch.status == "success") {
        built.batch.status = deadlineHit ? "partial_cpu_limit" : "success";
        if (deadlineHit)
            built.batch.detail = "initializer stopped at cooperative CPU deadline";
    }
    if (built.batch.workUnits > kInitializerWorkLimit)
        throw std::runtime_error("feature construction exceeded the declared work cap");
    const double elapsed = std::chrono::duration<double>(Clock::now() - wallStart).count();
    (void)elapsed;
    return built;
}

std::vector<std::size_t> jointFeaturePool(const std::vector<Feature>& features,
                                          const RegressionProblem& problem, std::size_t cap,
                                          bool systematic, std::uint64_t seed) {
    std::vector<std::size_t> valid;
    for (std::size_t i = 0; i < features.size(); ++i)
        if (features[i].valid)
            valid.push_back(i);
    std::set<std::size_t> terminals;
    for (auto i : valid)
        if (features[i].expression.nodeCount() == 1)
            terminals.insert(i);
    if (!systematic) {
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
    const auto& rows = problem.trainingRows();
    long double yMean = 0;
    for (const auto& row : rows)
        yMean += row.target;
    yMean /= rows.size();
    std::vector<long double> yc(rows.size());
    for (std::size_t r = 0; r < rows.size(); ++r)
        yc[r] = rows[r].target - yMean;
    auto score = [&](std::size_t i) {
        long double fm = 0;
        for (double v : features[i].values)
            fm += v;
        fm /= rows.size();
        long double ff = 0, fy = 0;
        for (std::size_t r = 0; r < rows.size(); ++r) {
            const long double f = features[i].values[r] - fm;
            ff += f * f;
            fy += f * yc[r];
        }
        return ff > 0 ? fy * fy / ff : 0.0L;
    };
    std::vector<std::pair<long double, std::size_t>> ranked;
    ranked.reserve(valid.size());
    for (auto i : valid)
        ranked.push_back({score(i), i});
    std::stable_sort(ranked.begin(), ranked.end(), [&](const auto& a, const auto& b) {
        if (a.first != b.first)
            return a.first > b.first;
        return features[a.second].key < features[b.second].key;
    });
    std::set<std::size_t> retained;
    retained.insert(terminals.begin(), terminals.end());
    const std::size_t predictiveSlots = std::min<std::size_t>(cap / 4, ranked.size());
    for (std::size_t i = 0; i < predictiveSlots; ++i)
        retained.insert(ranked[i].second);
    std::uint64_t comparisons = 0;
    const auto diverse = behaviorallyDiverse(features, rows.size(), comparisons, cap);
    for (auto index : diverse) {
        if (retained.size() >= cap)
            break;
        retained.insert(index);
    }
    if (retained.size() < cap)
        for (const auto& item : ranked) {
            retained.insert(item.second);
            if (retained.size() >= cap)
                break;
        }
    std::vector<std::size_t> result(retained.begin(), retained.end());
    std::sort(result.begin(), result.end());
    return result;
}

BuiltBatch buildJointCandidates(const RegressionProblem& problem,
                                const ExpressionGrammar& sourceGrammar, bool systematic,
                                std::uint64_t seed, std::size_t maximumExpressions,
                                std::size_t beamWidth, double cpuLimit = 0) {
    const auto envSize = [](const char* name, std::size_t fallback) {
        const char* text = std::getenv(name);
        return text ? static_cast<std::size_t>(std::stoull(text)) : fallback;
    };
    const auto envFraction = [](const char* name, double fallback) {
        const char* text = std::getenv(name);
        return text ? std::stod(text) : fallback;
    };
    const std::size_t featurePoolLimit = envSize("GENETIK_CONSTRUCTOR_FEATURE_POOL", 320);
    const std::size_t productRetain = envSize("GENETIK_CONSTRUCTOR_PRODUCT_RETAIN", 96);
    const std::size_t featureNodeLimit =
        envSize("GENETIK_CONSTRUCTOR_FEATURE_NODES", kFeatureNodes);
    const double pairFraction = envFraction("GENETIK_RANDOM_PAIR_FRACTION", 1.0);
    if (featurePoolLimit == 0 || productRetain == 0 || featureNodeLimit == 0 ||
        featureNodeLimit > kFeatureNodes || !(pairFraction > 0.0 && pairFraction <= 1.0))
        throw std::invalid_argument("invalid experimental constructor resource setting");
    BuiltBatch built;
    auto& stats = built.stats;
    const double wholeCpu = processCpu();
    const auto limits = problem.limits();
    ExpressionLimits featureLimits{featureNodeLimit, kFeatureDepth, limits.maxAbsConstant,
                                   limits.maxArithmeticOperations};
    auto featureGrammar = sourceGrammar;
    featureGrammar.constants = {1.0};
    featureGrammar.continuousProbability = 0;
    featureGrammar.initialMaxDepth = kFeatureDepth;
    const auto startGen = processCpu();
    FeatureFactory factory(problem.dimensions(), featureLimits, featureGrammar);
    auto expressions = factory.enumerate(featureNodeLimit, kFeatureDepth);
    stats.generated = expressions.size();
    for (const auto& e : expressions)
        if (e.nodeCount() < stats.generatedByNodes.size())
            ++stats.generatedByNodes[e.nodeCount()];
    stats.generationCpu = processCpu() - startGen;
    bool deadline = false;
    const double startEval = processCpu();
    auto features = evaluateFeatures(expressions, problem, stats, cpuLimit, deadline);
    stats.featureCpu = processCpu() - startEval;
    const std::size_t inputPool = std::min(featurePoolLimit, features.size());
    auto pool = jointFeaturePool(features, problem, inputPool, systematic, seed);
    for (auto index : pool)
        stats.selectedFeatureExpressions.push_back(features[index].expression.toString());
    const auto& rows = problem.trainingRows();
    const std::size_t n = rows.size();
    double ymean = 0;
    for (const auto& row : rows)
        ymean += row.target;
    ymean /= n;
    struct PairScore {
        double gain;
        std::size_t a, b;
    };
    std::vector<std::pair<std::size_t, std::size_t>> pairs;
    if (systematic) {
        // Jointly screen unary-composition families before feature-pool
        // pruning. This bounded family cross-product retains weak standalone
        // factors such as low-correlation sine/cosine templates.
        std::map<ExpressionKind, std::vector<std::size_t>> unaryFamilies;
        for (std::size_t i = 0; i < features.size(); ++i) {
            const auto root = features[i].expression.nodes().back().kind();
            if (expressionArity(root) == 1)
                unaryFamilies[root].push_back(i);
        }
        for (auto first = unaryFamilies.begin(); first != unaryFamilies.end(); ++first)
            for (auto second = std::next(first); second != unaryFamilies.end(); ++second)
                for (auto a : first->second)
                    for (auto b : second->second) {
                        if (features[a].expression.nodeCount() +
                                    features[b].expression.nodeCount() + 1 <=
                                limits.maxNodes &&
                            std::max(features[a].expression.depth(),
                                     features[b].expression.depth()) +
                                    1 <=
                                limits.maxDepth)
                            pairs.emplace_back(std::min(a, b), std::max(a, b));
                    }
        for (std::size_t i = 0; i < pool.size(); ++i)
            for (std::size_t j = i + 1; j < pool.size(); ++j)
                pairs.emplace_back(std::min(pool[i], pool[j]), std::max(pool[i], pool[j]));
        std::sort(pairs.begin(), pairs.end());
        pairs.erase(std::unique(pairs.begin(), pairs.end()), pairs.end());
    } else {
        std::map<ExpressionKind, std::vector<std::size_t>> unaryFamilies;
        for (std::size_t i = 0; i < features.size(); ++i) {
            const auto root = features[i].expression.nodes().back().kind();
            if (expressionArity(root) == 1)
                unaryFamilies[root].push_back(i);
        }
        for (auto first = unaryFamilies.begin(); first != unaryFamilies.end(); ++first)
            for (auto second = std::next(first); second != unaryFamilies.end(); ++second)
                for (auto a : first->second)
                    for (auto b : second->second)
                        if (features[a].expression.nodeCount() +
                                    features[b].expression.nodeCount() + 1 <=
                                limits.maxNodes &&
                            std::max(features[a].expression.depth(),
                                     features[b].expression.depth()) +
                                    1 <=
                                limits.maxDepth)
                            pairs.emplace_back(std::min(a, b), std::max(a, b));
        for (std::size_t i = 0; i < pool.size(); ++i)
            for (std::size_t j = i + 1; j < pool.size(); ++j)
                pairs.emplace_back(std::min(pool[i], pool[j]), std::max(pool[i], pool[j]));
        std::sort(pairs.begin(), pairs.end());
        pairs.erase(std::unique(pairs.begin(), pairs.end()), pairs.end());
        const std::size_t targetPairs = std::max<std::size_t>(
            1, static_cast<std::size_t>(std::floor(pairs.size() * pairFraction)));
        pairs.clear();
        std::mt19937 engine(static_cast<std::uint32_t>(seed ^ 0x85ebca6bU));
        std::uniform_int_distribution<std::size_t> pick(0,
                                                        features.empty() ? 0 : features.size() - 1);
        pairs.reserve(targetPairs);
        while (pairs.size() < targetPairs) {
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
    if (!systematic)
        std::sort(pairs.begin(), pairs.end());
    for (std::size_t pairBegin = 0; pairBegin < pairs.size();) {
        std::size_t pairEnd = pairBegin + 1;
        while (pairEnd < pairs.size() && pairs[pairEnd] == pairs[pairBegin])
            ++pairEnd;
        const auto multiplicity = pairEnd - pairBegin;
        const auto [a, b] = pairs[pairBegin];
        ++stats.uniquePairScores;
        stats.reusedPairScores += multiplicity - 1;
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
            stats.featureRows += n * multiplicity;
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
    std::set<std::string> seen;
    for (const auto& feature : features)
        seen.insert(feature.key);
    std::vector<Feature> joint = features;
    std::vector<PairScore> selectedPairs;
    while (!topPairs.empty()) {
        selectedPairs.push_back(topPairs.top());
        topPairs.pop();
    }
    std::sort(selectedPairs.begin(), selectedPairs.end(),
              [&](const auto& a, const auto& b) { return pairHigher(a, b); });
    for (auto& pair : selectedPairs) {
        try {
            auto expression =
                Expression::binary(ExpressionKind::Multiply, features[pair.a].expression,
                                   features[pair.b].expression, limits);
            const auto key = structureKey(expression);
            if (!seen.insert(key).second) {
                ++stats.duplicateStructures;
                continue;
            }
            std::vector<double> values;
            values.reserve(n);
            for (std::size_t r = 0; r < n; ++r) {
                volatile double value = features[pair.a].values[r] * features[pair.b].values[r];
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
            Feature f{std::move(expression), key, std::move(values), true};
            stats.selectedProductExpressions.push_back(f.expression.toString());
            f.productFactors =
                std::make_pair(features[pair.a].expression, features[pair.b].expression);
            joint.push_back(std::move(f));
            ++stats.compositionCandidates;
        } catch (const std::length_error&) {
            ++stats.compositionRejected;
        }
    }
    const double constructStart = processCpu();
    auto jointPool = pool;
    for (std::size_t i = features.size(); i < joint.size(); ++i)
        jointPool.push_back(i);
    auto models =
        constructBeamModels(joint, problem, stats.screeningOperations, beamWidth, jointPool);
    stats.screeningCpu = processCpu() - constructStart;
    stats.constructionCpu =
        stats.generationCpu + stats.featureCpu + stats.compositionCpu + stats.screeningCpu;
    if (std::getenv("GENETIK_TRACE_FEATURES"))
        for (const auto& model : models)
            std::cerr << "MODELTRACE\t" << std::setprecision(17) << model.screenedMse << '\t'
                      << model.featureCount << '\t' << model.expression.nodeCount() << '\t'
                      << model.expression.depth() << '\t' << model.expression.toString() << '\n';
    std::set<std::string> equations;
    std::set<std::string> equationFamilies;
    std::vector<Model> orderedModels;
    orderedModels.reserve(models.size());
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
    for (const auto& model : models)
        if (equationFamilies.insert(familyKey(model)).second)
            orderedModels.push_back(model);
    for (const auto& model : models)
        orderedModels.push_back(model);
    for (auto& model : orderedModels) {
        const auto text = model.expression.toString();
        if (equations.insert(text).second) {
            stats.selectedEquations.push_back(text);
            built.batch.expressions.push_back(std::move(model.expression));
            ++stats.constructionCandidates;
            if (built.batch.expressions.size() >= maximumExpressions)
                break;
        }
    }
    stats.uniqueFinalEquations = built.batch.expressions.size();
    stats.peakFeatureBytes = (features.size() + productRetain) * n * sizeof(double);
    built.batch.workUnits = stats.featureRows + stats.screeningOperations + stats.generated;
    stats.initializerWorkUnits = built.batch.workUnits;
    if (deadline) {
        built.batch.status = "partial_cpu_limit";
        built.batch.detail = "joint constructor reached initializer CPU limit";
    }
    if (built.batch.workUnits > kInitializerWorkLimit)
        throw std::runtime_error("joint feature construction exceeded the declared work cap");
    return built;
}

ConstantFitConfig evolutionaryFit() {
    ConstantFitConfig f;
    f.maxSweeps = 4;
    f.maxProposals = 64;
    f.maxLossAttempts = 64;
    f.lower = -2;
    f.upper = 2;
    return f;
}
SymbolicRegressionConfig baseConfig(const Workload& workload, bool finalRefinement) {
    SymbolicRegressionConfig c;
    c.population = 48;
    c.elites = 2;
    c.maxGenerationAttempts = 30;
    c.maxEvaluations = 1488;
    c.maxTrainingLossAttempts = 12000;
    c.grammar = workload.grammar;
    c.fitting = evolutionaryFit();
    if (finalRefinement) {
        SymbolicFinalRefinementConfig rf;
        rf.maxLossAttempts = kFinalReserve;
        rf.fitting.emplace();
        rf.fitting->lower = -2;
        rf.fitting->upper = 2;
        rf.fitting->initialStep = .5;
        rf.fitting->minimumStep = 1e-10;
        rf.fitting->maxSweeps = 128;
        rf.fitting->maxProposals = 8192;
        rf.fitting->maxLossAttempts = 400;
        c.finalRefinement = rf;
    }
    return c;
}

void printBuilder(int w, std::uint64_t seed, char arm, const BuilderStats& s, std::size_t rss,
                  std::string_view mode) {
    std::cout << "BUILD\t" << w << '\t' << seed << '\t' << arm << '\t' << mode << '\t'
              << s.generated << '\t' << s.evaluated << '\t' << s.valid << '\t' << s.invalid << '\t'
              << s.featureRows << '\t' << s.expressionOperations << '\t' << s.screeningOperations
              << '\t' << s.diversityComparisons << '\t' << s.duplicateTemplates << '\t'
              << s.compositionAttempts << '\t' << s.compositionCandidates << '\t'
              << s.compositionRejected << '\t' << s.constructionCandidates << '\t'
              << s.uniquePairScores << '\t' << s.reusedPairScores << '\t' << s.usefulFeatures
              << '\t' << s.peakFeatureBytes << '\t' << rss << '\t' << s.generationCpu << '\t'
              << s.featureCpu << '\t' << s.constructionCpu << '\t' << s.diversityCpu << '\t'
              << s.compositionCpu << '\t' << s.screeningCpu << '\t' << s.estimatedWorkspaceBytes
              << '\t' << s.initializerWorkUnits << '\t';
    for (const auto& e : s.selectedEquations)
        std::cout << e << " | ";
    std::cout << "\tGEN_NODE=";
    for (std::size_t n = 1; n < s.generatedByNodes.size(); ++n)
        std::cout << (n == 1 ? "" : ",") << s.generatedByNodes[n];
    std::cout << "\tGEN_DEPTH=";
    for (std::size_t d = 1; d < s.generatedByDepths.size(); ++d)
        std::cout << (d == 1 ? "" : ",") << s.generatedByDepths[d];
    std::cout << "\tEVAL_NODE=";
    for (std::size_t n = 1; n < s.evaluatedByNodes.size(); ++n)
        std::cout << (n == 1 ? "" : ",") << s.evaluatedByNodes[n];
    std::cout << "\tVALID_NODE=";
    for (std::size_t n = 1; n < s.validByNodes.size(); ++n)
        std::cout << (n == 1 ? "" : ",") << s.validByNodes[n];
    std::cout << "\tINVALID_NODE=";
    for (std::size_t n = 1; n < s.invalidByNodes.size(); ++n)
        std::cout << (n == 1 ? "" : ",") << s.invalidByNodes[n];
    std::cout << '\n';
}

} // namespace

#ifndef GENETIK_JOINT_FEATURE_SELECTION_NO_MAIN
int main(int argc, char** argv) {
    if (argc < 4 || argc > 7) {
        std::cerr << "usage: joint WORKLOAD SEED ARM(A|B|C|D) MODE(work|cpu) [CPU_CAP_SECONDS] "
                     "[BEAM_WIDTH]\n";
        return 2;
    }
    const int w = std::stoi(argv[1]);
    const auto seed = std::stoull(argv[2]);
    const char arm = argv[3][0];
    const std::string mode = argv[4];
    const double cpuCap = argc >= 6 ? std::stod(argv[5]) : 0;
    const std::size_t beamWidth = argc >= 7 ? std::stoull(argv[6]) : 4;
    if (w < 0 || w > 10 || arm < 'A' || arm > 'D' || (mode != "work" && mode != "cpu"))
        return 2;
    auto workload = makeWorkload(w);
    auto config = baseConfig(workload, true);
    if (mode == "cpu") {
        // The CPU-capped arm scales work ceilings so the cap, rather than the
        // fixed-work allowance, is the binding search resource.
        config.maxTrainingLossAttempts = 1'000'000;
        config.maxEvaluations = 100'000;
        config.maxGenerationAttempts = 2'000;
    }
    const double cpuStart = processCpu();
    const auto wallStart = Clock::now();
    BuilderStats builderStats;
    std::shared_ptr<TrainingObjective> objective =
        std::make_shared<TrainingObjective>(workload.training, config.maxTrainingLossAttempts);
    double firstRecoveryCpu = -1;
    bool deadlineHit = false;
    std::optional<Expression> initialPopulationBest;
    std::optional<Expression> latestEvolutionBest;
    double latestEvolutionTrainMse = std::numeric_limits<double>::infinity();
    std::uint64_t latestEvolutionGeneration = 0;
    std::set<std::string> exploredStructures;
    double snapshotCpu = 0;
    InitialExpressionProvider provider;
    if (arm != 'A') {
        provider = [&, selectedArm = arm](const RegressionProblem& problem, std::size_t count,
                                          std::uint64_t) {
            BuiltBatch built;
            if (selectedArm == 'B')
                built = buildCandidates(problem, workload.grammar, true, seed, count,
                                        mode == "cpu" ? cpuCap * .30 : 0);
            else
                built = buildJointCandidates(problem, workload.grammar, selectedArm == 'C', seed,
                                             count, beamWidth, mode == "cpu" ? cpuCap * .30 : 0);
            builderStats = built.stats;
            return std::move(built.batch);
        };
        config.initialExpressionSlots = arm == 'B' ? 3 : 8;
        config.maximumInitializerWorkUnits = kInitializerWorkLimit;
    }
    if (mode == "cpu" && cpuCap <= 0)
        return 2;
    config.generationSnapshot = [&](const SymbolicRegressionSnapshot& snapshot) {
        const double callbackStart = processCpu();
        if (snapshot.generation == 0)
            initialPopulationBest = snapshot.best.expression();
        latestEvolutionBest = snapshot.best.expression();
        latestEvolutionTrainMse = snapshot.best.fitness();
        latestEvolutionGeneration = snapshot.generation;
        for (const auto& candidate : snapshot.committedCandidates)
            exploredStructures.insert(structureKey(candidate.expression()));
        if (firstRecoveryCpu < 0 && snapshot.best.fitness() <= 1e-4)
            firstRecoveryCpu = processCpu() - cpuStart;
        if (mode == "cpu" && processCpu() - cpuStart >= cpuCap * .70)
            objective->setPhaseMaximum(objective->work().lossAttempts);
        snapshotCpu += processCpu() - callbackStart;
        return false;
    };
    RandomContext random(static_cast<std::uint32_t>(seed));
    const auto result = symbolicRegression(workload.training, config, random, objective,
                                           provider ? provider : InitialExpressionProvider{});
    const double searchCpu = processCpu() - cpuStart;
    const double searchWall = std::chrono::duration<double>(Clock::now() - wallStart).count();
    const Expression* best = result.best ? &result.best->expression() : nullptr;
    const double trainMse = best && result.best->fitnessState() == FitnessState::Valid
                                ? result.best->fitness()
                                : std::numeric_limits<double>::infinity();
    const double testMse = best ? scoreOrInfinity(workload.testing->measure(*best).loss)
                                : std::numeric_limits<double>::infinity();
    const double initialTestMse =
        initialPopulationBest
            ? scoreOrInfinity(workload.testing->measure(*initialPopulationBest).loss)
            : std::numeric_limits<double>::infinity();
    const double preRefinementTestMse =
        latestEvolutionBest ? scoreOrInfinity(workload.testing->measure(*latestEvolutionBest).loss)
                            : std::numeric_limits<double>::infinity();
    std::uint64_t finalFitLosses = 0;
    for (const auto& attempt : result.finalRefinementWork.attempts)
        finalFitLosses += attempt.lossAttempts;
    std::set<std::string> structures;
    if (!builderStats.selectedEquations.empty())
        for (const auto& e : builderStats.selectedEquations)
            structures.insert(e);
    std::cout << std::setprecision(17) << "RUN\t" << w << '\t' << seed << '\t' << arm << '\t'
              << mode << '\t'
              << result.initialBestMSE.value_or(std::numeric_limits<double>::infinity()) << '\t'
              << trainMse << '\t' << testMse << '\t' << (trainMse <= 1e-4) << '\t'
              << (testMse <= 1e-4) << '\t'
              << result.initialBestMSE.value_or(std::numeric_limits<double>::infinity()) << '\t'
              << result.bestGeneration.value_or(UINT64_MAX) << '\t'
              << (best ? best->nodeCount() : 0) << '\t' << (best ? expressionDepth(*best) : 0)
              << '\t' << result.candidateEvaluations << '\t' << result.attemptedGenerations << '\t'
              << result.publishedGenerations << '\t' << result.trainingWork.lossAttempts << '\t'
              << result.finalRefinementWork.lossAttempts << '\t' << result.unpublishedLossAttempts
              << '\t' << builderStats.generated << '\t' << builderStats.valid << '\t'
              << builderStats.featureRows << '\t' << builderStats.constructionCandidates << '\t'
              << builderStats.usefulFeatures << '\t' << exploredStructures.size() << '\t'
              << (searchCpu > 0 ? exploredStructures.size() / searchCpu : 0) << '\t' << snapshotCpu
              << '\t' << firstRecoveryCpu << '\t' << searchStopName(result.stoppingReason) << '\t'
              << searchCpu << '\t' << searchWall << '\t' << peakRssBytes() << '\t'
              << builderStats.peakFeatureBytes << '\t' << result.initializerWorkUnits << '\t'
              << (best ? best->toString() : "-") << '\t' << rngDigest(random.engine()) << '\t'
              << (initialPopulationBest ? initialPopulationBest->toString() : "-") << '\t'
              << initialTestMse << '\t' << result.trainingWork.fittingInvocations << '\t'
              << result.trainingWork.fittingLossAttempts << '\t'
              << result.finalRefinementWork.fittingStarts << '\t' << finalFitLosses << '\t'
              << latestEvolutionGeneration << '\t' << latestEvolutionTrainMse << '\t'
              << preRefinementTestMse << '\t'
              << (latestEvolutionBest ? latestEvolutionBest->toString() : "-") << '\t'
              << result.finalRefinementWork.cpuSeconds << '\t'
              << result.finalRefinementWork.elapsedSeconds << '\n';
    printBuilder(w, seed, arm, builderStats, peakRssBytes(), mode);
    if (std::getenv("GENETIK_TRACE_FEATURES")) {
        for (const auto& expression : builderStats.selectedFeatureExpressions)
            std::cout << "FEATURETRACE\t" << w << '\t' << seed << '\t' << expression << '\n';
        for (const auto& expression : builderStats.selectedProductExpressions)
            std::cout << "PRODUCTTRACE\t" << w << '\t' << seed << '\t' << expression << '\n';
    }
    return result.trainingWork.lossAttempts > config.maxTrainingLossAttempts ? 4 : 0;
}
#endif
