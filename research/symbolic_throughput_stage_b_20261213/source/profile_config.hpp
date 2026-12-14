#pragma once

#include "SymbolicRegression.hpp"

#include <memory>
#include <stdexcept>
#include <vector>

namespace throughput_profile {

struct ConfigurationOverrides {
    ExpressionLimits limits{31, 6, 8};
    ExpressionGrammar grammar{};
    ConstantFitConfig fitting = [] {
        ConstantFitConfig fit;
        fit.method = ConstantFitMethod::LevenbergMarquardt;
        fit.lower = -8;
        fit.upper = 8;
        fit.maxLossAttempts = 24;
        fit.levenbergMarquardt.maxIterations = 4;
        fit.levenbergMarquardt.maxObjectiveEvaluations = 8;
        fit.levenbergMarquardt.maxJacobianEvaluations = 4;
        fit.levenbergMarquardt.maxResiduals = 256;
        return fit;
    }();
    bool useFitting = true;
    std::uint32_t generations = 2;
};

struct Configuration {
    std::shared_ptr<const RegressionProblem> problem;
    SymbolicRegressionConfig search;
    std::shared_ptr<TrainingObjective> objective;
};

inline Configuration makeConfiguration(const std::vector<RegressionRow>& training,
                                        const ConfigurationOverrides& overrides = {},
                                        std::shared_ptr<RefinementDiagnostics> diagnostics = {}) {
    if (overrides.limits.maxNodes != 31 || overrides.limits.maxDepth != 6)
        throw std::invalid_argument("profiling node/depth limits differ from the frozen design");
    if (overrides.grammar.initialMaxDepth > overrides.limits.maxDepth ||
        overrides.grammar.mutationMaxDepth > overrides.limits.maxDepth)
        throw std::invalid_argument("profiling grammar depth exceeds expression limits");

    auto problem = RegressionProblem::create(training, overrides.limits);
    SymbolicRegressionConfig search;
    search.population = 128;
    search.elites = 2;
    if (overrides.generations == 0)
        throw std::invalid_argument("profiling generation count must be positive");
    search.maxGenerationAttempts = overrides.generations;
    search.maxEvaluations = 128 * (static_cast<std::uint64_t>(overrides.generations) + 1);
    search.maxTrainingLossAttempts = search.maxEvaluations * 32;
    search.trainingLossThreshold = 0;
    search.fitEveryGenerations = 1;
    search.grammar = overrides.grammar;
    if (overrides.useFitting) search.fitting = overrides.fitting;
    search.diagnostics = std::move(diagnostics);

    // Construct all search-side configuration objects without scoring a row.
    // This uses the same values subsequently passed to symbolicRegression.
    auto validationObjective = std::make_shared<TrainingObjective>(
        problem, search.maxTrainingLossAttempts);
    auto validationRefinement = std::make_shared<ConstantRefinement>(
        validationObjective, search.fitting, search.fitEveryGenerations);
    ExpressionVariation validationVariation(problem, search.grammar,
                                            validationRefinement);
    (void)validationVariation;
    if (validationObjective->work() != TrainingWork{})
        throw std::logic_error("configuration validation consumed training work");

    auto objective = std::make_shared<TrainingObjective>(
        problem, search.maxTrainingLossAttempts, search.diagnostics);
    return {std::move(problem), std::move(search), std::move(objective)};
}

} // namespace throughput_profile
