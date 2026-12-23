#include "quadratic_polynomial_api.hpp"

#include <iomanip>
#include <iostream>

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
    genetik_quadratic_audit::Config config;
    const auto result = genetik_quadratic_audit::fitQuadraticPolynomial(*problem, grammar, config);
    if (!result.expression) {
        std::cerr << "quadratic fit declined: " << genetik_quadratic_probe::declineName(result.decline)
                  << " (" << result.detail << ")\n";
        return 2;
    }
    std::cout << std::setprecision(17) << result.expression->toString() << "\n"
              << "nodes=" << result.nodes << " depth=" << result.depth
              << " normalized_training_sse=" << result.normalizedTrainingSse
              << " work_units=" << result.workUnits << "\n";
}
