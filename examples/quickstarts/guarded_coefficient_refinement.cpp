#include <GuardedCoefficientRefinement.hpp>
#include <ExpressionParsing.hpp>

#include <iostream>
#include <vector>

int main() {
    // The target values here are deliberately noiseless.
    std::vector<RegressionRow> rows;
    for (int i = -64; i < 64; ++i) {
        const double x = i / 64.0;
        rows.push_back({{x, x * x, -x}, 0.5 * x + 0.25});
    }
    const RegressionProblem training(rows);
    const auto incumbent = parseExpression("0.49999999999*x0+0.25000000001", 3);
    const ExpressionGrammar grammar;
    const GuardedCoefficientRefinementConfig options{grammar};
    const auto result = refineCoefficientsWithGuard(training, incumbent, options);
    const auto* replacement = result.replacementExpression();
    const auto& model = replacement ? *replacement : incumbent;
    std::cout << guardedCoefficientRefinementReasonName(result.reason) << " " << model.toString()
              << " (" << result.work.evaluations() << " row evaluations)\n";
    return result.refined() ? 0 : 1;
}
