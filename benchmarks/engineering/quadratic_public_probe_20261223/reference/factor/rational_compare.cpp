#include "quadratic_fitter.hpp"
#include <MultivariateRationalFunctionRegression.hpp>

#include <cmath>
#include <iostream>
#include <random>

int main() {
    std::mt19937_64 rng(20261223);
    std::uniform_real_distribution<double> u(-1.0, 1.0);
    std::vector<RegressionRow> rows;
    std::vector<genetik::multivariate_rational::Observation> rationalRows;
    for (std::size_t i = 0; i < 256; ++i) {
        const double x = u(rng), y = u(rng);
        const double target = 0.1 + 0.3*x + 0.25*x*x;
        rows.push_back({{x,y}, target});
        rationalRows.push_back({x,y,target});
    }
    RegressionProblem problem(rows, {31,8,2});
    ExpressionGrammar grammar; grammar.operators={ExpressionKind::Add,ExpressionKind::Multiply};
    const auto quadratic = genetik_quadratic_probe::fit(problem, grammar);
    genetik::multivariate_rational::Config config;
    config.maximumNumeratorDegree=2; config.maximumDenominatorDegree=0;
    config.maximumAbsoluteCoefficient=2; config.expressionLimits={31,8,2};
    config.maximumArithmeticOperations=100'000'000;
    config.maximumLinearAlgebraOperations=1'000'000'000;
    const auto rational=genetik::multivariate_rational::fit(rationalRows,config);
    if (!quadratic.expression || rational.status!=genetik::multivariate_rational::Status::Success || !rational.selected) {
        std::cerr << "equivalent polynomial fit unavailable; quadratic="
                  << genetik_quadratic_probe::declineName(quadratic.decline)
                  << " rational=" << genetik::multivariate_rational::statusName(rational.status)
                  << " detail=" << rational.detail << '\n';
        return 1;
    }
    const auto& model=rational.models[*rational.selected];
    long double qSse=0, rSse=0;
    for (const auto& row: rows) {
        const auto q=quadratic.expression->evaluate(row.inputs);
        const auto r=model.expression.evaluate(row.inputs);
        if (!q.valid() || !r.valid()) return 2;
        const long double qe=q.value()-row.target, re=r.value()-row.target;
        qSse+=qe*qe; rSse+=re*re;
    }
    std::cout << "quadratic_work_units=" << quadratic.workUnits
              << " quadratic_nodes=" << quadratic.nodes
              << " quadratic_mse=" << static_cast<double>(qSse/rows.size())
              << " rational_linear_ops=" << rational.linearAlgebraOperations
              << " rational_mse=" << static_cast<double>(rSse/rows.size())
              << " rational_nodes=" << model.expression.nodeCount() << '\n';
}
