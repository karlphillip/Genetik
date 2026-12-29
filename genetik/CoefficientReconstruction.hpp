#pragma once
// Optional training-only coefficient proposals for a caller-supplied expression.
// Does not run search or change an incumbent. See docs/COEFFICIENT_RECONSTRUCTION.md.
// Based on the separately qualified prototype at d8ff9e7400e6a340569b5aaf5447e6b0a3cf0224.
#include "Execution.hpp"
#include "ExpressionParsing.hpp"
#include "ExpressionVariation.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <span>
#include <utility>
#include <numeric>
#include <optional>
#include <stdexcept>
#include <typeinfo>
#include <vector>

enum class CoefficientReconstructionPolicy { rational, hundredths, combined };
enum class CoefficientReconstructionSource { original, rational, hundredths };
enum class CoefficientReconstructionReason {
    unchanged,
    improved,
    unsupported,
    invalidConfig,
    invalidIncumbent,
    budget,
    cancelled
};
enum class CoefficientReconstructionVerdict { invalid, residual, admitted };

// All references are borrowed until the synchronous call returns. Never store
// a configuration beyond the lifetimes of its grammar and cancellation context.
struct CoefficientReconstructionConfig {
    static constexpr std::size_t capacity = 8;
    CoefficientReconstructionConfig(CoefficientReconstructionPolicy selection,
                                    const ExpressionGrammar& rules)
        : policy(selection), grammar(rules) {}
    CoefficientReconstructionConfig(CoefficientReconstructionPolicy,
                                    const ExpressionGrammar&&) = delete;

    CoefficientReconstructionPolicy policy;
    const ExpressionGrammar& grammar;
    double maxRelativeResidual = 1e-12;
    std::size_t maxProposals = capacity;
    std::size_t maxEvaluations = 100000;
    // Deterministic algorithmic charges, separate from attempted predictions.
    std::size_t maxWorkUnits = 4'000'000;
    // Admission on modeled payload only. The public parser, Expression, and
    // evaluator use the standard allocator, with no total-byte guarantee.
    std::size_t maxEstimatedScratchBytes = 65536;
    // Stop requests are observed between charged blocks. A native MSE pass
    // can finish all remaining rows (at most 4096) before the next check.
    const ExecutionContext* cancellation = nullptr;
};

struct CoefficientReconstructionCharges {
    std::size_t setup{}, scan{}, generation{}, materialization{}, comparison{}, evaluation{};
    std::size_t total() const noexcept {
        return setup + scan + generation + materialization + comparison + evaluation;
    }
};

struct CoefficientReconstructionWork {
    CoefficientReconstructionCharges units;
    std::size_t estimatedScratchBytes{}, retainedNodeBytes{};
    std::size_t attempts{}, proposals{}, duplicates{}, rejected{}, admitted{};
    std::size_t rows{}, probes{}, lossRows{}, lossCalls{};
    std::size_t evaluations() const noexcept {
        return rows + probes + lossRows;
    }
};

struct CoefficientReconstructionScore {
    CoefficientReconstructionVerdict verdict = CoefficientReconstructionVerdict::invalid;
    double l2{}, relative{}, mse{};
};

struct CoefficientReconstructionTrial {
    CoefficientReconstructionSource source{};
    double radius{};
    std::optional<Expression> expression;
    // A stop after materialization can leave the final trial unscored.
    std::optional<CoefficientReconstructionScore> score;
};

struct CoefficientReconstructionResult {
    CoefficientReconstructionReason reason = CoefficientReconstructionReason::unsupported;
    CoefficientReconstructionSource source = CoefficientReconstructionSource::original;
    CoefficientReconstructionWork work;
    std::optional<CoefficientReconstructionScore> baseline, selected;
    std::array<CoefficientReconstructionTrial, CoefficientReconstructionConfig::capacity> trials{};
    // Index into owned trials. Empty means the caller retains its immutable incumbent.
    std::optional<std::size_t> replacementIndex;

