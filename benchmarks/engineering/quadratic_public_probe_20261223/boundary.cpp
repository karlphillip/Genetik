#include <quadratic_fitter.hpp>
#include <iostream>
#include <iomanip>
#include <stdexcept>

namespace q = genetik_quadratic_probe;
int main() {
    ExpressionGrammar g;
    g.operators = {ExpressionKind::Add, ExpressionKind::Multiply};
    std::cout << std::setprecision(17)
              << "case\tstatus\twork\tdepth\tlimit\tprediction_at_2\ttarget_at_2\ttraining_normalized_sse\n";
    int failures = 0;
    auto run = [&](const char* name, ExpressionLimits limits, auto function, q::Decline expected,
                   std::uint64_t cap = 100000000, bool repeat = false, bool factor = false,
                   RegressionLoss loss = RegressionLoss::MeanSquaredError, bool preflight = false) {
        std::vector<RegressionRow> rows;
        for (int i = 0; i < 120; ++i) {
            double x = repeat ? (i % 3) - 1.0 : (2.0 * i - 119) / 119;
            rows.push_back({{x}, function(x)});
        }
        RegressionProblem problem(rows, limits, loss);
        q::Config cfg;
        cfg.maximumWorkUnits = cap;
        std::cout << name << '\t';
        try {
            auto r = q::fit(problem, g, cfg);
            std::cout << q::declineName(r.decline) << '\t' << r.workUnits;
            bool ok = r.decline == expected && r.workUnits <= cap &&
                      (preflight ? r.workUnits == 0 : r.workUnits >= rows.size()) &&
                      r.expression.has_value() == (expected == q::Decline::None);
            if (r.expression) {
                auto& e = *r.expression;
                std::vector<double> x{2.0};
                std::cout << '\t' << e.depth() << '\t' << e.limits().maxDepth << '\t'
                          << e.evaluate(x).value() << '\t' << function(2.0) << '\t' << r.normalizedTrainingSse;
                ok = ok && e.limits().maxDepth == limits.maxDepth && e.depth() <= limits.maxDepth &&
                     (!factor || r.factored);
            } else std::cout << "\t-\t-\t-\t-\t-";
            if (!ok) ++failures;
        } catch (const std::exception& e) {
            std::cout << "exception " << e.what() << "\t-\t-\t-\t-\t-\t-";
            ++failures;
        }
        std::cout << '\n';
    };
    auto square = [](double x) { return x * x; };
    run("depth", {31,2,2}, square, q::Decline::GrammarOrExpressionLimit);
    run("factor", {7,4,2}, [](double x) { return x + x*x; }, q::Decline::None, 100000000, false, true);
    run("zero", {31,6,2}, [](double) { return 0.; }, q::Decline::UnstableScore);
    run("spent", {31,6,2}, square, q::Decline::ResourceLimit, 120);
    run("aliased_cubic", {31,6,2}, [](double x) { return x*x*x; }, q::Decline::None, 100000000, true);
    run("weak_cubic", {31,6,2}, [](double x) { return x+1e-7*x*x*x; }, q::Decline::None);
    run("arithmetic", {31,6,2,1}, square, q::Decline::GrammarOrExpressionLimit);
    run("small_constants", {31,6,.5}, [](double x) { return .25*x; },
        q::Decline::GrammarOrExpressionLimit, 100000000, false, false, RegressionLoss::MeanSquaredError, true);
    run("mae", {31,6,2}, square, q::Decline::InvalidInput, 100000000, false, false,
        RegressionLoss::MeanAbsoluteError, true);
    std::cerr << "contract failures " << failures << '\n';
    return failures ? 1 : 0;
}
