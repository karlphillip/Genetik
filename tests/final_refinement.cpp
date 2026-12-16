#include <SymbolicRegression.hpp>
#include <cmath>
#include <iostream>
#include <sstream>
#include <stdexcept>

static void check(bool value, const char* message) {
    if (!value)
        throw std::runtime_error(message);
}
static std::string rngState(RandomContext& random) {
    std::ostringstream out;
    out << random.engine();
    return out.str();
}
static Expression customUnary(const std::string& id) {
    CustomScalarOperator op{
        id,
        1,
        [](std::span<const double> args) { return std::optional<double>(args[0] + 1.0); },
        {}};
    const auto node = ExpressionNode::custom(std::move(op));
    const auto variable = ExpressionNode::variable(0);
    const std::array<ExpressionNode, 2> nodes{variable, node};
    return Expression(nodes, 1);
}
struct CancellationState {
    ExecutionContext* execution = nullptr;
};
class CancellingObjective final : public TrainingObjective {
public:
    CancellingObjective(std::shared_ptr<const RegressionProblem> problem, std::uint64_t maximum,
                        std::shared_ptr<CancellationState> state)
        : TrainingObjective(std::move(problem), maximum), state_(std::move(state)) {}

protected:
    RegressionMetrics compute(const Expression& expression) override {
        auto result = TrainingObjective::compute(expression);
        if (executionContext())
            state_->execution->requestStop();
        return result;
    }

private:
    std::shared_ptr<CancellationState> state_;
};
class FinalPhaseFailureObjective final : public TrainingObjective {
public:
    FinalPhaseFailureObjective(std::shared_ptr<const RegressionProblem> problem,
                               std::uint64_t maximum, std::uint64_t evolutionaryMaximum,
                               bool cancellation)
        : TrainingObjective(std::move(problem), maximum),
          evolutionaryMaximum_(evolutionaryMaximum), cancellation_(cancellation) {}

protected:
    RegressionMetrics compute(const Expression& expression) override {
        if (work().lossAttempts > evolutionaryMaximum_) {
            if (cancellation_) {
                if (executionContext())
                    const_cast<ExecutionContext*>(executionContext())->requestStop();
                throw EvaluationCancelled();
            }
            throw std::runtime_error("final refinement operational failure");
        }
        return TrainingObjective::compute(expression);
    }

private:
    std::uint64_t evolutionaryMaximum_;
    bool cancellation_;
};