    // Borrows storage in this result. A null pointer means keep the incumbent.
    const Expression* replacementExpression() const& noexcept {
        if (reason != CoefficientReconstructionReason::improved || !replacementIndex ||
            *replacementIndex >= trials.size())
            return nullptr;
        const auto& trial = trials[*replacementIndex];
        return trial.expression ? &*trial.expression : nullptr;
    }
    const Expression* replacementExpression() const&& = delete;
    bool improved() const noexcept {
        return replacementExpression() != nullptr;
    }
};

namespace genetik_coefficient_detail {
using Policy = CoefficientReconstructionPolicy;
using Source = CoefficientReconstructionSource;
using Reason = CoefficientReconstructionReason;
using Verdict = CoefficientReconstructionVerdict;
using Config = CoefficientReconstructionConfig;
using Work = CoefficientReconstructionWork;
using Score = CoefficientReconstructionScore;
using Result = CoefficientReconstructionResult;
using Kind = ExpressionKind;
inline constexpr std::array<double, 4> radii{1e-14, 1e-12, 1e-10, 1e-8};
static_assert(2 * radii.size() == Config::capacity);
inline constexpr std::size_t nodeCap = 31;
struct Scratch {
    genetik_detail::EvaluationWorkspace workspace;
    std::array<std::size_t, nodeCap> starts{};
    std::array<double, 3> lo{}, hi{}, center{}, point{};
};

// Shape checks bound every multiplicand independently of caller budgets.
// Charge before starting an indivisible operation, including failed attempts.
struct Stop {
    Reason reason;
};

inline void poll(const Config& cfg) {
    if (cfg.cancellation && cfg.cancellation->stopRequested())
        throw Stop{Reason::cancelled};
}

inline void charge(const Config& cfg, Work& w, std::size_t& category, std::size_t units,
                   std::size_t evaluations = 0) {
    poll(cfg);
    if (units > cfg.maxWorkUnits - w.units.total() ||
        evaluations > cfg.maxEvaluations - w.evaluations())
        throw Stop{Reason::budget};
    category += units;
}

inline std::size_t rowUnits(const Expression& e) {
    return 1 + e.variableCount() + e.nodeCount();
}

// Fixed scratch, input and proposed token copies, two simultaneously live
// expression payloads, validation stack, a text allowance, and two evaluation
// stacks. Report retained trial payloads separately. See README for exclusions.
inline std::size_t scratchEstimate(std::size_t nodes) {
    return sizeof(Scratch) +
           nodes * (4 * sizeof(ExpressionNode) + 4 * sizeof(std::size_t) + 32 + 2 * sizeof(double));
}

inline bool allowed(Kind k) {
    return k == Kind::Add || k == Kind::Subtract || k == Kind::Multiply || k == Kind::Log ||
           k == Kind::Sqrt || k == Kind::Exp || k == Kind::Cos || k == Kind::Sin;
}

// Values in [-2,2]. Only distances <= 1e-8 can ever snap. Two distinct
// fractions with denominators <=32 are at least 1/992 apart. The rounding
// of halfway cases outside every radius therefore cannot affect a proposal.
inline double snap(double x, Source source, double radius) {
    const unsigned begin = source == Source::rational ? 1 : 100;
    const unsigned end = source == Source::rational ? 32 : 100;
    for (unsigned q = begin; q <= end; ++q) {
        const double y = std::copysign(std::round(std::abs(x) * q) / q, x);
        if (std::abs(y - x) <= radius)
            return y;
    }
    return x;
}

// Each trial starts from the original postfix sequence. Only neutral literal
// offsets are removed. A zero multiplier must never hide an invalid subtree.
inline std::optional<Expression> propose(const std::vector<ExpressionNode>& original,
                                         const RegressionProblem& problem, Source source,
                                         double radius, Scratch& scratch, const Config& cfg,
                                         Work& w) {
    const auto count = original.size();
    // Includes reserve, postfix scan, worst-case shift per token, and
    // denominator tests. All attempts pay, including duplicates.
    const std::size_t denominators = source == Source::rational ? 32 : 1;
    charge(cfg, w, w.units.generation, 1 + count * (1 + count + denominators));
    ++w.attempts;
    std::vector<ExpressionNode> result;
    result.reserve(original.size());
    auto& starts = scratch.starts;
    std::size_t top = 0;
    for (const auto& node : original) {
        const auto kind = node.kind();
        if (kind == Kind::Constant || kind == Kind::Variable) {
            starts[top++] = result.size();
            if (kind == Kind::Constant) {
                const double y = snap(node.constantValue(), source, radius);
                if (std::abs(y) > problem.limits().maxAbsConstant)
                    return {};
                result.push_back(ExpressionNode::constant(y));
            } else {
                result.push_back(node);
            }
            continue;
        }
        if (expressionArity(kind) == 2) {
            const auto right = starts[--top], left = starts[top - 1];
            const auto zero = [&](std::size_t i) {
                return result[i].kind() == Kind::Constant && result[i].constantValue() == 0.;
            };
            if ((kind == Kind::Add || kind == Kind::Subtract) && right + 1 == result.size() &&
                zero(right)) {
                result.pop_back();
                continue;
            }
            if (kind == Kind::Add && left + 1 == right && zero(left)) {
                result.erase(result.begin() + static_cast<std::ptrdiff_t>(left));
                continue;
            }
        }
        result.push_back(node);
    }
    // Bound a typed construction, serialization, reparse, and exact comparison
    // as one group. Supported literal/operator spellings fit 32 bytes per node.
    charge(cfg, w, w.units.materialization, 1 + result.size() * (4 + 2 * 32));
    Expression typed(result, problem.dimensions(), problem.limits());
    auto checked = parseExpression(typed.toString(), problem.dimensions(), {}, problem.limits());
    if (!typed.sameRepresentation(checked))
        throw std::logic_error("literal roundtrip changed value");
    return checked;
}

inline bool probes(const Expression& e, Scratch& s, const Config& cfg, Work& w) {
    const auto n = e.variableCount();
    auto valid = [&](const std::array<double, 3>& point) {
        charge(cfg, w, w.units.evaluation, rowUnits(e), 1);
        ++w.probes;
        const auto y = s.workspace.evaluate(e, std::span<const double>(point.data(), n));
        return y.valid() && std::isfinite(y.value());
    };
    if (!valid(s.center))
        return false;
    for (const double zero : {0., -0.}) {
        auto joint = s.center;
        bool projected = false;
        for (std::size_t j = 0; j < n; ++j) {
            if (s.lo[j] > 0 || s.hi[j] < 0)
                continue;
            s.point = s.center;
            joint[j] = s.point[j] = zero;
            projected = true;
            if (!valid(s.point))
                return false;
        }
        if (projected && !valid(joint))
            return false;
    }
    for (unsigned mask = 0; mask < (1U << n); ++mask) {
        for (std::size_t j = 0; j < n; ++j)
            s.point[j] = (mask >> j) & 1U ? s.hi[j] : s.lo[j];
        if (!valid(s.point))
            return false;
    }
    return true;
}

inline Score score(const Expression& e, const RegressionProblem& p, Scratch& s, const Config& cfg,
                   Work& w) {
    double residual = 0, target = 0;
    for (const auto& row : p.trainingRows()) {
        charge(cfg, w, w.units.evaluation, rowUnits(e), 1);
        ++w.rows;
        auto y = s.workspace.evaluate(e, row.inputs);
        if (!y.valid() || !std::isfinite(y.value()))
            return {};
        residual = std::hypot(residual, y.value() - row.target);
        target = std::hypot(target, row.target);
    }
    if (!std::isfinite(residual) || !std::isfinite(target) || !probes(e, s, cfg, w))
        return {};
    // RegressionProblem::measure is one cooperative region. Reserve the full
    // pass before entry. Record actual rows even if the MSE overflows or an
    // external stop arrives during the pass. Never publish a partial winner.
    const auto rows = p.trainingRows().size();
    charge(cfg, w, w.units.evaluation, 1 + rows * rowUnits(e), rows);
    ++w.lossCalls;
    std::uint64_t used = 0;
    const auto measured = p.measure(e, &used);
    w.lossRows += used;
    poll(cfg);
    if (measured.loss.state() != FitnessState::Valid || !std::isfinite(measured.loss.score()))
        return {};
    const auto ratio = target == 0 ? (residual == 0 ? 0. : std::numeric_limits<double>::infinity())
                                   : residual / target;
    const bool admissible =
        residual == 0 || (cfg.maxRelativeResidual > 0 && ratio <= cfg.maxRelativeResidual);
    return {admissible ? Verdict::admitted : Verdict::residual, residual, ratio,
            measured.loss.score()};
}

inline void run(const RegressionProblem& problem, const Expression& incumbent, const Config& cfg,
                Result& out) {
    if (cfg.maxProposals > Config::capacity ||
        (cfg.policy != Policy::rational && cfg.policy != Policy::hundredths &&
         cfg.policy != Policy::combined) ||
        !std::isfinite(cfg.maxRelativeResidual) || cfg.maxRelativeResidual < 0) {
        out.reason = Reason::invalidConfig;
        return;
    }
    auto& w = out.work;
    poll(cfg);
    const auto n = problem.dimensions();
    const auto limits = problem.limits();
    if (typeid(problem) != typeid(RegressionProblem) ||
        problem.objective().loss != RegressionLoss::MeanSquaredError || n < 1 || n > 3 ||
        problem.trainingRows().empty() || problem.trainingRows().size() > 4096 ||
        incumbent.variableCount() != n ||
        incumbent.nodeCount() > std::min(nodeCap, limits.maxNodes) ||
        incumbent.depth() > std::min<std::size_t>(8, limits.maxDepth) ||
        incumbent.arithmeticCost() > limits.maxArithmeticOperations ||
        cfg.grammar.operators.size() > 32 || cfg.grammar.constants.size() > 256 ||
        cfg.grammar.exponents.size() > 16 || cfg.grammar.negativeExponents.size() > 16 ||
        cfg.grammar.realExponents.size() > 256 || !cfg.grammar.customOperators.empty())
        return;
    if (!cfg.maxProposals || !cfg.maxEvaluations)
        throw Stop{Reason::budget};
    const auto count = incumbent.nodeCount();
    w.estimatedScratchBytes = scratchEstimate(count);
    if (w.estimatedScratchBytes > cfg.maxEstimatedScratchBytes)
        throw Stop{Reason::budget};
    const auto& g = cfg.grammar;
    const auto grammarUnits = 1 + g.constants.size() + 2 * g.operators.size() +
                              g.realExponents.size() + g.exponents.size() * g.exponents.size() +
                              g.negativeExponents.size() * g.negativeExponents.size();
    charge(cfg, w, w.units.setup, grammarUnits);
    try {
        genetik_detail::validateExpressionGrammar(n, limits, cfg.grammar);
    } catch (const std::invalid_argument&) {
        out.reason = Reason::invalidConfig;
        return;
    }
    charge(cfg, w, w.units.setup, 1 + count * (2 + g.operators.size()));
    const auto nodes = incumbent.nodes();
    for (const auto& node : nodes) {
        const auto k = node.kind();
        if (k == Kind::Constant) {
            if (std::abs(node.constantValue()) > std::min(2., limits.maxAbsConstant))
                return;
        } else if (k != Kind::Variable &&
                   (!allowed(k) ||
                    std::find(cfg.grammar.operators.begin(), cfg.grammar.operators.end(), k) ==
                        cfg.grammar.operators.end()))
            return;
    }
    Scratch s;
    charge(cfg, w, w.units.scan, 1 + n);
    for (std::size_t j = 0; j < n; ++j)
        s.lo[j] = s.hi[j] = problem.trainingRows().front().inputs[j];
    for (const auto& row : problem.trainingRows()) {
        charge(cfg, w, w.units.scan, 1 + 2 * n);
        for (std::size_t j = 0; j < n; ++j) {
            s.lo[j] = std::min(s.lo[j], row.inputs[j]);
            s.hi[j] = std::max(s.hi[j], row.inputs[j]);
        }
    }
    charge(cfg, w, w.units.scan, 1 + n);
    for (std::size_t j = 0; j < n; ++j)
        s.center[j] = std::midpoint(s.lo[j], s.hi[j]);
    const auto base = score(incumbent, problem, s, cfg, w);
    if (base.verdict == Verdict::invalid) {
        out.reason = Reason::invalidIncumbent;
        return;
    }
    out.baseline = out.selected = base;
    for (auto source : {Source::rational, Source::hundredths}) {
        if ((source == Source::rational && cfg.policy == Policy::hundredths) ||
            (source == Source::hundredths && cfg.policy == Policy::rational))
            continue;
        const auto first = w.proposals;
        for (const auto radius : radii) {
            auto next = propose(nodes, problem, source, radius, s, cfg, w);
            if (!next) {
                ++w.rejected;
                continue;
            }
            auto same = [&](const Expression& other) {
                charge(cfg, w, w.units.comparison, 1 + next->nodeCount());
                return next->sameRepresentation(other);
            };
            bool seen = same(incumbent);
            for (auto i = first; !seen && i < w.proposals; ++i)
                seen = same(*out.trials[i].expression);
            if (seen) {
                ++w.duplicates;
                continue;
            }
            if (w.proposals >= cfg.maxProposals || w.proposals >= out.trials.size())
                throw Stop{Reason::budget};
            const auto index = w.proposals++;
            auto& trial = out.trials.at(index);
            trial.source = source;
            trial.radius = radius;
            trial.expression = std::move(next);
            w.retainedNodeBytes +=
                trial.expression->nodeCount() * (sizeof(ExpressionNode) + sizeof(std::size_t));
            trial.score = score(*trial.expression, problem, s, cfg, w);
            if (trial.score->verdict != Verdict::admitted) {
                ++w.rejected;
                continue;
            }
            ++w.admitted;
            if (trial.score->l2 < out.selected->l2) {
                out.selected = trial.score;
                out.replacementIndex = index;
                out.source = source;
            }
        }
    }
    poll(cfg);
    out.reason = out.replacementIndex ? Reason::improved : Reason::unchanged;
}
} // namespace genetik_coefficient_detail

