#include <CoefficientReconstruction.hpp>

#include <cmath>
#include <iostream>
#include <vector>

int main() {
    // Training data and a previously fitted model with slightly perturbed literals.
    std::vector<RegressionRow> rows;
    for (int i = -8; i <= 8; ++i) {
        const double x = i / 8.0;
        rows.push_back({{x}, 0.625 * std::sin(0.5 * x)});
    }
    const RegressionProblem training(rows);
    const auto incumbent = parseExpression("0.625000000000003*sin(0.500000000000004*x0)", 1);
    ExpressionGrammar grammar;
    grammar.operators = {ExpressionKind::Multiply, ExpressionKind::Sin};
    const CoefficientReconstructionConfig options{CoefficientReconstructionPolicy::combined,
                                                  grammar};
    const auto result = reconstructCoefficients(training, incumbent, options);
    const auto* replacement = result.replacementExpression();
    const auto& model = replacement ? *replacement : incumbent;

    std::cout << coefficientReconstructionReasonName(result.reason) << '\n'
              << model.toString() << '\n'
              << "proposals=" << result.work.proposals
              << " evaluations=" << result.work.evaluations() << '\n';
    // This deterministic fixture has an exactly representable better model.
    return result.improved() && result.selected && result.selected->l2 == 0.0 &&
                   training.measure(model).loss == Fitness::valid(0.0)
               ? 0
               : 1;
}