int main() {
    try {
        std::vector<RegressionRow> rows;
        for (int i = 0; i < 17; ++i) {
            const double x = -1.0 + 2.0 * i / 16;
            rows.push_back({{x}, .7 * x + .3});
        }
        auto problem = RegressionProblem::create(rows, {31, 6, 2});
        SymbolicRegressionConfig config;
        config.population = 8;
        config.elites = 1;
        config.maxGenerationAttempts = 8;
        config.maxEvaluations = 72;
        config.maxTrainingLossAttempts = 512;
        config.grammar.initialMaxDepth = 3;
        config.grammar.operators = {ExpressionKind::Add, ExpressionKind::Subtract,
                                    ExpressionKind::Multiply};
        ConstantFitConfig evolutionFit;
        evolutionFit.lower = -2;
        evolutionFit.upper = 2;
        evolutionFit.maxSweeps = 2;
        evolutionFit.maxProposals = 12;
        evolutionFit.maxLossAttempts = 12;
        config.fitting = evolutionFit;

        RandomContext plainRandom(7721), plainRepeat(7721);
        const auto plain = symbolicRegression(problem, config, plainRandom);
        const auto plainAgain = symbolicRegression(problem, config, plainRepeat);
        check(plain.best && plainAgain.best && plain.best->text() == plainAgain.best->text() &&
                  plain.best->fitness() == plainAgain.best->fitness() &&
                  plain.trainingWork == plainAgain.trainingWork &&
                  rngState(plainRandom) == rngState(plainRepeat),
              "default search behavior remains deterministic");
        check(plain.finalRefinementWork.lossAttempts == 0,
              "default leaves final refinement disabled");

        config.finalRefinement.emplace();
        config.finalRefinement->maxLossAttempts = 96;
        config.finalRefinement->fitting.emplace();
        config.finalRefinement->fitting->lower = -2;
        config.finalRefinement->fitting->upper = 2;
        config.finalRefinement->fitting->initialStep = .5;
        config.finalRefinement->fitting->minimumStep = 1e-10;
        config.finalRefinement->fitting->maxSweeps = 128;
        config.finalRefinement->fitting->maxProposals = 8192;
        auto objective =
            std::make_shared<TrainingObjective>(problem, config.maxTrainingLossAttempts);
        RandomContext refinedRandom(7721), refinedRepeat(7721);
        const auto refined = symbolicRegression(problem, config, refinedRandom, objective);
        const auto repeated = symbolicRegression(problem, config, refinedRepeat);
        check(refined.best && repeated.best, "refined search retains a result");
        check(refined.finalRefinementWork.structures <= 3 &&
                  refined.finalRefinementWork.fittingStarts <= 3,
              "archive and fit starts stay bounded");
        check(refined.finalRefinementWork.lossAttempts <= 96 &&
                  refined.trainingWork.lossAttempts <= config.maxTrainingLossAttempts &&
                  refined.finalRefinementWork.lossAttempts <=
                      config.finalRefinement->maxLossAttempts,
              "combined loss work respects the configured allowance");
        check(refined.finalRefinementWork.incumbentFitness &&
                  refined.best->fitness() <= *refined.finalRefinementWork.incumbentFitness,
              "final refinement never discards the evolutionary incumbent by training loss");
        check(problem->measure(refined.best->expression()).loss.score() == refined.best->fitness(),
              "returned expression and fitness remain paired");
        check(refined.best->text() == repeated.best->text() &&
                  refined.best->fitness() == repeated.best->fitness() &&
                  refined.trainingWork == repeated.trainingWork &&
                  refined.finalRefinementWork.lossAttempts ==
                      repeated.finalRefinementWork.lossAttempts &&
                  rngState(refinedRandom) == rngState(refinedRepeat),
              "final refinement is deterministic and does not perturb the evolutionary RNG");
        auto reducedConfig = config;
        reducedConfig.finalRefinement.reset();
        reducedConfig.maxTrainingLossAttempts -= config.finalRefinement->maxLossAttempts;
        RandomContext reducedRandom(7721);
        const auto reduced = symbolicRegression(problem, reducedConfig, reducedRandom);
        check(refined.candidateEvaluations == reduced.candidateEvaluations &&
                  refined.attemptedGenerations == reduced.attemptedGenerations &&
                  refined.publishedGenerations == reduced.publishedGenerations &&
                  rngState(refinedRandom) == rngState(reducedRandom),
              "final refinement preserves the corresponding reduced-budget evolutionary run");
        check(objective->work() == refined.trainingWork,
              "caller objective receives combined accounting");

        std::vector<RegressionRow> exactRows;
        for (int i = 0; i < 17; ++i) {
            const double x = -1.0 + 2.0 * i / 16;
            exactRows.push_back({{x}, x});
        }
        auto exactProblem = RegressionProblem::create(exactRows, {31, 6, 2});
        auto exactConfig = config;
        exactConfig.initialExpressionSlots = 1;
        exactConfig.maximumInitializerWorkUnits = 1;
        exactConfig.maxTrainingLossAttempts = 512;
        InitialExpressionProvider exactProvider = [](const RegressionProblem&, std::size_t,
                                                     std::uint64_t) {
            return InitialExpressionBatch{{Expression::variable(0, 1)}, 1, "exact_fixture", {}};
        };
        RandomContext exactRandom(91);
        const auto exact =
            symbolicRegression(exactProblem, exactConfig, exactRandom, {}, exactProvider);
        check(exact.best && exact.best->fitness() == 0.0 &&
                  exact.finalRefinementWork.lossAttempts == 0 &&
                  exact.finalRefinementWork.fittingStarts == 0,
              "an exact zero-loss incumbent skips redundant final fitting");

        // Exhaust the evolutionary sub-budget inside an unpublished parallel
        // generation. Internal worker shutdown must not masquerade as caller
        // cancellation or suppress the reserved final fitting work.
        auto exhaustedConfig = config;
        exhaustedConfig.maxTrainingLossAttempts = 276;
        exhaustedConfig.finalRefinement->maxLossAttempts = 96;
        std::optional<SymbolicRegressionResult> serialBudgetResult;
        for (const unsigned threads : {1U, 2U, 4U}) {
            ExecutionContext execution({threads});
            RandomContext random(7721, execution);
            const auto result = symbolicRegression(problem, exhaustedConfig, random);
            check(result.stoppingReason == SearchStop::EvaluationBudget && result.best &&
                      result.candidateEvaluations == 72 &&
                      result.finalRefinementWork.lossAttempts == 65 &&
                      result.finalRefinementWork.fittingStarts > 0 &&
                      result.finalRefinementWork.incumbentFitness &&
                      *result.finalRefinementWork.incumbentFitness > 0.0 &&
                      result.best->fitness() < *result.finalRefinementWork.incumbentFitness,
                  "budget exhaustion preserves final refinement in serial and parallel searches");
            check(result.trainingWork.lossAttempts <= 276 &&
                      result.finalRefinementWork.lossAttempts <= 96 &&
                      problem->measure(result.best->expression()).loss.score() == result.best->fitness(),
                  "budget-exhausted refinement preserves accounting and expression/fitness pairing");
            if (threads == 1)
                serialBudgetResult = result;
            else
                check(serialBudgetResult && result.candidateEvaluations ==
                                                   serialBudgetResult->candidateEvaluations &&
                          result.best->text() == serialBudgetResult->best->text() &&
                          result.best->fitness() == serialBudgetResult->best->fitness() &&
                          result.finalRefinementWork.lossAttempts ==
                              serialBudgetResult->finalRefinementWork.lossAttempts &&
                          result.trainingWork.lossAttempts == serialBudgetResult->trainingWork.lossAttempts,
                      "parallel budget exhaustion matches the serial committed incumbent and refinement");
        }

        // A callback cancellation is a whole-search request, not permission to
        // spend the reserved allowance after evolution has stopped.
        auto cancelledConfig = config;
        cancelledConfig.generationSnapshot = [](const SymbolicRegressionSnapshot&) { return true; };
        for (const unsigned threads : {1U, 2U, 4U}) {
            ExecutionContext cancelledExecution({threads});
            RandomContext cancelledRandom(7721, cancelledExecution);
            const auto cancelled = symbolicRegression(problem, cancelledConfig, cancelledRandom);
            check(cancelled.stoppingReason == SearchStop::Cancelled && cancelled.best &&
                      cancelled.finalRefinementWork.lossAttempts == 0 &&
                      cancelled.finalRefinementWork.fittingStarts == 0,
                  "external cancellation before final refinement is respected at each supported thread count");
        }
        auto midCancelConfig = config;
        midCancelConfig.maxGenerationAttempts = 1;
        midCancelConfig.initialExpressionSlots = 1;
        midCancelConfig.maximumInitializerWorkUnits = 1;
        InitialExpressionProvider midCancelProvider = [](const RegressionProblem& p, std::size_t,
                                                         std::uint64_t) {
            const auto limits = p.limits();
            auto expression =
                Expression::binary(ExpressionKind::Add, Expression::variable(0, 1, limits),
                                   Expression::constant(.1, 1, limits), limits);
            return InitialExpressionBatch{{std::move(expression)}, 1, "cancel_fixture", {}};
        };
        auto cancelState = std::make_shared<CancellationState>();
        ExecutionContext cancelExecution;
        cancelState->execution = &cancelExecution;
        RandomContext midCancelRandom(7721, cancelExecution);
        auto cancellingObjective = std::make_shared<CancellingObjective>(
            problem, midCancelConfig.maxTrainingLossAttempts, cancelState);
        const auto midCancelled = symbolicRegression(problem, midCancelConfig, midCancelRandom,
                                                     cancellingObjective, midCancelProvider);
        check(midCancelled.stoppingReason == SearchStop::Cancelled &&
                  midCancelled.finalRefinementWork.cancelledStarts == 1 &&
                  midCancelled.finalRefinementWork.lossAttempts > 0,
              "execution cancellation interrupts a final fit and preserves counted work");

        auto nestedConfig = exhaustedConfig;
        auto nestedObjective = std::make_shared<FinalPhaseFailureObjective>(
            problem, nestedConfig.maxTrainingLossAttempts,
            nestedConfig.maxTrainingLossAttempts - nestedConfig.finalRefinement->maxLossAttempts,
            true);
        RandomContext nestedRandom(7721);
        const auto nestedCancelled = symbolicRegression(problem, nestedConfig, nestedRandom,
                                                        nestedObjective);
        check(nestedCancelled.stoppingReason == SearchStop::Cancelled && nestedCancelled.best &&
                  nestedCancelled.finalRefinementWork.cancelledStarts == 1 &&
                  nestedCancelled.finalRefinementWork.lossAttempts > 0 &&
                  nestedCancelled.trainingWork.lossAttempts <= nestedConfig.maxTrainingLossAttempts,
              "nested final-fit cancellation is classified and counted without losing the incumbent");
        auto operationalObjective = std::make_shared<FinalPhaseFailureObjective>(
            problem, nestedConfig.maxTrainingLossAttempts,
            nestedConfig.maxTrainingLossAttempts - nestedConfig.finalRefinement->maxLossAttempts,
            false);
        RandomContext operationalRandom(7721);
        bool operationalEscaped = false;
        try {
            (void)symbolicRegression(problem, nestedConfig, operationalRandom,
                                     operationalObjective);
        } catch (const std::runtime_error& error) {
            operationalEscaped = std::string(error.what()).find("training loss attempt") !=
                                 std::string::npos;
        }
        check(operationalEscaped, "operational final-fit failures continue to propagate");

        // Explicit per-fit cap wins alongside (and is further bounded by) the
        // deterministic per-structure slot and combined reserve.
        auto smallFit = config;
        smallFit.finalRefinement->fitting->maxLossAttempts = 1;
        RandomContext smallFitRandom(6);
        const auto smallFitResult = symbolicRegression(problem, smallFit, smallFitRandom);
        check(smallFitResult.finalRefinementWork.fittingStarts > 0,
              "one-attempt fit-limit fixture reaches final fitting");
        for (const auto& attempt : smallFitResult.finalRefinementWork.attempts)
            check(attempt.lossAttempts <= 1, "explicit one-attempt fit limit is respected");
        auto unequalFit = config;
        unequalFit.finalRefinement->maxLossAttempts = 30;
        unequalFit.finalRefinement->fitting->maxLossAttempts = 7;
        RandomContext unequalRandom(6);
        const auto unequal = symbolicRegression(problem, unequalFit, unequalRandom);
        check(unequal.finalRefinementWork.lossAttempts <= 21,
              "unequal per-fit and total reserve caps are respected");
        for (const auto& attempt : unequal.finalRefinementWork.attempts)
            check(attempt.lossAttempts <= 7, "per-fit cap is respected beneath the structure slot");
        auto exhausted = config;
        exhausted.finalRefinement->maxLossAttempts = 1;
        exhausted.finalRefinement->fitting->maxLossAttempts = 64;
        RandomContext exhaustedRandom(6);
        const auto exhaustedResult = symbolicRegression(problem, exhausted, exhaustedRandom);
        check(exhaustedResult.finalRefinementWork.lossAttempts <= 1,
              "exhausted structure-slot and shared limits do not overrun");
        auto automatic = config;
        automatic.finalRefinement->fitting.reset();
        RandomContext automaticRandom(6);
        const auto automaticResult = symbolicRegression(problem, automatic, automaticRandom);
        check(automaticResult.finalRefinementWork.lossAttempts <=
                  automatic.finalRefinement->maxLossAttempts,
              "omitted per-fit configuration automatically uses the slot allowance");

        auto narrow = config;
        narrow.finalRefinement->fitting->lower = -.1;
        narrow.finalRefinement->fitting->upper = .1;
        RandomContext narrowRandom(7721);
        const auto narrowResult = symbolicRegression(problem, narrow, narrowRandom);
        check(narrowResult.best &&
                  narrowResult.finalRefinementWork.skippedIncompatibleStructures > 0,
              "out-of-bounds archived constants are skipped and counted");
        check(narrowResult.bestConfiguredComplexity &&
                  *narrowResult.bestConfiguredComplexity ==
                      configuredExpressionComplexity(narrowResult.best->expression(),
                                                     narrow.complexityCosts),
              "returned configured complexity describes the returned expression");

        auto weightedCosts = config;
        weightedCosts.complexityCosts = ExpressionComplexityCosts{
            3.0, 7.0, 11.0, {{ExpressionKind::Add, 13.0}, {ExpressionKind::Multiply, 17.0}}};
        RandomContext weightedRandom(6);
        const auto weighted = symbolicRegression(problem, weightedCosts, weightedRandom);
        check(weighted.best && weighted.finalRefinementWork.selectedStructure &&
                  weighted.bestConfiguredComplexity &&
                  *weighted.bestConfiguredComplexity ==
                      configuredExpressionComplexity(weighted.best->expression(),
                                                     weightedCosts.complexityCosts),
              "nonuniform configured complexity stays paired with returned expression");

        const auto customA = customUnary("unary_a");
        const auto customB = customUnary("unary_b");
        check(!customA.sameRepresentation(customB) &&
                  genetik_detail::expressionStructureKey(customA) !=
                      genetik_detail::expressionStructureKey(customB) &&
                  genetik_detail::expressionExactKey(customA) !=
                      genetik_detail::expressionExactKey(customB),
              "custom operator identity participates in both refinement keys");

        // Refinement receives the same cancellation source as evolution and
        // retains the already published incumbent if cancellation is raised.
        auto parallelConfig = config;
        parallelConfig.maxGenerationAttempts = 2;
        RandomContext parallelRandom(7721, {2});
        const auto parallel = symbolicRegression(problem, parallelConfig, parallelRandom);
        check(parallel.best && parallel.finalRefinementWork.lossAttempts <= 96 &&
                  parallel.trainingWork.lossAttempts <= parallelConfig.maxTrainingLossAttempts,
              "parallel evolution and serial final fitting share bounded accounting");

        auto invalid = config;
        invalid.finalRefinement->maxLossAttempts = 505;
        RandomContext rejected(1);
        bool didReject = false;
        try {
            (void)symbolicRegression(problem, invalid, rejected);
        } catch (const std::invalid_argument&) {
            didReject = true;
        }
        check(didReject, "reserve that leaves insufficient initialization work is rejected");
        std::cout << "opt-in final refinement, bounded accounting, fallback, determinism and "
                     "default behavior passed\n";
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "final refinement test failed: " << e.what() << '\n';
        return 1;
    }
}
