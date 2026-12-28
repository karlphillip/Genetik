#include "CoefficientReconstruction.hpp"
#include <bit>
#include <iostream>
#include <type_traits>

using namespace reconstruction;
using K = ExpressionKind;
static_assert(!std::is_constructible_v<Config, Policy, ExpressionGrammar&&>);
static_assert(std::is_constructible_v<Config, Policy, const ExpressionGrammar&>);

namespace {
void require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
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
    require(complete.reason == Reason::improved && w.attempts == 8 &&
            w.proposals == 2 && w.duplicates == 6 && w.admitted == 2, "trial counts");
    require(w.evaluations() == 39 && w.rows == 9 && w.probes == 21 && w.lossRows == 9,
            "evaluation counts");
    require(w.retainedNodeBytes == 2*n*(sizeof(ExpressionNode)+sizeof(std::size_t)), "retained nodes");
    require(u.scan == 13 && u.evaluation == 39*5 + 3 && u.materialization == 8*(1+3*68) &&
            u.generation == 4*(1+3*36) + 4*(1+3*5) && u.comparison == 14*4,
            "operation counts");
    require(u.setup == 1+5+6+3+81+64 + 1+3*5, "setup work");
    std::size_t prior = 0;
    for (std::size_t limit=0; limit<u.total(); ++limit) {
        cfg.maxWorkUnits = limit;
        const auto stopped = reconstructCoefficients(p, fit, cfg);
        require(stopped.reason == Reason::budget && !stopped.replacement &&
                stopped.source == Source::original &&
                stopped.work.units.total() <= limit && stopped.work.units.total() >= prior,
                "every smaller work allowance must stop cleanly");
        require(stopped.selected.has_value() == stopped.baseline.has_value() &&
                (!stopped.selected || stopped.selected->l2 == stopped.baseline->l2),
                "no stale selected metric");
        prior = stopped.work.units.total();
    }
    cfg.maxWorkUnits = u.total();
    cfg.maxEstimatedScratchBytes = w.estimatedScratchBytes;
    cfg.maxEvaluations = w.evaluations();
    require(reconstructCoefficients(p, fit, cfg).replacement == complete.replacement, "all caps exact");
    --cfg.maxEstimatedScratchBytes;
    const auto denied = reconstructCoefficients(p, fit, cfg);
    require(denied.reason == Reason::budget && !denied.work.units.total() &&
            denied.work.estimatedScratchBytes == w.estimatedScratchBytes, "scratch preflight");
    ++cfg.maxEstimatedScratchBytes;
    for (std::size_t k=0; k<w.evaluations(); ++k) {
        cfg.maxEvaluations = k;
        const auto stop = reconstructCoefficients(p, fit, cfg);
        require(stop.reason == Reason::budget && !stop.replacement && stop.work.evaluations()<=k &&
                stop.work.lossRows == stop.work.lossCalls * 3, "whole-pass reservations");
        if (k == w.evaluations()-1)
            require(stop.work.lossCalls == 2 && stop.work.admitted == 1 &&
                    !stop.trials[1].score && stop.selected->l2 == stop.baseline->l2,
                    "incomplete D trial cannot leak R");
    }
    std::cout << "budget sweep " << u.total() << " work limits, " << w.evaluations()
              << " evaluation limits, scratch estimate " << w.estimatedScratchBytes << '\n';
}

