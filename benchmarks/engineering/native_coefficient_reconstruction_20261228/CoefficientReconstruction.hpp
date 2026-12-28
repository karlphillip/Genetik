#pragma once
// Investigation only. No dependency from Genetik's public search or fitter.
#include <Execution.hpp>
#include <ExpressionParsing.hpp>
#include <ExpressionVariation.hpp>
#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <numeric>
#include <optional>
#include <stdexcept>
#include <typeinfo>
#include <vector>

namespace reconstruction {
enum class Policy { rational, hundredths, combined };
enum class Source { original, rational, hundredths };
enum class Reason { unchanged, improved, unsupported, invalidConfig, invalidIncumbent, budget, cancelled };
enum class Verdict { invalid, residual, admitted };

struct Config {
    Policy policy;
    const ExpressionGrammar& grammar;
    double maxRelativeResidual = 1e-12;
    std::size_t maxProposals = 8;
    std::size_t maxEvaluations = 100000;
    std::size_t maxScratchBytes = 65536;
    const ExecutionContext* cancellation = nullptr;
};

struct Work {
    std::size_t attempts{}, proposals{}, duplicates{}, rejected{}, admitted{};
    std::size_t rows{}, probes{}, lossRows{}, lossCalls{}, scratchBytes{};
    std::size_t evaluations() const noexcept { return rows + probes + lossRows; }
};

struct Score {
    Verdict verdict = Verdict::invalid;
    double l2{}, relative{}, mse{};
};

struct Trial {
    Source source{};
    double radius{};
    std::optional<Expression> expression;
    Score score;
};

struct Result {
    Reason reason = Reason::unsupported;
    Source source = Source::original;
    Work work;
    std::optional<Score> baseline, selected;
    std::array<Trial, 8> trials;
    // Index into owned trials. Empty means the caller retains its immutable incumbent.
    std::optional<std::size_t> replacement;
};

namespace detail {
using Kind = ExpressionKind;
inline constexpr std::array<double, 4> radii{1e-14, 1e-12, 1e-10, 1e-8};
inline constexpr std::size_t nodeCap = 31;
struct Scratch {
    std::array<std::size_t, nodeCap> starts{};
    std::array<double, 3> lo{}, hi{}, center{}, point{};
};

inline bool allowed(Kind k) {
    return k == Kind::Add || k == Kind::Subtract || k == Kind::Multiply ||
           k == Kind::Log || k == Kind::Sqrt || k == Kind::Exp ||
           k == Kind::Cos || k == Kind::Sin;
}

// Values in [-2,2]. Only distances <= 1e-8 can ever snap. Two distinct
// fractions with denominators <=32 are at least 1/992 apart. The rounding
// of halfway cases outside every radius therefore cannot affect a proposal.
inline double snap(double x, Source source, double radius) {
    const unsigned begin = source == Source::rational ? 1 : 100;
    const unsigned end = source == Source::rational ? 32 : 100;
    for (unsigned q = begin; q <= end; ++q) {
        const double y = std::copysign(std::round(std::abs(x)*q)/q, x);
        if (std::abs(y-x) <= radius) return y;
    }
    return x;
}

// Each trial starts from the original postfix sequence. Only neutral literal
// offsets are removed. A zero multiplier must never hide an invalid subtree.
inline std::optional<Expression> propose(const std::vector<ExpressionNode>& original,
        const RegressionProblem& problem, Source source, double radius, Scratch& scratch) {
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
                if (std::abs(y) > problem.limits().maxAbsConstant) return {};
                result.push_back(ExpressionNode::constant(y));
            } else {
                result.push_back(node);
            }
            continue;
        }
        if (expressionArity(kind) == 2) {
            const auto right = starts[--top], left = starts[top-1];
            const auto zero = [&](std::size_t i) {
                return result[i].kind() == Kind::Constant && result[i].constantValue() == 0.;
            };
            if ((kind == Kind::Add || kind == Kind::Subtract) &&
                right+1 == result.size() && zero(right)) {
                result.pop_back();
                continue;
            }
            if (kind == Kind::Add && left+1 == right && zero(left)) {
                result.erase(result.begin() + static_cast<std::ptrdiff_t>(left));
                continue;
            }
        }
        result.push_back(node);
    }
    Expression typed(result, problem.dimensions(), problem.limits());
    auto checked = parseExpression(typed.toString(), problem.dimensions(), {}, problem.limits());
    if (!typed.sameRepresentation(checked)) throw std::logic_error("literal roundtrip changed value");
    return checked;
}

