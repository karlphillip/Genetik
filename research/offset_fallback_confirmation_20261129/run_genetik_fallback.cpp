#include <ConstantFitting.hpp>
#include <ExpressionFormatting.hpp>
#include <SymbolicRegression.hpp>

#include <charconv>
#include <chrono>
#include <condition_variable>
#include <ctime>
#include <fstream>
#include <iostream>
#include <mutex>
#include <sstream>
#include <thread>

namespace {
double number(std::string_view text) {
    double value = 0;
    const auto result = std::from_chars(text.data(), text.data() + text.size(), value);
    if (result.ec != std::errc{} || result.ptr != text.data() + text.size())
        throw std::runtime_error("invalid numeric training data");
    return value;
}

std::vector<RegressionRow> readRows(const char* path) {
    std::ifstream input(path);
    if (!input) throw std::runtime_error("cannot open training CSV");
    std::string header;
    if (!std::getline(input, header) || header != "x0,y")
        throw std::runtime_error("unexpected training header");
    std::string line;
    std::vector<RegressionRow> rows;
    while (std::getline(input, line)) {
        std::istringstream fields(line);
        std::string x, y, extra;
        if (!std::getline(fields, x, ',') || !std::getline(fields, y, ',') ||
            std::getline(fields, extra, ','))
            throw std::runtime_error("malformed training row");
        rows.push_back({{number(x)}, number(y)});
    }
    if (rows.empty()) throw std::runtime_error("empty training split");
    return rows;
}

std::uint32_t seedValue(std::string_view text) {
    std::uint32_t value = 0;
    const auto result = std::from_chars(text.data(), text.data() + text.size(), value);
    if (result.ec != std::errc{} || result.ptr != text.data() + text.size())
        throw std::runtime_error("invalid seed");
    return value;
}

std::string jsonString(std::string_view value) {
    std::string result = "\"";
    for (char ch : value) {
        if (ch == '\\' || ch == '"') result.push_back('\\');
        if (ch == '\n') result += "\\n";
        else if (ch == '\r') result += "\\r";
        else result.push_back(ch);
    }
    result.push_back('"');
    return result;
}
}

int main(int argc, char** argv) {
    const auto started = std::chrono::steady_clock::now();
    const auto cpuStarted = std::clock();
    try {
        if (argc != 5 && argc != 6) throw std::runtime_error("usage: run_genetik_fallback METHOD SEED TRAIN.csv INTERNAL_WALL_SECONDS [POPULATION]");
        const std::string method = argv[1];
        if (method != "ordinary_lm" && method != "ordinary_lm_rank_fallback")
            throw std::runtime_error("unknown search arm");
        const auto seed = seedValue(argv[2]);
        const double wallSeconds = number(argv[4]);
        if (!(wallSeconds > 0.0) || wallSeconds >= 120.0)
            throw std::runtime_error("internal wall cap must be positive and below outer 120s");

        const auto rows = readRows(argv[3]);
        const auto problem = RegressionProblem::create(rows, ExpressionLimits{25, 8, 8.0});
        SymbolicRegressionConfig config;
        config.population = argc == 6 ? static_cast<std::uint32_t>(number(argv[5])) : 128;
        if (config.population == 0 || config.population > 128)
            throw std::runtime_error("population override must be in [1,128]");
        config.maxGenerationAttempts = std::numeric_limits<std::uint32_t>::max();
        config.maxEvaluations = std::numeric_limits<std::uint64_t>::max();
        config.maxTrainingLossAttempts = std::numeric_limits<std::uint64_t>::max();
        config.grammar.operators = {ExpressionKind::Add, ExpressionKind::Subtract,
                                    ExpressionKind::Multiply, ExpressionKind::Divide,
                                    ExpressionKind::Sin, ExpressionKind::Exp,
                                    ExpressionKind::Log};
        config.grammar.continuousProbability = 1.0;
        config.grammar.continuousLower = -8.0;
        config.grammar.continuousUpper = 8.0;
        config.grammar.initialMaxDepth = argc == 6 ? 2 : 8;
        config.grammar.mutationMaxDepth = argc == 6 ? 2 : 8;
        ConstantFitConfig fitting;
        fitting.method = ConstantFitMethod::LevenbergMarquardt;
        fitting.lower = -8.0;
        fitting.upper = 8.0;
        fitting.initialStep = 1.0;
        fitting.minimumStep = 1e-6;
        fitting.maxLossAttempts = 64;
        fitting.maxSweeps = 32;
        fitting.maxProposals = 2048;
        fitting.levenbergMarquardt.maxIterations = 64;
        fitting.levenbergMarquardt.maxObjectiveEvaluations = 64;
        fitting.levenbergMarquardt.maxJacobianEvaluations = 64;
        fitting.levenbergMarquardt.maxMathematicalOperations = 1000000;
        fitting.levenbergMarquardt.lossTolerance = 1e-24;
        fitting.rankTolerance = 1e-10;
        fitting.rankAwareFallback = method == "ordinary_lm_rank_fallback";
        config.fitting = fitting;

        ExecutionContext execution(ExecutionConfig{1});
        RandomContext random(seed, execution);
        std::mutex mutex;
        std::condition_variable cv;
        bool finished = false;
        std::thread timer([&] {
            std::unique_lock lock(mutex);
            if (!cv.wait_for(lock, std::chrono::duration<double>(wallSeconds), [&] { return finished; }))
                execution.requestStop();
        });
        const auto result = symbolicRegression(problem, config, random);
        {
            std::lock_guard lock(mutex);
            finished = true;
        }
        cv.notify_all();
        timer.join();

        const auto wall = std::chrono::duration<double>(std::chrono::steady_clock::now() - started).count();
        const auto cpu = static_cast<double>(std::clock() - cpuStarted) / CLOCKS_PER_SEC;
        std::cout.precision(17);
        std::cout << "{\"seed\":" << seed << ",\"equation\":";
        if (result.best) std::cout << jsonString(formatExpression(result.best->expression(), ExpressionTextFormat::Canonical));
        else std::cout << "null";
        std::cout << ",\"training_mse\":";
        if (result.best) std::cout << result.best->fitness(); else std::cout << "null";
        std::cout << ",\"candidate_evaluations\":" << result.candidateEvaluations
                  << ",\"training_loss_attempts\":" << result.trainingWork.lossAttempts
                  << ",\"lm_objective_evaluations\":" << result.optimizerWork.objectiveEvaluations
                  << ",\"lm_jacobian_evaluations\":" << result.optimizerWork.jacobianEvaluations
                  << ",\"lm_arithmetic\":" << result.optimizerWork.mathematicalOperations
                  << ",\"selector_evaluations\":" << result.rankSelectionWork.derivativeEvaluations
                  << ",\"ordinary_singular_stops\":" << result.rankAwareFallbackWork.ordinarySingularStops
                  << ",\"fallback_attempts\":" << result.rankAwareFallbackWork.attempts
                  << ",\"fits_improved\":" << result.rankAwareFallbackWork.improvedFits
                  << ",\"stop\":" << jsonString(searchStopName(result.stoppingReason))
                  << ",\"cpu_seconds\":" << cpu << ",\"wall_seconds\":" << wall << "}\n";
        return result.best ? 0 : 4;
    } catch (const std::exception& error) {
        std::cerr << "adapter_error=" << error.what() << '\n';
        return 2;
    }
}
