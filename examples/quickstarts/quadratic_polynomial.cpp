#include <QuadraticPolynomialRegression.hpp>

#include <iomanip>
#include <iostream>
#include <vector>

int main() {
    std::vector<RegressionRow> rows;
    for (int i = -4; i <= 4; ++i) {
        for (int j = -3; j <= 3; ++j) {
            const double x = static_cast<double>(i) / 4.0;
            const double z = static_cast<double>(j) / 3.0;
            rows.push_back({{x, z}, 0.75 + 0.5 * x - 0.25 * z + 0.625 * x * x - 0.375 * x * z});
        }
    }

    const auto problem = RegressionProblem::create(std::move(rows), {31, 6, 2.0});
    ExpressionGrammar grammar;
    grammar.operators = {ExpressionKind::Add, ExpressionKind::Multiply};
    grammar.constants = {-1.0, 0.0, 1.0};

    const auto fit = fitQuadraticPolynomial(*problem, grammar);
    if (!fit.succeeded()) {
        std::cerr << "quadratic fit declined: " << quadraticPolynomialFitReasonName(fit.reason)
                  << '\n';
        return 2;
    }

    const auto score = problem->measure(*fit.expression);
    if (score.loss.state() != FitnessState::Valid)
        return 3;
    std::cout << std::setprecision(17) << fit.expression->toString() << '\n'
              << "training_mse=" << score.loss.score()
              << " normalized_training_sse=" << fit.normalizedTrainingSse << " nodes=" << fit.nodes
              << " depth=" << fit.depth << " work_units=" << fit.workUnits << '\n';
    std::cout << "This fits only when the caller explicitly requests a degree-at-most-two model.\n";
}