struct Stop { Reason reason; };

inline void check(const Config& cfg, const Work& work, std::size_t next = 0) {
    if (cfg.cancellation && cfg.cancellation->stopRequested()) throw Stop{Reason::cancelled};
    if (next > cfg.maxEvaluations || work.evaluations() > cfg.maxEvaluations-next)
        throw Stop{Reason::budget};
}

inline bool probes(const Expression& e, Scratch& s, const Config& cfg, Work& w) {
    const auto n = e.variableCount();
    auto valid = [&](const std::array<double, 3>& point) {
        check(cfg, w, 1);
        ++w.probes;
        const auto y = e.evaluate(std::span<const double>(point.data(), n));
        return y.valid() && std::isfinite(y.value());
    };
    if (!valid(s.center)) return false;
    for (const double zero : {0., -0.}) {
        auto joint = s.center;
        bool projected = false;
        for (std::size_t j=0; j<n; ++j) {
            if (s.lo[j]>0 || s.hi[j]<0) continue;
            s.point = s.center;
            joint[j] = s.point[j] = zero;
            projected = true;
            if (!valid(s.point)) return false;
        }
        if (projected && !valid(joint)) return false;
    }
    for (unsigned mask=0; mask<(1U<<n); ++mask) {
        for (std::size_t j=0; j<n; ++j) s.point[j] = (mask>>j)&1U ? s.hi[j] : s.lo[j];
        if (!valid(s.point)) return false;
    }
    return true;
}

inline Score score(const Expression& e, const RegressionProblem& p, Scratch& s,
                   const Config& cfg, Work& w) {
    double residual=0, target=0;
    for (const auto& row : p.trainingRows()) {
        check(cfg, w, 1);
        ++w.rows;
        auto y = e.evaluate(row.inputs);
        if (!y.valid() || !std::isfinite(y.value())) return {};
        residual = std::hypot(residual, y.value() - row.target);
        target = std::hypot(target, row.target);
    }
    if (!std::isfinite(residual) || !std::isfinite(target) || !probes(e, s, cfg, w)) return {};
    check(cfg, w, p.trainingRows().size());
    ++w.lossCalls;
    std::uint64_t used = 0;
    const auto measured = p.measure(e, &used);
    w.lossRows += used;
    check(cfg, w);
    if (measured.loss.state() != FitnessState::Valid || !std::isfinite(measured.loss.score()))
        return {};
    const auto ratio = target == 0 ? (residual == 0 ? 0. : std::numeric_limits<double>::infinity())
                                   : residual/target;
    const bool admissible = residual == 0 || (cfg.maxRelativeResidual > 0 && ratio <= cfg.maxRelativeResidual);
    return {admissible ? Verdict::admitted : Verdict::residual, residual, ratio, measured.loss.score()};
}

