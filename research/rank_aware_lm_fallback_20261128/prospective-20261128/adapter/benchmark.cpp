#include <SymbolicRegression.hpp>

#include <chrono>
#include <ctime>
#include <fstream>
#include <iostream>
#include <sstream>

int main(int argc, char** argv) {
    const auto processStarted = std::chrono::steady_clock::now();
    const auto processCpuStarted = std::clock();
    if (argc != 4)
        return 2;
    try {
        const std::string method = argv[1];
        const auto seed = static_cast<std::uint64_t>(std::stoull(argv[2]));
        std::ifstream input(argv[3]);
        if (!input)
            return 3;
        std::string line;
        std::getline(input, line);
        std::vector<RegressionRow> rows;
        while (std::getline(input, line)) {
            if (line.empty())
                continue;
            std::istringstream stream(line);
            double x = 0, y = 0;
            char comma = 0;
            if (!(stream >> x >> comma >> y) || comma != ',')
                throw std::runtime_error("malformed x,y training row");
            rows.push_back({{x}, y});
        }
        if (rows.empty())
            throw std::runtime_error("empty training split");

        const auto problem = RegressionProblem::create(std::move(rows), {32, 8, 8});
        SymbolicRegressionConfig config;
        config.population = 10;
        config.elites = 1;
        config.maxGenerationAttempts = 4;
        config.maxEvaluations = 50;
        config.maxTrainingLossAttempts = 25000;
        config.grammar.operators = {ExpressionKind::Add, ExpressionKind::Multiply};
        config.grammar.continuousProbability = 1;
        config.grammar.continuousLower = -8;
        config.grammar.continuousUpper = 8;
        config.grammar.initialMaxDepth = 2;
        config.grammar.mutationMaxDepth = 2;
        config.grammar.proposalLimit = 64;
        ConstantFitConfig fit;
        fit.method = ConstantFitMethod::LevenbergMarquardt;
        fit.lower = -8;
        fit.upper = 8;
        fit.maxLossAttempts = 512;
        fit.rankTolerance = 1e-10;
        fit.levenbergMarquardt.maxIterations = 64;
        fit.levenbergMarquardt.maxObjectiveEvaluations = 128;
        fit.levenbergMarquardt.maxJacobianEvaluations = 128;
        fit.levenbergMarquardt.maxMathematicalOperations = 1000000;
        fit.levenbergMarquardt.lossTolerance = 1e-24;
        fit.rankAwareFallback = method == "ordinary_lm_rank_fallback";
        if (method != "ordinary_lm" && method != "ordinary_lm_rank_fallback")
            throw std::runtime_error("unknown search arm");
        config.fitting = fit;

        RandomContext random(seed);
        const auto result = symbolicRegression(problem, config, random);
        const auto wall =
            std::chrono::duration<double>(std::chrono::steady_clock::now() - processStarted)
                .count();
        const auto cpu = static_cast<double>(std::clock() - processCpuStarted) / CLOCKS_PER_SEC;
        if (!result.best)
            throw std::runtime_error("search returned no valid model");
        std::cout.precision(17);
        std::cout << "{\"equation\":\"" << result.best->text()
                  << "\",\"training_mse\":" << result.best->fitness()
                  << ",\"candidate_evaluations\":" << result.candidateEvaluations
                  << ",\"training_loss_attempts\":" << result.trainingWork.lossAttempts
                  << ",\"lm_objective_evaluations\":" << result.optimizerWork.objectiveEvaluations
                  << ",\"lm_arithmetic\":" << result.optimizerWork.mathematicalOperations
                  << ",\"selector_evaluations\":" << result.rankSelectionWork.derivativeEvaluations
                  << ",\"ordinary_singular_stops\":"
                  << result.rankAwareFallbackWork.ordinarySingularStops
                  << ",\"fallback_attempts\":" << result.rankAwareFallbackWork.attempts
                  << ",\"fits_improved\":" << result.rankAwareFallbackWork.improvedFits
                  << ",\"stop\":\"" << searchStopName(result.stoppingReason)
                  << "\",\"cpu_seconds\":" << cpu << ",\"wall_seconds\":" << wall << "}\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
