#pragma once
#include "ExpressionVariation.hpp"
#include "ConstantFitting.hpp"
#include "GeneticAlgorithm.hpp"
#include "Population.hpp"
#include "SymbolicSelection.hpp"

#include <type_traits>
#include <functional>

// Optional snapshot of a committed search state. The callback receives the
// already-scored best-so-far member and committed population; it must not alter
// search state. Returning true requests cancellation at that committed
// boundary (including generation zero after initialization). The result keeps
// the incumbent and committed generation counters. The default empty callback
// preserves ordinary search behavior.
struct SymbolicRegressionSnapshot {
    std::uint64_t generation;
    ExpressionCandidate best;
    std::vector<ExpressionCandidate> committedCandidates;
    SymbolicRegressionSnapshot(std::uint64_t g, ExpressionCandidate b,
                               std::vector<ExpressionCandidate> candidates)
        : generation(g), best(std::move(b)), committedCandidates(std::move(candidates)) {}
};

struct InitialExpressionBatch {
    std::vector<Expression> expressions;
    std::uint64_t workUnits = 0;
    std::string status = "success", detail;
};
using InitialExpressionProvider =
    std::function<InitialExpressionBatch(const RegressionProblem&, std::size_t, std::uint64_t)>;

struct SymbolicRegressionConfig {
    std::size_t population = 128;
    std::uint32_t maxGenerationAttempts = 250;
    std::uint64_t maxEvaluations = 32128;
    std::size_t elites = 2;
    float crossoverRate = .9f, mutationRate = .35f;
    ExpressionGrammar grammar;
    std::optional<ConstantFitConfig> fitting; // disabled retains discrete mode
    std::uint64_t maxTrainingLossAttempts = std::numeric_limits<std::uint64_t>::max();
    double trainingLossThreshold = 0;
    std::uint64_t fitEveryGenerations=1; // positive; generation zero always eligible
    std::shared_ptr<RefinementDiagnostics> diagnostics; // optional, fresh bounded observer
    enum class SelectionStrategy { PredictionLoss, ComplexityPenalty, Pareto };
    SelectionStrategy selectionStrategy = SelectionStrategy::PredictionLoss;
    double complexityPenalty = 0.0;
    ExpressionComplexityCosts complexityCosts{};
    std::uint64_t maximumParetoComparisons = 10'000'000;
    std::size_t maximumParetoEstimatedMemoryBytes = 64 * 1024 * 1024;
    std::size_t maximumParetoFrontier = 64;
    // Optional finite minimization vector. Its size is capped and configured
    // complexity remains an additional Pareto dimension.
    std::function<std::vector<double>(const Expression&, const RegressionProblem&)>
        paretoObjectives;
    std::size_t maximumParetoObjectives = 4;
    std::size_t initialExpressionSlots = 0;
    std::uint64_t maximumInitializerWorkUnits = 0;
    std::function<bool(const SymbolicRegressionSnapshot&)> generationSnapshot;
};
enum class SearchStop {
    ExactTrainingFit,
    GenerationLimit,
    EvaluationBudget,
    NoViableCandidates,
    TrainingLossThreshold,
    Cancelled,
    SelectionResourceLimit
};
inline const char* searchStopName(SearchStop stop) {
    switch (stop) {
    case SearchStop::Cancelled: return "cancelled";
    case SearchStop::TrainingLossThreshold: return "training_loss_threshold";
    case SearchStop::ExactTrainingFit: return "exact_training_fit";
    case SearchStop::GenerationLimit: return "generation_limit";
    case SearchStop::EvaluationBudget: return "evaluation_budget";
    case SearchStop::NoViableCandidates: return "no_viable_candidates";
    case SearchStop::SelectionResourceLimit:
        return "selection_resource_limit";
    }
    throw std::logic_error("unknown search stop");
}
struct SymbolicParetoPoint {
    ExpressionCandidate candidate;
    double predictionLoss;
    std::size_t structuralComplexity;
    long double configuredComplexity = 0.0L;
    std::vector<double> objectives;
};
struct SymbolicRegressionResult {
    std::optional<ExpressionCandidate> best;
    std::optional<double> initialBestMSE;
    std::optional<double> initialBestObjective;
    std::optional<std::uint64_t> bestGeneration;
    std::uint64_t attemptedGenerations = 0, publishedGenerations = 0, candidateEvaluations = 0;
    VariationStatistics variation;
    TrainingWork trainingWork;
    RegressionSupplementalWork supplementalWork;
    LMWork optimizerWork;
    RankSelectionWork rankSelectionWork{};
    PreparationStatistics preparationWork;
    std::uint64_t initializerWorkUnits = 0;
    std::string initializerStatus = "disabled", initializerDetail;
    TrainingWork initialWork;
    std::vector<std::string> preparedInitialExpressions;
    std::vector<Fitness> preparedInitialFitness;
    std::uint64_t unpublishedLossAttempts=0,unpublishedRowAttempts=0,unpublishedCandidateRequests=0;
    std::optional<double> rawInitialBestMSE;
    std::optional<double> rawInitialBestObjective;
    std::vector<std::string> rawInitialExpressions; // exact pre-refinement audit, in slot order
    struct Improvement { std::uint64_t lossAttempts, generation; double mse; };
    std::vector<Improvement> improvements; // committed best only, at publication boundaries
    struct ObjectiveImprovement {
        std::uint64_t lossAttempts, generation;
        double value;
    };
    std::vector<ObjectiveImprovement> objectiveImprovements;
    SearchStop stoppingReason = SearchStop::GenerationLimit;
    std::optional<long double> bestSelectionScore;
    std::optional<long double> bestConfiguredComplexity;
    ParetoSelectionWork paretoWork;
    std::vector<SymbolicParetoPoint> paretoFrontier;
    RankAwareFallbackStatistics rankAwareFallbackWork;
};