// Training-only model selection with strict improvement in L2. A replacement
// can change predictions (including signed zero). Finite probes cannot prove
// global domain validity. Operational exceptions propagate to the caller.
[[nodiscard]] inline CoefficientReconstructionResult
reconstructCoefficients(const RegressionProblem& training, const Expression& incumbent,
                        const CoefficientReconstructionConfig& config) {
    CoefficientReconstructionResult out;
    try {
        genetik_coefficient_detail::run(training, incumbent, config, out);
    } catch (const genetik_coefficient_detail::Stop& stop) {
        out.reason = stop.reason;
        out.source = CoefficientReconstructionSource::original;
        out.replacementIndex.reset();
        out.selected = out.baseline;
    }
    return out;
}
inline const char*
coefficientReconstructionReasonName(CoefficientReconstructionReason reason) noexcept {
    switch (reason) {
    case CoefficientReconstructionReason::unchanged:
        return "unchanged";
    case CoefficientReconstructionReason::improved:
        return "improved";
    case CoefficientReconstructionReason::unsupported:
        return "unsupported";
    case CoefficientReconstructionReason::invalidConfig:
        return "invalid_config";
    case CoefficientReconstructionReason::invalidIncumbent:
        return "invalid_incumbent";
    case CoefficientReconstructionReason::budget:
        return "budget";
    case CoefficientReconstructionReason::cancelled:
        return "cancelled";
    }
    return "unknown";
}
