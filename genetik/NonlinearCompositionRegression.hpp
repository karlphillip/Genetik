#pragma once
// Explicit bounded fitting for one fixed nonlinear composition family.
// This API does not invoke or alter symbolicRegression().
#include "Regression.hpp"
#include "ExpressionVariation.hpp"
#include "Execution.hpp"
#include "ConstantFitting.hpp"
#include "CoefficientReconstruction.hpp"

#include <cstddef>
#include <memory>
#include <optional>

// Strategy for the last, conditional fit after the ordinary eight starts.
enum class NonlinearCompositionFitPolicy {
    original,
    residualRankedProfiledRetry
};

enum class NonlinearCompositionFitReason {
    unsupported,
    invalidPolicy,
    invalidGrammar,
    inputRange,
    constantResponse,
    degenerateDesign,
    budget,
    cancelled,
    invalidCandidate,
    residualRejected,
    accepted
};

inline const char* nonlinearCompositionFitReasonName(NonlinearCompositionFitReason reason) noexcept {
    switch (reason) {
    case NonlinearCompositionFitReason::unsupported:
        return "unsupported";
    case NonlinearCompositionFitReason::invalidPolicy:
        return "invalid_policy";
    case NonlinearCompositionFitReason::invalidGrammar:
        return "invalid_grammar";
    case NonlinearCompositionFitReason::inputRange:
        return "input_range";
    case NonlinearCompositionFitReason::constantResponse:
        return "constant_response";
    case NonlinearCompositionFitReason::degenerateDesign:
        return "degenerate_design";
    case NonlinearCompositionFitReason::budget:
        return "budget";
    case NonlinearCompositionFitReason::cancelled:
        return "cancelled";
    case NonlinearCompositionFitReason::invalidCandidate:
        return "invalid_candidate";
    case NonlinearCompositionFitReason::residualRejected:
        return "residual_rejected";
    case NonlinearCompositionFitReason::accepted:
        return "accepted";
    }
    return "unknown";
}

struct NonlinearCompositionFitConfig {
    static constexpr std::size_t supportedVariables = 3;
    static constexpr std::size_t requiredTrainingRows = 128;
    static constexpr std::size_t maximumScreenVisits = 52'992;
    static constexpr std::size_t maximumStarts = 10;
    static constexpr std::size_t maximumLossAttemptsPerStart = 128;
    static constexpr std::size_t maximumCombinedLossAttempts = 1'152;
    static constexpr double admissionRelativeResidual = 1e-12;

    NonlinearCompositionFitPolicy policy =
        NonlinearCompositionFitPolicy::residualRankedProfiledRetry;
    // These are preflight ceilings for the fixed policy; values above the hard
    // algorithm limits do not increase search, fitting, or reconstruction work.
    std::size_t maxScreenVisits = maximumScreenVisits;
    std::size_t maxFitLossAttempts = maximumCombinedLossAttempts;
    std::size_t maxEstimatedScreenBytes = 2 * 1024 * 1024;
    std::size_t maxReconstructionUnits = maximumStarts * 4'000'000;
    std::size_t maxReconstructionEvaluations = maximumStarts * 100'000;
    // Borrowed for this synchronous call. Cancellation is cooperative.
    const ExecutionContext* cancellation = nullptr;
};

struct NonlinearCompositionFitWork {
    // Number of feature-pair screening visits charged by the fixed search.
    std::size_t screenVisits{};
    // Fitting starts entered, including a start interrupted before completion.
    std::size_t starts{};
    // Native training-loss attempts charged by entered starts, including the
    // last bounded callback of an interrupted fit.
    std::size_t fitLossAttempts{};
    // Coefficient-reconstruction prediction evaluations and deterministic work
    // units charged across all entered starts, including partial work.
    std::size_t reconstructionEvaluations{};
    std::size_t reconstructionUnits{};
    // Fixed modeled payload required by the screening phase. This is an
    // estimate, not a limit on all allocations or process memory.
    std::size_t estimatedScreeningWorkspaceBytes{};
};

struct NonlinearCompositionFitResult {
    NonlinearCompositionFitReason reason = NonlinearCompositionFitReason::unsupported;
    NonlinearCompositionFitWork work;
    std::optional<Expression> expression;
    std::optional<double> trainingMse;
    std::optional<double> relativeResidual;

    bool succeeded() const noexcept {
        return reason == NonlinearCompositionFitReason::accepted && expression.has_value();
    }
};

#include "detail/NonlinearCompositionRegressionImpl.hpp"

// Training-only, deterministic and explicitly invoked. It does not consume RNG
// state and does not start, modify, or fall back to evolutionary search.
[[nodiscard]] inline NonlinearCompositionFitResult
fitNonlinearComposition(const std::shared_ptr<const RegressionProblem>& problem,
                        const ExpressionGrammar& grammar,
                        NonlinearCompositionFitConfig config = {}) {
    NonlinearCompositionFitResult result;
    genetik_nonlinear_composition_detail::CompositionOptions options;
    options.maxScreenVisits = config.maxScreenVisits;
    options.maxFitLossAttempts = config.maxFitLossAttempts;
    options.cancellation = config.cancellation;
    options.maxEstimatedScreenBytes = config.maxEstimatedScreenBytes;
    options.maxReconstructionUnits = config.maxReconstructionUnits;
    options.maxReconstructionEvaluations = config.maxReconstructionEvaluations;

    genetik_nonlinear_composition_detail::CompositionPolicy policy;
    switch (config.policy) {
    case NonlinearCompositionFitPolicy::original:
        policy = genetik_nonlinear_composition_detail::CompositionPolicy::original;
        break;
    case NonlinearCompositionFitPolicy::residualRankedProfiledRetry:
        policy = genetik_nonlinear_composition_detail::CompositionPolicy::ranked;
        break;
    default:
        result.reason = NonlinearCompositionFitReason::invalidPolicy;
        return result;
    }

    const auto internal = genetik_nonlinear_composition_detail::composition_detail::invoke(
        problem, policy, options, grammar);
    result.reason = internal.status;
    result.work.screenVisits = internal.work.visits;
    result.work.starts = internal.work.starts;
    result.work.fitLossAttempts = internal.work.fitLossAttempts;
    result.work.reconstructionEvaluations = internal.work.reconstructionEvaluations;
    result.work.reconstructionUnits = internal.work.reconstructionUnits;
    result.work.estimatedScreeningWorkspaceBytes =
        genetik_nonlinear_composition_detail::CompositionPlan::estimatedScreenBytes();
    if (internal.winner) {
        const auto& score = internal.work.trials[*internal.winner].score;
        result.trainingMse = score.mse;
        result.relativeResidual = score.relative;
    }
    result.expression = internal.expression;
    return result;
}