namespace genetik_detail {
template <class Variation, class Ordering>
inline SymbolicRegressionResult runSymbolicSearch(
    std::shared_ptr<const RegressionProblem> problem, const SymbolicRegressionConfig& config,
    RandomContext& random, std::shared_ptr<TrainingObjective> objective,
    std::shared_ptr<ConstantRefinement> preparation, Variation variation, Ordering ordering,
    ParetoSelectionWork* paretoWork, const InitialExpressionBatch* initialBatch = nullptr) {
    (void)problem;
    SymbolicRegressionResult result;
    if (initialBatch) {
        result.initializerWorkUnits = initialBatch->workUnits;
        result.initializerStatus = initialBatch->status;
        result.initializerDetail = initialBatch->detail;
    }
    if (config.maxEvaluations < config.population || config.maxTrainingLossAttempts < config.population) {
        result.stoppingReason = SearchStop::EvaluationBudget; return result;
    }
    std::vector<ExpressionCandidate> initial;
    initial.reserve(config.population);
    {
    genetik_detail::ScopedTiming timer(config.diagnostics ? &config.diagnostics->generationSeconds:nullptr);
    for (std::size_t i = 0; i < config.population; ++i) {
        if (initialBatch && i < config.initialExpressionSlots &&
            i < initialBatch->expressions.size()) {
            if constexpr (requires { variation.initializeFrom(initialBatch->expressions[i]); })
                initial.push_back(variation.initializeFrom(initialBatch->expressions[i]));
            else
                throw std::invalid_argument(
                    "initial expressions require an expression variation policy");
        } else
            initial.push_back(variation.initialize(random.engine()));
        result.rawInitialExpressions.push_back(initial.back().text());
    }
    }
    using P = Population<ExpressionCandidate, Ordering>;
    // Recognize only the explicit allowance stop, through the engine's nested context.
    const auto budgetFailure = [](std::exception_ptr error) {
        while (error) {
            try { std::rethrow_exception(error); }
            catch (const TrainingLossBudgetExceeded&) { return true; }
            catch (const std::exception& e) {
                const auto* nested = dynamic_cast<const std::nested_exception*>(&e);
                error = nested ? nested->nested_ptr() : std::exception_ptr{};
            }
            catch (...) { return false; }
        }
        return false;
    };
    const auto selectionLimitFailure = [](std::exception_ptr error) {
        while (error) {
            try {
                std::rethrow_exception(error);
            } catch (const ParetoSelectionLimitExceeded&) {
                return true;
            } catch (const std::exception& e) {
                const auto* nested = dynamic_cast<const std::nested_exception*>(&e);
                error = nested ? nested->nested_ptr() : std::exception_ptr{};
            } catch (...) {
                return false;
            }
        }
        return false;
    };
    std::unique_ptr<P> storage;
    try {
        genetik_detail::ScopedTiming timer(config.diagnostics ? &config.diagnostics->generationSeconds:nullptr);
        storage = std::make_unique<P>(initial, random, ObjectiveDirection::Minimize,
                                      static_cast<bool>(config.diagnostics), ordering);
    }
    catch (...) {
        const auto failure=std::current_exception();
        if (!budgetFailure(failure) && !selectionLimitFailure(failure) &&
            !isEvaluationCancelled(failure))
            throw;
        result.stoppingReason = budgetFailure(failure) ? SearchStop::EvaluationBudget
                                : selectionLimitFailure(failure)
                                    ? SearchStop::SelectionResourceLimit
                                    : SearchStop::Cancelled;
        result.candidateEvaluations = random.evaluationAttempts(); result.trainingWork = objective->work();
        result.initialWork=result.trainingWork;
        result.variation = variation.statistics();
        result.rawInitialBestObjective = preparation->rawInitialBest;
        if (problem->objective().loss == RegressionLoss::MeanSquaredError)
            result.rawInitialBestMSE = preparation->rawInitialBest;
        result.preparationWork=preparation->statistics();
        result.rankAwareFallbackWork = preparation->rankAwareFallbackStatistics();
        result.rankSelectionWork = preparation->rankSelectionWork();
        result.unpublishedLossAttempts=result.trainingWork.lossAttempts;
        result.unpublishedRowAttempts=result.trainingWork.rowAttempts;
        result.unpublishedCandidateRequests=result.candidateEvaluations;
        if (paretoWork)
            result.paretoWork = *paretoWork;
        return result; // no initial generation committed
    }
    auto& population = *storage;
    preparation->initializing = false;
    result.initialWork=objective->work();
    if(population.generation()) {
        const auto prepared=population.creatures(); // retain detached snapshot through iteration in C++20
        for(const auto& candidate:*prepared) {
            result.preparedInitialExpressions.push_back(candidate.text());
            result.preparedInitialFitness.push_back(candidate.evaluation());
        }
    }
    auto committedLosses=population.generation() ? objective->work().lossAttempts:0;
    auto committedRows=population.generation() ? objective->work().rowAttempts:0;
    auto committedRequests=population.generation() ? random.evaluationAttempts():0;
    result.rawInitialBestObjective = preparation->rawInitialBest;
    if (problem->objective().loss == RegressionLoss::MeanSquaredError)
        result.rawInitialBestMSE = preparation->rawInitialBest;
    GeneticAlgorithm<P, ExpressionCandidate, Variation> ga(config.crossoverRate, config.mutationRate,
                                                                    random, std::move(variation), config.elites);
    if (population.bestSeen()) {
        result.initialBestObjective = population.bestSeen()->fitness();
        result.objectiveImprovements.push_back(
            {objective->work().lossAttempts, 0, *result.initialBestObjective});
        if (problem->objective().loss == RegressionLoss::MeanSquaredError) {
            result.initialBestMSE = population.bestSeen()->fitness();
            result.improvements.push_back(
                {objective->work().lossAttempts, 0, *result.initialBestMSE});
        }
    }
    auto previous = population.bestSeen();
    const auto publishSnapshot = [&] {
        if (!config.generationSnapshot)
            return false;
        const auto best = population.bestSeen();
        if (!best)
            return false;
        SymbolicRegressionSnapshot snapshot(population.generation().value_or(0), *best,
                                            population.selectionView());
        return config.generationSnapshot(snapshot);
    };
    const bool stopAfterInitial = publishSnapshot();
    if (stopAfterInitial)
        result.stoppingReason = SearchStop::Cancelled;
    for (; !stopAfterInitial;) {
        const auto best = population.bestSeen();
        if (!best) { result.stoppingReason = SearchStop::NoViableCandidates; break; }
        if (best->fitness() <= config.trainingLossThreshold) {
            result.stoppingReason = config.trainingLossThreshold == 0 ? SearchStop::ExactTrainingFit : SearchStop::TrainingLossThreshold;
            break;
        }
        if (ga.attempts() >= config.maxGenerationAttempts) { result.stoppingReason = SearchStop::GenerationLimit; break; }
        if (config.maxEvaluations - random.evaluationAttempts() < config.population || objective->remaining() < config.population) {
            result.stoppingReason = SearchStop::EvaluationBudget; break;
        }
        try {
            genetik_detail::ScopedTiming timer(config.diagnostics ? &config.diagnostics->generationSeconds:nullptr);
            if (ga.evolve(population) == GenerationOutcome::NoViableCandidates) {
                result.stoppingReason = SearchStop::NoViableCandidates; break;
            }
        } catch (...) {
            const auto failure=std::current_exception();
            if (!budgetFailure(failure) && !selectionLimitFailure(failure) &&
                !isEvaluationCancelled(failure))
                throw;
            result.stoppingReason = budgetFailure(failure) ? SearchStop::EvaluationBudget
                                    : selectionLimitFailure(failure)
                                        ? SearchStop::SelectionResourceLimit
                                        : SearchStop::Cancelled;
            break;
        }
        committedLosses=objective->work().lossAttempts;committedRows=objective->work().rowAttempts;
        committedRequests=random.evaluationAttempts();
        const auto current = population.bestSeen();
        if (current && (!previous || current->text() != previous->text() ||
                        current->fitness() != previous->fitness())) {
            result.objectiveImprovements.push_back(
                {objective->work().lossAttempts, *population.generation(), current->fitness()});
            if (problem->objective().loss == RegressionLoss::MeanSquaredError)
                result.improvements.push_back(
                    {objective->work().lossAttempts, *population.generation(), current->fitness()});
        }
        previous = current;
        if (publishSnapshot()) {
            result.stoppingReason = SearchStop::Cancelled;
            break;
        }
    }
    result.best = population.bestSeen(); result.bestGeneration = population.bestGeneration();
    if (result.best)
        result.bestConfiguredComplexity =
            configuredExpressionComplexity(result.best->expression(), config.complexityCosts);
    result.attemptedGenerations = ga.attempts(); result.publishedGenerations = ga.evolutions();
    result.trainingWork = objective->work();
    result.supplementalWork=objective->supplementalWork();
    result.optimizerWork=preparation->optimizerWork();
    result.preparationWork=preparation->statistics();
    result.rankAwareFallbackWork = preparation->rankAwareFallbackStatistics();
    result.rankSelectionWork = preparation->rankSelectionWork();
    result.unpublishedLossAttempts=result.trainingWork.lossAttempts-committedLosses;
    result.unpublishedRowAttempts=result.trainingWork.rowAttempts-committedRows;
    result.unpublishedCandidateRequests=random.evaluationAttempts()-committedRequests;
    if(config.diagnostics)config.diagnostics->publicationSeconds=population.publicationSeconds();
    result.candidateEvaluations = random.evaluationAttempts(); result.variation = ga.variation().statistics();
    if (paretoWork)
        result.paretoWork = *paretoWork;
    if (result.best) {
        if constexpr (std::is_same_v<Ordering, ComplexityPenaltyOrdering>)
            result.bestSelectionScore = ordering.selectionScore(*result.best);
    }
    if constexpr (std::is_same_v<Ordering, ParetoRegressionOrdering>) {
        if (population.generation()) {
            try {
                auto frontier =
                    ordering.frontier(population.selectionView(), config.maximumParetoFrontier);
                result.paretoFrontier.reserve(frontier.size());
                for (const auto& candidate : frontier)
                    result.paretoFrontier.push_back(
                        {candidate, candidate.fitness(), candidate.expression().nodeCount(),
                         configuredExpressionComplexity(candidate.expression(),
                                                        config.complexityCosts),
                         ordering.objectiveValues(candidate)});
            } catch (const ParetoSelectionLimitExceeded&) {
                result.stoppingReason = SearchStop::SelectionResourceLimit;
            }
        }
        if (paretoWork)
            result.paretoWork = *paretoWork;
    }
    return result;
}

template <class Variation>
inline SymbolicRegressionResult
runSymbolicSearch(std::shared_ptr<const RegressionProblem> problem,
                  const SymbolicRegressionConfig& config, RandomContext& random,
                  std::shared_ptr<TrainingObjective> objective,
                  std::shared_ptr<ConstantRefinement> preparation, Variation variation) {
    return runSymbolicSearch(std::move(problem), config, random, std::move(objective),
                             std::move(preparation), std::move(variation), RegressionOrdering{},
                             nullptr);
}
}

