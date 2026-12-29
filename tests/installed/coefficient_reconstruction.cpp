#include <CoefficientReconstruction.hpp>

#include <string_view>

const char* coefficient_reconstruction_peer(CoefficientReconstructionReason reason);

bool coefficient_reconstruction_check() {
    const RegressionProblem training({{{-1.0}, -0.5}, {{1.0}, 0.5}});
    const auto start = parseExpression("0.500000000000004*x0", 1);
    const ExpressionGrammar grammar;
    const auto result = reconstructCoefficients(
        training, start, {CoefficientReconstructionPolicy::rational, grammar});
    const auto* model = result.replacementExpression();
    return std::string_view(coefficient_reconstruction_peer(result.reason)) == "improved" &&
           model && result.selected && result.selected->l2 == 0.0 &&
           training.measure(*model).loss == Fitness::valid(result.selected->mse);
}
