#include <GuardedCoefficientRefinement.hpp>
#include <ExpressionParsing.hpp>

#include <cmath>
#include <future>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string_view>
#include <type_traits>
#include <vector>

using Config = GuardedCoefficientRefinementConfig;
using Reason = GuardedCoefficientRefinementReason;
using Result = GuardedCoefficientRefinementResult;
const char* guarded_refinement_peer(Reason reason);
template <class T>
concept BorrowTemporary = requires(T t) { std::move(t).replacementExpression(); };
static_assert(!BorrowTemporary<Result>);
static_assert(!std::is_constructible_v<Config, ExpressionGrammar&&>);

namespace {
void require(bool ok, const char* why) {
    if (!ok)
        throw std::runtime_error(why);
}
using Data = std::vector<RegressionRow>;
Data sample() {
    Data rows;
    for (int i = -64; i < 64; ++i) {
        const double x = i / 64.;
        rows.push_back({{x, 0.25, 0.5}, 0.5 * x + 0.25});
    }
    return rows;
}
Expression model(const char* s) {
    return parseExpression(s, 3, {}, ExpressionLimits{31, 8, 2});
}

void declined(const Result& r, Reason expected) {
    require(r.reason == expected, guarded_refinement_peer(r.reason));
    require(!r.refined() && !r.replacementExpression() && !r.replacement,
            "leaked rejected expression");
}

void limits() {
    const RegressionProblem training(sample());
    const ExpressionGrammar grammar;
    Config cfg(grammar);
    const auto old = model("0.46*x0 + 0.21"), copy = old, exact = model("0.5*x0 + 0.25");
    auto run = [&] { return refineCoefficientsWithGuard(training, old, cfg); };
    auto good = run();
    require(good.refined() && good.replacementExpression()->sameRepresentation(exact), "known fit");
    require(std::string_view(guarded_refinement_peer(good.reason)) == "refined", "reason");
    const auto& w = good.work;
    require(w.incumbentRows == 128 && w.validationRows == 128 && w.probes == 27 &&
                w.independent.rows == 384 && w.independent.iterations == 3 && !w.tied.rows &&
                w.guardTrials == 4 && !w.collisions,
            "work");
    auto keep = refineCoefficientsWithGuard(training, exact, cfg);
    declined(keep, Reason::alreadyMatched);
    require(keep.work.evaluations() == 128 && keep.work.exact == 128, "already matched");
    // All stages include the final permissible row. Deny every shorter prefix.
    for (std::size_t n = 0; n < w.evaluations(); ++n) {
        cfg.maxRowEvaluations = n;
        const auto exhausted = run();
        declined(exhausted, Reason::budget);
        require(exhausted.work.evaluations() == n, "row budget");
    }
    cfg.maxRowEvaluations = w.evaluations();
    cfg.maxGuardRows = w.guardChecks;
    cfg.maxScanRowsPerMode = w.independent.checks;
    require(run().refined(), "inclusive ceilings");
    --cfg.maxGuardRows;
    auto stopped = run();
    declined(stopped, Reason::budget);
    require(stopped.work.guardChecks == cfg.maxGuardRows, "partial guard");
    ++cfg.maxGuardRows;
    --cfg.maxScanRowsPerMode;
    stopped = run();
    declined(stopped, Reason::budget);
    require(stopped.work.independent.checks == cfg.maxScanRowsPerMode, "partial scan");
    cfg.maxScanRowsPerMode = Config::scanCapacity + 1;
    declined(run(), Reason::invalidConfig);
    cfg.maxScanRowsPerMode = Config::scanCapacity;
    cfg.maxGuardRows = Config::guardCapacity + 1;
    declined(run(), Reason::invalidConfig);
    cfg.maxGuardRows = Config::guardCapacity;
    cfg.maxRowEvaluations = std::numeric_limits<std::size_t>::max();
    declined(run(), Reason::invalidConfig);
    cfg.maxRowEvaluations = Config::capacity;
    auto other = std::async(std::launch::async, run);
    require(run().refined(), "parallel");
    // Independent result storage remains valid after both calls.
    require(other.get().refined() && good.replacementExpression()->sameRepresentation(exact),
            "peer");
    ExecutionContext context;
    context.requestStop();
    cfg.cancellation = &context;
    const auto cancelled = run();
    declined(cancelled, Reason::cancelled);
    require(cancelled.work.evaluations() == 0, "pre-cancellation");
    require(old.sameRepresentation(copy), "incumbent preservation");
}

void ambiguity() {
    const ExpressionGrammar g;
    const auto old = model("0.4999999999*x0+0.5000000001");
    auto examine = [&](int k, int j) {
        Data rows;
        for (int i = 0; i < 128; ++i) {
            const double x = std::ldexp(double((i * 17) % j + 1) / j, -k);
            rows.push_back({{x, 0, 0}, 0.5 * x + 0.5});
        }
        return refineCoefficientsWithGuard(RegressionProblem(rows), old, Config(g));
    };
    const auto multiple = examine(1, 2);
    declined(multiple, Reason::ambiguous);
    require(multiple.work.independent.hits > 1 && multiple.work.tied.hits &&
                !multiple.work.guardTrials,
            "several vectors");
    // Only the tied mode finds the training law. A one-step move of a single
    // occurrence breaks the tie yet leaves every output bit unchanged.
    const auto collision = examine(4, 5);
    declined(collision, Reason::neighborCollision);
    require(!collision.work.independent.hits && collision.work.tied.hits == 1 &&
                collision.work.guardTrials == 4 && collision.work.collisions > 0 &&
                collision.work.validationRows == 128,
            "neighbor veto");

    auto rows = sample();
    for (auto& row : rows)
        row.target = 0.5 * row.inputs[0];
    rows[64].target = -0.;
    const auto zero =
        refineCoefficientsWithGuard(RegressionProblem(rows), model("0.5*x0"), Config(g));
    declined(zero, Reason::noMatch);
    require(zero.work.exact == 127, "signed zero");
}

void restrictions() {
    auto data = sample();
    const RegressionProblem training(data, {31, 8, 2});
    ExpressionGrammar g;
    const Config cfg(g);
    const auto old = model("0.46*x0+0.21");
    auto run = [&](const char* source) {
        return refineCoefficientsWithGuard(training, model(source), cfg);
    };
    declined(run("x0"), Reason::unsupported);
    declined(run("0.5*sin(x0)"), Reason::unsupported);
    declined(run("0.4*x0+0.3*x0"), Reason::numericalFailure);
    declined(run("((0.2+0.2)+(0.2+0.2))+((0.2+0.2)+0.2)"), Reason::unsupported);
    g.operators.push_back(ExpressionKind::Exp);
    declined(run("0.1*exp(2*(2*(x2+x2+x2)))"), Reason::numericalFailure);
    declined(refineCoefficientsWithGuard(
                 RegressionProblem(data, {31, 6, 2}, RegressionLoss::MeanAbsoluteError), old, cfg),
             Reason::unsupported);
    data[50].inputs[1] = 1.01;
    declined(refineCoefficientsWithGuard(RegressionProblem(data), old, cfg), Reason::unsupported);
    data.pop_back();
    declined(refineCoefficientsWithGuard(RegressionProblem(data), old, cfg), Reason::unsupported);
    g.constants = {0., 0.2};
    declined(refineCoefficientsWithGuard(RegressionProblem(sample(), {31, 6, 0.49}), old, cfg),
             Reason::unsupported);
    g.constants.push_back(4);
    declined(run("0.46*x0+0.21"), Reason::invalidConfig);
}
} // namespace

int main() try {
    limits();
    ambiguity();
    restrictions();
    std::cout << "guarded coefficient refinement contracts passed\n";
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
