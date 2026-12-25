#pragma once
#include <Regression.hpp>
#include <cstddef>
#include <memory>
#include <optional>

// Experimental benchmark contract. Deliberately separate from Genetik's headers.
namespace nonlinear_probe {
enum class Status {
    accepted, invalidOptions, unsupportedProblem, inputRange, deficientDesign,
    budget, noCandidate, domain, residual
};
enum class Stage { none, original, zeroIntercept, intercept };

struct Options {
    // Relative training residual ||prediction-y||_2 / ||y||_2.
    double maxRelativeResidual = 1e-12;
    // Admission ceilings. Reject before fitting if the full bound will not fit.
    std::size_t maxPairVisits = 599352;
    std::size_t maxFitLossAttempts = 1536;
};
struct Work {
    std::size_t pairVisits{}, starts{}, fitLossAttempts{};
    std::size_t projectionChecks{}, rejectedProjections{}, maxFeatures{};
};
struct Outcome {
    Status status = Status::noCandidate;
    Stage stage = Stage::none;
    std::optional<Expression> expression;
    std::optional<double> trainingMse;
    std::optional<double> relativeResidual;
    Work work;
    bool accepted() const noexcept { return status == Status::accepted; }
};

[[nodiscard]] Outcome fitPair(const std::shared_ptr<const RegressionProblem>& problem,
                              Options options = {});
const char* name(Status status) noexcept;
} // namespace nonlinear_probe
