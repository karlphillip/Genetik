#include "quadratic_polynomial_api.hpp"

genetik_quadratic_audit::Result quadraticFromSecondTranslationUnit(const RegressionProblem& problem,
                                                                   const ExpressionGrammar& grammar) {
    genetik_quadratic_audit::Config config;
    config.allowOneSharedFactor = false;
    return genetik_quadratic_audit::fitQuadraticPolynomial(problem, grammar, config);
}
