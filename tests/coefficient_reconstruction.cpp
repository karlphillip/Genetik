#include <CoefficientReconstruction.hpp>

#include <atomic>
#include <barrier>
#include <cmath>
#include <limits>
#include <stdexcept>
#include <string_view>
#include <thread>
#include <iostream>
#include <type_traits>

CoefficientReconstructionResult reconstructInPeer(const RegressionProblem&, const Expression&);

namespace {
using Policy = CoefficientReconstructionPolicy;
using Verdict = CoefficientReconstructionVerdict;
using Config = CoefficientReconstructionConfig;
using Reason = CoefficientReconstructionReason;
using Source = CoefficientReconstructionSource;
using K = ExpressionKind;
static_assert(!std::is_constructible_v<Config, Policy, ExpressionGrammar&&>);
static_assert(std::is_constructible_v<Config, Policy, const ExpressionGrammar&>);

void require(bool ok, const char* message) {
    if (!ok)
        throw std::runtime_error(message);
}

struct Derived : RegressionProblem {
    using RegressionProblem::RegressionProblem;
    RegressionMetrics measure(const Expression&, std::uint64_t*) const override {
        throw std::runtime_error("unexpected custom measurement");
    }
};

void budgets() {
    ExpressionGrammar g;
    RegressionProblem p({{{-1.}, -.5}, {{0.}, 0.}, {{1.}, .5}});
    const auto fit = parseExpression("0.500000000000004*x0", 1);
    Config cfg{Policy::combined, g};
    const auto complete = reconstructCoefficients(p, fit, cfg);
    const auto& w = complete.work;
    const auto& u = w.units;
    const auto n = fit.nodeCount();
    // Two copies of the same three-node model survive across families.
    // 3 rows + 7 probes + 3 loss rows for each of A, R and D.
    require(complete.reason == Reason::improved && w.attempts == 8 && w.proposals == 2 &&
                w.duplicates == 6 && w.admitted == 2,
            "trial counts");
    require(w.evaluations() == 39 && w.rows == 9 && w.probes == 21 && w.lossRows == 9,
            "evaluation counts");
    require(w.retainedNodeBytes == 2 * n * (sizeof(ExpressionNode) + sizeof(std::size_t)),
            "retained nodes");
    require(u.scan == 13 && u.evaluation == 39 * 5 + 3 && u.materialization == 8 * (1 + 3 * 68) &&
                u.generation == 4 * (1 + 3 * 36) + 4 * (1 + 3 * 5) && u.comparison == 14 * 4,
            "operation counts");
    require(u.setup == 1 + 5 + 6 + 3 + 81 + 64 + 1 + 3 * 5, "setup work");
    std::size_t prior = 0;
    for (std::size_t limit = 0; limit < u.total(); ++limit) {
        cfg.maxWorkUnits = limit;
        const auto stopped = reconstructCoefficients(p, fit, cfg);
        require(stopped.reason == Reason::budget && !stopped.replacementIndex &&
                    stopped.source == Source::original && stopped.work.units.total() <= limit &&
                    stopped.work.units.total() >= prior,
                "every smaller work allowance must stop cleanly");
        require(stopped.selected.has_value() == stopped.baseline.has_value() &&
                    (!stopped.selected || stopped.selected->l2 == stopped.baseline->l2),
                "no stale selected metric");
        prior = stopped.work.units.total();
    }
    cfg.maxWorkUnits = u.total();
    cfg.maxEstimatedScratchBytes = w.estimatedScratchBytes;
    cfg.maxEvaluations = w.evaluations();
    require(reconstructCoefficients(p, fit, cfg).replacementIndex == complete.replacementIndex,
            "all caps exact");
    --cfg.maxEstimatedScratchBytes;
    const auto denied = reconstructCoefficients(p, fit, cfg);
    require(denied.reason == Reason::budget && !denied.work.units.total() &&
                denied.work.estimatedScratchBytes == w.estimatedScratchBytes,
            "scratch preflight");
    ++cfg.maxEstimatedScratchBytes;
    for (std::size_t k = 0; k < w.evaluations(); ++k) {
        cfg.maxEvaluations = k;
        const auto stop = reconstructCoefficients(p, fit, cfg);
        require(stop.reason == Reason::budget && !stop.replacementIndex &&
                    stop.work.evaluations() <= k && stop.work.lossRows == stop.work.lossCalls * 3,
                "whole-pass reservations");
        if (k == w.evaluations() - 1)
            require(stop.work.lossCalls == 2 && stop.work.admitted == 1 && !stop.trials[1].score &&
                        stop.selected->l2 == stop.baseline->l2,
                    "incomplete D trial cannot leak R");
    }
    std::cout << "budget sweep " << u.total() << " work limits, " << w.evaluations()
              << " evaluation limits, scratch estimate " << w.estimatedScratchBytes << '\n';
}

void domainAndShape() {
    ExpressionGrammar g;
    Config cfg{Policy::combined, g};
    RegressionProblem p({{{0.}, 2.}, {{1.}, 2.}});
    Derived d({{{0.}, 1.}, {{1.}, 1.}});
    const auto atLimit = parseExpression("2.0", 1);
    require(reconstructCoefficients(d, atLimit, cfg).reason == Reason::unsupported,
            "derived objective");
    require(reconstructCoefficients(p, atLimit, cfg).reason == Reason::unchanged,
            "inclusive bound");
    require(
        reconstructCoefficients(p, Expression::constant(std::nextafter(2., 3.), 1, {31, 6, 3}), cfg)
                .reason == Reason::unsupported,
        "outside literal bound");
    const auto twice = parseExpression("x0+x0", 1);
    RegressionProblem small({{{0.}, 1.}, {{1.}, 1.}}, {2, 2, 2});
    require(reconstructCoefficients(small, twice, cfg).reason == Reason::unsupported,
            "problem nodes");
    RegressionProblem shallow({{{0.}, 1.}, {{1.}, 1.}}, {31, 1, 2});
    require(reconstructCoefficients(shallow, twice, cfg).reason == Reason::unsupported,
            "problem depth");
    RegressionProblem cheap({{{0.}, 1.}, {{1.}, 1.}}, {31, 6, 2, 0});
    require(reconstructCoefficients(cheap, twice, cfg).reason == Reason::unsupported,
            "operation limit");
    g.operators = {K::Variable};
    require(reconstructCoefficients(p, twice, cfg).reason == Reason::invalidConfig,
            "malformed grammar");
    g.operators = {K::Multiply};
    require(reconstructCoefficients(p, twice, cfg).reason == Reason::unsupported,
            "excluded operator");
    cfg.maxRelativeResidual = -1.;
    require(reconstructCoefficients(p, atLimit, cfg).reason == Reason::invalidConfig,
            "negative threshold");
    cfg.maxRelativeResidual = std::numeric_limits<double>::infinity();
    require(reconstructCoefficients(p, atLimit, cfg).reason == Reason::invalidConfig,
            "infinite threshold");
    cfg.maxRelativeResidual = 1e-12;
    std::vector<RegressionRow> rows(4096, RegressionRow{{1., 2., 3.}, 2.});
    require(
        reconstructCoefficients(RegressionProblem(rows), Expression::constant(2., 3), cfg).reason ==
            Reason::unchanged,
        "inclusive row and dimension caps");
    rows.push_back(rows.front());
    require(
        reconstructCoefficients(RegressionProblem(rows), Expression::constant(2., 3), cfg).reason ==
            Reason::unsupported,
        "one row too many");
    g.operators = {K::Log, K::Multiply, K::Subtract};
    // Observed rows and finite probes all succeed. At x=.25 the logarithm fails.
    const auto hole = parseExpression("log((x0-0.25)*(x0-0.25))", 1);
    const std::array<double, 1> inside{.25};
    require(reconstructCoefficients(p, hole, cfg).reason == Reason::unchanged &&
                !hole.evaluate(inside).valid(),
            "probes cannot certify a continuum");
}

void arithmetic() {
    ExpressionGrammar g;
    Config cfg{Policy::combined, g};
    cfg.maxRelativeResidual = 0;
    const double tiny = std::numeric_limits<double>::denorm_min();
    const auto variable = parseExpression("x0", 1);
    RegressionProblem subnormal({{{tiny}, 0.}, {{0.}, 0.}});
    const auto a = reconstructCoefficients(subnormal, variable, cfg);
    require(a.baseline->l2 == tiny && a.baseline->mse == 0 &&
                a.baseline->verdict == Verdict::residual,
            "positive L2 with zero MSE");
    const RegressionProblem allZero({{{-0.}, 0.}, {{0.}, 0.}});
    const auto z = reconstructCoefficients(allZero, variable, cfg);
    require(z.baseline->relative == 0 && z.baseline->verdict == Verdict::admitted, "exact zero");
    RegressionProblem huge({{{1e200}, 0.}, {{1.}, 0.}});
    const auto f = reconstructCoefficients(huge, variable, cfg);
    require(f.reason == Reason::invalidIncumbent && f.work.lossCalls == 1 && f.work.lossRows == 1 &&
                f.work.rows == 2 && !f.selected,
            "overflow on first loss row");
    RegressionProblem snap({{{-0.}, 0.}, {{1.}, .5}});
    const auto start = parseExpression("0.500000000000004*x0+0.0", 1);
    const auto r = reconstructCoefficients(snap, start, cfg);
    require(r.replacementIndex && r.selected->l2 == 0., "signed zero selection");
    const auto& selected = *r.trials[*r.replacementIndex].expression;
    const auto& inputs = snap.trainingRows().front().inputs;
    require(!std::signbit(start.evaluate(inputs).value()) &&
                std::signbit(selected.evaluate(inputs).value()),
            "offset removal can change a zero sign");
    require(snap.measure(selected).loss.score() == r.selected->mse, "fitness belongs to winner");
}
void capacity() {
    ExpressionGrammar grammar;
    const RegressionProblem problem({{{0.}, 2.5}, {{1.}, 2.5}});
    const auto fit =
        parseExpression("(0.500000000000004 + 0.2500000000004) + (0.75000000004 + 1.000000004)", 1);
    for (std::size_t n : {std::size_t{0}, std::size_t{8}, std::size_t{9},
                          std::numeric_limits<std::size_t>::max()}) {
        Config cfg{Policy::combined, grammar};
        cfg.maxProposals = n;
        const auto result = reconstructCoefficients(problem, fit, cfg);
        const auto& w = result.work;

        if (n != 8 && (w.units.total() || w.estimatedScratchBytes || w.retainedNodeBytes ||
                       w.attempts || w.evaluations() || result.selected || result.baseline))
            throw std::runtime_error("cap must stop before work");

        if (n == 0) {
            if (result.reason != Reason::budget || w.proposals != 0 || result.replacementIndex)
                throw std::runtime_error("zero proposals");
        } else if (n == 8) {
            if (w.attempts != 8 || w.proposals != 8 || !result.replacementIndex ||
                result.source != Source::rational || result.selected->l2 != 0.)
                throw std::runtime_error("full eight trials");
        } else if (result.reason != Reason::invalidConfig || w.evaluations() != 0 ||
                   w.attempts != 0 || result.replacementIndex) {
            throw std::runtime_error("over-cap configuration accepted");
        }
    }
}
void selectionAndThreads() {
    ExpressionGrammar g;
    g.operators.push_back(ExpressionKind::Log);
    RegressionProblem p({{{-1.}, -.5}, {{0.}, 0.}, {{1.}, .5}});
    auto original = parseExpression("0.500000000000004*x0", 1);
    const auto before = original.toString();
    Config cfg{Policy::combined, g};
    const auto r = reconstructCoefficients(p, original, cfg);
    require(r.reason == Reason::improved && r.source == Source::rational && r.selected->l2 == 0 &&
                r.selected->mse == 0 && r.work.proposals == 2 && r.work.admitted == 2,
            "R/D tie");
    require(r.work.evaluations() == 39 && r.work.lossCalls == 3 && r.work.lossRows == 9,
            "score accounting");
    require(r.improved() && r.replacementExpression(), "missing replacement");
    const auto& chosen = *r.replacementExpression();
    const auto other = reconstructInPeer(p, original);
    const auto copied = other;
    require(other.improved() && copied.replacementExpression() &&
                copied.replacementExpression() != other.replacementExpression() &&
                copied.replacementExpression()->sameRepresentation(chosen),
            "owned multi-TU result");
    require(std::string_view(coefficientReconstructionReasonName(other.reason)) == "improved",
            "readable reason");
    require(chosen.sameRepresentation(parseExpression("0.5*x0", 1)) &&
                p.measure(chosen).loss.score() == r.selected->mse,
            "paired fitness");
    require(reconstructCoefficients(p, chosen, cfg).reason == Reason::unchanged,
            "stable exact model");
    require(reconstructCoefficients(p, original, {Policy::hundredths, g}).source ==
                Source::hundredths,
            "hundredths");
    RegressionProblem decimals({{{-1.}, -.37}, {{1.}, .37}});
    auto decimal = parseExpression("0.37000000000001*x0", 1);
    require(reconstructCoefficients(decimals, decimal, cfg).source == Source::hundredths, "D win");
    require(reconstructCoefficients(decimals, decimal, {Policy::rational, g}).reason ==
                Reason::unchanged,
            "no decimal leakage");
    auto minus = parseExpression("(-0.500000000000004)*x0", 1);
    RegressionProblem neg({{{-1.}, .5}, {{1.}, -.5}});
    require(reconstructCoefficients(neg, minus, cfg).selected->l2 == 0, "negative coefficient");
    auto offset = parseExpression("(1e-15+(0.500000000000004*x0))-0", 1);
    auto strip = reconstructCoefficients(p, offset, cfg);
    require(strip.replacementIndex &&
                strip.trials[*strip.replacementIndex].expression->sameRepresentation(chosen),
            "nested neutral offsets");
    Config bounded = cfg;
    bounded.maxProposals = 1;
    auto b = reconstructCoefficients(p, original, bounded);
    require(b.reason == Reason::budget && b.work.proposals == 1 && !b.replacementIndex &&
                b.selected->l2 == b.baseline->l2,
            "incomplete winner discarded");
    bounded.maxProposals = 8;
    bounded.maxEstimatedScratchBytes = 0;
    require(reconstructCoefficients(p, original, bounded).reason == Reason::budget, "scratch");
    bounded.maxEstimatedScratchBytes = cfg.maxEstimatedScratchBytes;
    bounded.maxEvaluations = r.work.evaluations() - 1;
    auto low = reconstructCoefficients(p, original, bounded);
    require(low.reason == Reason::budget && low.work.evaluations() <= bounded.maxEvaluations &&
                !low.replacementIndex,
            "evaluation cap");
    bounded.maxEvaluations = r.work.evaluations();
    require(reconstructCoefficients(p, original, bounded).source == Source::rational,
            "cap equality");
    ExecutionContext cancel;
    cancel.requestStop();
    bounded.cancellation = &cancel;
    require(reconstructCoefficients(p, original, bounded).reason == Reason::cancelled, "cancel");
    Config exact = cfg;
    exact.maxRelativeResidual = 0;
    require(reconstructCoefficients(p, original, exact).reason == Reason::improved,
            "zero threshold exact");
    RegressionProblem tiny({{{1e-160}, .5000000000000001e-160}, {{-1e-160}, -.5e-160}});
    auto tinyResult = reconstructCoefficients(tiny, original, exact);
    require(tinyResult.work.proposals && !tinyResult.replacementIndex &&
                tinyResult.work.admitted == 0,
            "MSE underflow cannot satisfy zero threshold");
    RegressionProblem zeros({{{-1.}, 0.}, {{1.}, 0.}});
    require(reconstructCoefficients(zeros, parseExpression("1e-15*x0", 1), cfg).selected->l2 == 0,
            "zero target");
    RegressionProblem bad({{{-1.}, 1.}, {{1.}, 1.}});
    require(reconstructCoefficients(bad, parseExpression("0*log(x0)", 1), cfg).reason ==
                Reason::invalidIncumbent,
            "zero cannot hide invalid domain");
    RegressionProblem corner({{{1., 1.}, std::log(2.)}, {{-1., -1.}, std::log(2.)}});
    auto checked =
        reconstructCoefficients(corner, parseExpression("log(x0*x1+1.000000000000002)", 2), cfg);
    require(checked.reason == Reason::unchanged && checked.work.rejected == 2 &&
                checked.trials[0].score->verdict == Verdict::invalid,
            "corners");
    auto perturbed = parseExpression("0.5000000001*x0", 1);
    RegressionProblem grid({{{1.}, .5000000001}, {{-1.}, -.5000000001}});
    auto guarded = reconstructCoefficients(grid, perturbed, cfg);
    require(!guarded.replacementIndex && guarded.work.rejected == 2, "wrong grid law");
    require(reconstructCoefficients(p, parseExpression("sin(x0)", 1), cfg).reason ==
                Reason::unsupported,
            "excluded operator");
    require(reconstructCoefficients(p, parseExpression("x0", 2), cfg).reason == Reason::unsupported,
            "wrong schema");
    RegressionProblem mae({{{1.}, .5}}, {31, 6, 2}, RegressionLoss::MeanAbsoluteError);
    require(reconstructCoefficients(mae, original, cfg).reason == Reason::unsupported,
            "wrong objective");
    Config invalid = cfg;
    invalid.maxRelativeResidual = std::numeric_limits<double>::quiet_NaN();
    require(reconstructCoefficients(p, original, invalid).reason == Reason::invalidConfig, "NaN");
    const auto stable = reconstructCoefficients(p, chosen, cfg);
    require(!stable.improved() && !stable.replacementExpression() && stable.selected &&
                stable.selected->l2 == 0.,
            "unchanged incumbent score");
    std::barrier start(2);
    std::atomic<bool> ok = true;
    auto worker = [&] {
        start.arrive_and_wait();
        for (int i = 0; i < 32; ++i) {
            auto repeat = reconstructCoefficients(p, original, cfg);
            if (repeat.source != r.source || repeat.selected->l2 != r.selected->l2 ||
                repeat.work.evaluations() != r.work.evaluations())
                ok = false;
        }
    };
    { std::jthread a(worker), other(worker); }
    require(ok && original.toString() == before, "concurrency and input preservation");
}
} // namespace

int main() try {
    budgets();
    capacity();
    domainAndShape();
    arithmetic();
    selectionAndThreads();
    std::cout << "coefficient reconstruction contracts passed\n";
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
