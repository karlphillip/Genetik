#include <CoefficientReconstruction.hpp>

CoefficientReconstructionResult reconstructInPeer(const RegressionProblem& training,
                                                  const Expression& incumbent) {
    // All borrowed options, and the original call frame, expire on return.
    const ExpressionGrammar grammar;
    return reconstructCoefficients(training, incumbent,
                                   {CoefficientReconstructionPolicy::combined, grammar});
}
