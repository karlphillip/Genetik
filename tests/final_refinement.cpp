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