// Ordinary configuration retains the original construction and random draw order.
inline SymbolicRegressionResult
symbolicRegression(std::shared_ptr<const RegressionProblem> problem,
                   const SymbolicRegressionConfig& config, RandomContext& random,
                   std::shared_ptr<TrainingObjective> objective = {},
                   InitialExpressionProvider initialProvider = {}) {
    if (random.evaluationAttempts() != 0) throw std::invalid_argument("symbolic search requires a fresh run context");
    if (config.fitEveryGenerations == 0 || config.population == 0 ||
        config.population > std::numeric_limits<unsigned int>::max() ||
        config.elites >= config.population || !std::isfinite(config.crossoverRate) ||
        !std::isfinite(config.mutationRate) || config.crossoverRate < 0 ||
        config.crossoverRate > 1 || config.mutationRate < 0 || config.mutationRate > 1 ||
        !std::isfinite(config.trainingLossThreshold) || config.trainingLossThreshold < 0 ||
        !std::isfinite(config.complexityPenalty) || config.complexityPenalty < 0 ||
        (config.selectionStrategy == SymbolicRegressionConfig::SelectionStrategy::Pareto &&
         (!config.maximumParetoComparisons || !config.maximumParetoEstimatedMemoryBytes ||
          !config.maximumParetoFrontier)) ||
        (config.paretoObjectives &&
         (!config.maximumParetoObjectives || config.maximumParetoObjectives > 4)) ||
        (config.paretoObjectives &&
         config.selectionStrategy != SymbolicRegressionConfig::SelectionStrategy::Pareto))
        throw std::invalid_argument("invalid symbolic search configuration");
    config.complexityCosts.validate();
    if (config.initialExpressionSlots > std::min<std::size_t>(8, config.population / 4) ||
        (config.initialExpressionSlots &&
         (!initialProvider || !config.maximumInitializerWorkUnits)) ||
        (!config.initialExpressionSlots && initialProvider))
        throw std::invalid_argument(
            "initializer requires reserved slots and a positive work allowance");
    if (!objective) objective = std::make_shared<TrainingObjective>(problem, config.maxTrainingLossAttempts,config.diagnostics);
    if (objective->problem() != problem || objective->maximum() != config.maxTrainingLossAttempts || objective->diagnostics()!=config.diagnostics ||
        objective->work() != TrainingWork{})
        throw std::invalid_argument("symbolic search requires a fresh objective with matching problem and loss allowance");
    if(random.execution().requested()>1 && (!objective->parallelEvaluationSafe() || config.diagnostics))
        throw std::invalid_argument("parallel search requires independent objective factories and no detailed refinement diagnostics");
    if (random.execution().requested() > 1 && config.fitting &&
        (config.fitting->rankAware || config.fitting->rankAwareFallback))
        throw std::invalid_argument(
            "rank-aware refinement currently requires serial candidate preparation");
    if(random.execution().requested()>1)(void)objective->forkParallel(random.execution()); // validate factory before initialization
    auto preparation = std::make_shared<ConstantRefinement>(objective, config.fitting,config.fitEveryGenerations);
    ExpressionVariation variation(problem, config.grammar, preparation);
    InitialExpressionBatch initialBatch;
    const InitialExpressionBatch* batch = nullptr;
    if (config.maxEvaluations < config.population ||
        config.maxTrainingLossAttempts < config.population) {
        SymbolicRegressionResult stopped;
        stopped.stoppingReason = SearchStop::EvaluationBudget;
        return stopped;
    }
    if (initialProvider) {
        initialBatch = initialProvider(*problem, config.initialExpressionSlots,
                                       config.maximumInitializerWorkUnits);
        if (initialBatch.workUnits > config.maximumInitializerWorkUnits ||
            initialBatch.expressions.size() > config.initialExpressionSlots ||
            (!initialBatch.expressions.empty() && initialBatch.workUnits == 0) ||
            initialBatch.status.empty())
            throw std::invalid_argument("initializer exceeded its declared budget or slot count");
        batch = &initialBatch;
    }
    switch (config.selectionStrategy) {
    case SymbolicRegressionConfig::SelectionStrategy::PredictionLoss:
        return genetik_detail::runSymbolicSearch(
            problem, config, random, objective, preparation, std::move(variation),
            ConfiguredRegressionOrdering(config.complexityCosts), nullptr, batch);
    case SymbolicRegressionConfig::SelectionStrategy::ComplexityPenalty:
        return genetik_detail::runSymbolicSearch(
            problem, config, random, objective, preparation, std::move(variation),
            ComplexityPenaltyOrdering(config.complexityPenalty, config.complexityCosts), nullptr,
            batch);
    case SymbolicRegressionConfig::SelectionStrategy::Pareto: {
        ParetoSelectionWork work;
        ParetoRegressionOrdering ordering(config.maximumParetoComparisons,
                                          config.maximumParetoEstimatedMemoryBytes, work,
                                          config.complexityCosts, problem, config.paretoObjectives,
                                          config.maximumParetoObjectives);
        return genetik_detail::runSymbolicSearch(problem, config, random, objective, preparation,
                                                 std::move(variation), std::move(ordering), &work,
                                                 batch);
    }
    }
    throw std::invalid_argument("unknown symbolic selection strategy");
}