void domainAndShape() {
    ExpressionGrammar g;
    Config cfg{Policy::combined, g};
    RegressionProblem p({{{0.},2.}, {{1.},2.}});
    Derived d({{{0.}, 1.}, {{1.}, 1.}});
    const auto atLimit = parseExpression("2.0", 1);
    require(reconstructCoefficients(d, atLimit, cfg).reason == Reason::unsupported, "derived objective");
    require(reconstructCoefficients(p, atLimit, cfg).reason == Reason::unchanged, "inclusive bound");
    require(reconstructCoefficients(p, Expression::constant(std::nextafter(2.,3.), 1,
            {31,6,3}), cfg).reason == Reason::unsupported, "outside literal bound");
    const auto twice = parseExpression("x0+x0",1);
    RegressionProblem small({{{0.},1.},{{1.},1.}},{2,2,2});
    require(reconstructCoefficients(small, twice, cfg).reason == Reason::unsupported, "problem nodes");
    RegressionProblem shallow({{{0.},1.},{{1.},1.}},{31,1,2});
    require(reconstructCoefficients(shallow, twice, cfg).reason == Reason::unsupported, "problem depth");
    RegressionProblem cheap({{{0.},1.},{{1.},1.}},{31,6,2,0});
    require(reconstructCoefficients(cheap, twice, cfg).reason == Reason::unsupported, "operation limit");
    g.operators = {K::Variable};
    require(reconstructCoefficients(p, twice, cfg).reason == Reason::invalidConfig, "malformed grammar");
    g.operators = {K::Multiply};
    require(reconstructCoefficients(p, twice, cfg).reason == Reason::unsupported, "excluded operator");
    cfg.maxRelativeResidual = -1.;
    require(reconstructCoefficients(p, atLimit, cfg).reason == Reason::invalidConfig, "negative threshold");
    cfg.maxRelativeResidual = std::numeric_limits<double>::infinity();
    require(reconstructCoefficients(p, atLimit, cfg).reason == Reason::invalidConfig, "infinite threshold");
    cfg.maxRelativeResidual = 1e-12;
    std::vector<RegressionRow> rows(4096, RegressionRow{{1.,2.,3.},2.});
    require(reconstructCoefficients(RegressionProblem(rows), Expression::constant(2.,3), cfg).reason
            == Reason::unchanged, "inclusive row and dimension caps");
    rows.push_back(rows.front());
    require(reconstructCoefficients(RegressionProblem(rows), Expression::constant(2.,3), cfg).reason
            == Reason::unsupported, "one row too many");
    g.operators = {K::Log, K::Multiply, K::Subtract};
    // Observed rows and finite probes all succeed. At x=.25 the logarithm fails.
    const auto hole = parseExpression("log((x0-0.25)*(x0-0.25))",1);
    const std::array<double,1> inside{.25};
    require(reconstructCoefficients(p,hole,cfg).reason == Reason::unchanged &&
            !hole.evaluate(inside).valid(), "probes cannot certify a continuum");
}

void arithmetic() {
    ExpressionGrammar g;
    Config cfg{Policy::combined, g};
    cfg.maxRelativeResidual = 0;
    const double tiny = std::numeric_limits<double>::denorm_min();
    const auto variable = parseExpression("x0",1);
    RegressionProblem subnormal({{{tiny},0.}, {{0.},0.}});
    const auto a = reconstructCoefficients(subnormal, variable, cfg);
    require(a.baseline->l2==tiny && a.baseline->mse==0 &&
            a.baseline->verdict == Verdict::residual, "positive L2 with zero MSE");
    const RegressionProblem allZero({{{-0.},0.}, {{0.},0.}});
    const auto z = reconstructCoefficients(allZero, variable, cfg);
    require(z.baseline->relative == 0 && z.baseline->verdict == Verdict::admitted, "exact zero");
    RegressionProblem huge({{{1e200}, 0.}, {{1.}, 0.}});
    const auto f = reconstructCoefficients(huge, variable, cfg);
    require(f.reason == Reason::invalidIncumbent && f.work.lossCalls == 1 &&
            f.work.lossRows == 1 && f.work.rows == 2 && !f.selected, "overflow on first loss row");
    RegressionProblem snap({{{-0.},0.},{{1.},.5}});
    const auto start = parseExpression("0.500000000000004*x0+0.0",1);
    const auto r = reconstructCoefficients(snap, start, cfg);
    require(r.replacement && r.selected->l2 == 0., "signed zero selection");
    const auto& selected = *r.trials[*r.replacement].expression;
    const auto& inputs = snap.trainingRows().front().inputs;
    require(!std::signbit(start.evaluate(inputs).value()) &&
             std::signbit(selected.evaluate(inputs).value()), "offset removal can change a zero sign");
    require(snap.measure(selected).loss.score()==r.selected->mse, "fitness belongs to winner");
}
} // namespace

int main() try {
    budgets();
    domainAndShape();
    arithmetic();
    std::cout << "boundary contracts passed\n";
} catch (const std::exception& e) { std::cerr << e.what() << '\n'; return 1; }