inline void run(const RegressionProblem& problem, const Expression& incumbent,
                const Config& cfg, Result& out) {
    if ((cfg.policy != Policy::rational && cfg.policy != Policy::hundredths &&
         cfg.policy != Policy::combined) || !std::isfinite(cfg.maxRelativeResidual) ||
            cfg.maxRelativeResidual < 0) {
        out.reason = Reason::invalidConfig;
        return;
    }
    auto& w = out.work;
    check(cfg, w);
    const auto n = problem.dimensions();
    const auto limits = problem.limits();
    if (typeid(problem) != typeid(RegressionProblem) ||
        problem.objective().loss != RegressionLoss::MeanSquaredError ||
        n < 1 || n > 3 || problem.trainingRows().empty() || problem.trainingRows().size() > 4096 ||
        incumbent.variableCount() != n || incumbent.nodeCount() > std::min(nodeCap, limits.maxNodes) ||
        incumbent.depth() > std::min<std::size_t>(8, limits.maxDepth) ||
        incumbent.arithmeticCost() > limits.maxArithmeticOperations ||
        cfg.grammar.operators.size() > 32 || cfg.grammar.constants.size() > 256 ||
        cfg.grammar.exponents.size() > 16 || cfg.grammar.negativeExponents.size() > 16 ||
        cfg.grammar.realExponents.size() > 256 || !cfg.grammar.customOperators.empty()) return;
    try {
        genetik_detail::validateExpressionGrammar(n, limits, cfg.grammar);
    } catch (const std::invalid_argument&) {
        out.reason = Reason::invalidConfig;
        return;
    }
    // This covers the named fixed scratch and two algorithm-owned postfix
    // buffers. It does not bound the public parser, Expression or allocator.
    const std::size_t payload = sizeof(Scratch)+2*incumbent.nodeCount()*sizeof(ExpressionNode);
    if (payload > cfg.maxScratchBytes) throw Stop{Reason::budget};
    w.scratchBytes = payload;
    const auto nodes = incumbent.nodes();
    for (const auto& node : nodes) {
        const auto k = node.kind();
        if (k == Kind::Constant) {
            if (std::abs(node.constantValue()) > std::min(2., limits.maxAbsConstant)) return;
        } else if (k != Kind::Variable &&
                    (!allowed(k) || std::find(cfg.grammar.operators.begin(),
                     cfg.grammar.operators.end(), k) == cfg.grammar.operators.end())) return;
    }
    Scratch s;
    for (std::size_t j=0; j<n; ++j) s.lo[j] = s.hi[j] = problem.trainingRows().front().inputs[j];
    for (const auto& row : problem.trainingRows()) {
        check(cfg, w);
        for (std::size_t j=0; j<n; ++j) {
            s.lo[j] = std::min(s.lo[j], row.inputs[j]);
            s.hi[j] = std::max(s.hi[j], row.inputs[j]);
        }
    }
    for (std::size_t j=0; j<n; ++j) s.center[j] = std::midpoint(s.lo[j], s.hi[j]);
    const auto base = score(incumbent, problem, s, cfg, w);
    if (base.verdict == Verdict::invalid) {
        out.reason = Reason::invalidIncumbent;
        return;
    }
    out.baseline = out.selected = base;
    for (auto source : {Source::rational, Source::hundredths}) {
        if ((source == Source::rational && cfg.policy == Policy::hundredths) ||
            (source == Source::hundredths && cfg.policy == Policy::rational)) continue;
        const auto first = w.proposals;
        for (const auto radius : radii) {
            check(cfg, w);
            ++w.attempts;
            auto next = propose(nodes, problem, source, radius, s);
            if (!next) { ++w.rejected; continue; }
            bool seen = next->sameRepresentation(incumbent);
            for (auto i=first; i<w.proposals; ++i)
                seen = seen || next->sameRepresentation(*out.trials[i].expression);
            if (seen) { ++w.duplicates; continue; }
            if (w.proposals >= cfg.maxProposals) throw Stop{Reason::budget};
            const auto index = w.proposals++;
            auto& trial = out.trials.at(index);
            trial.source = source;
            trial.radius = radius;
            trial.expression = std::move(next);
            trial.score = score(*trial.expression, problem, s, cfg, w);
            if (trial.score.verdict != Verdict::admitted) { ++w.rejected; continue; }
            ++w.admitted;
            if (trial.score.l2 < out.selected->l2) {
                out.selected = trial.score;
                out.replacement = index;
                out.source = source;
            }
        }
    }
    check(cfg, w);
    out.reason = out.replacement ? Reason::improved : Reason::unchanged;
}
} // namespace detail

inline Result reconstructCoefficients(const RegressionProblem& training, const Expression& incumbent,
                                      const Config& config) {
    Result out;
    try {
        detail::run(training, incumbent, config, out);
    } catch (const detail::Stop& stop) {
        out.reason = stop.reason;
        out.source = Source::original;
        out.replacement.reset();
        out.selected = out.baseline;
    }
    return out;
}
} // namespace reconstruction
