#include <GuardedCoefficientRefinement.hpp>
#include <ExpressionParsing.hpp>

#include <string_view>
#include <vector>

const char* guarded_refinement_peer(GuardedCoefficientRefinementReason reason);

bool guarded_coefficient_refinement_check() {
    std::vector<RegressionRow> rows;
    for (int i = -64; i < 64; ++i) {
        const double x = i / 64.;
        rows.push_back({{x, 0, 0}, 0.5 * x});
    }
    const ExpressionGrammar grammar;
    const auto fit =
        refineCoefficientsWithGuard(RegressionProblem(rows), parseExpression("0.48*x0", 3),
                                    GuardedCoefficientRefinementConfig(grammar));
    return std::string_view(guarded_refinement_peer(fit.reason)) == "refined" && fit.refined() &&
           fit.replacementExpression()->sameRepresentation(parseExpression("0.5*x0", 3));
}
