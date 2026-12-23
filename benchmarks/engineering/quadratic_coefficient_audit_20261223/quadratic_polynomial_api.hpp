#pragma once

// Engineering-only proposed API surface. This deliberately lives outside
// genetik/ and is not installed or exported by Genetik.
#include "quadratic_fitter.hpp"
#include <algorithm>
#include <cmath>
#include <string>

namespace genetik_quadratic_audit {

struct Config : genetik_quadratic_probe::Config {
    Config() { allowOneSharedFactor = false; }
};
using Result = genetik_quadratic_probe::Result;
using Decline = genetik_quadratic_probe::Decline;

// Fits the configured full degree <= 2 monomial family to the immutable
// training rows of a RegressionProblem. No held-out rows are accepted. The
// returned expression owns its nodes and is checked against both grammar and
// RegressionProblem expression limits before it is returned. Set
// allowOneSharedFactor=false for the primary, simpler support materializer.
// Bounds default to 64 MiB/100,000,000 work units, 10,000 rows, 8 variables,
// problem maxAbsConstant, and a 1e-12 normalized training SSE gate. A decline
// is explicit in Result::decline; it is not a search failure or exception.
inline Result fitQuadraticPolynomial(const RegressionProblem& training,
                                     const ExpressionGrammar& grammar,
                                     const Config& config = {}) {
    auto result = genetik_quadratic_probe::fit(training, grammar, config);
    if (training.objective().loss != RegressionLoss::MeanSquaredError) {
        result.detail = "unsupported_objective: direct quadratic fitting requires ordinary unweighted MSE";
    } else if (result.decline == Decline::GrammarOrExpressionLimit && !training.trainingRows().empty()) {
        const auto first = training.trainingRows().front().target;
        if (std::all_of(training.trainingRows().begin(), training.trainingRows().end(),
                        [first](const auto& row) { return row.target == first; }))
            result.detail = "constant_only_unsupported: the scale-normalized residual gate requires response variation";
    }
    return result;
}

} // namespace genetik_quadratic_audit
