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
double number(std::string_view s) {
    double v = 0;
    auto r = std::from_chars(s.data(), s.data() + s.size(), v);
    if (r.ec != std::errc{} || r.ptr != s.data() + s.size())
        throw std::runtime_error("invalid number");
    return v;
}
std::uint32_t seedValue(std::string_view s) {
    std::uint32_t v = 0;
    auto r = std::from_chars(s.data(), s.data() + s.size(), v);
    if (r.ec != std::errc{} || r.ptr != s.data() + s.size())
        throw std::runtime_error("invalid seed");
    return v;
}
std::string quote(std::string_view s) {
    std::string r = "\"";
    for (char c : s) {
        if (c == '\\' || c == '\"') r.push_back('\\');
        if (c == '\n') r += "\\n";
        else if (c == '\r') r += "\\r";
        else r.push_back(c);
    }
    return r + "\"";
}
std::vector<std::string> split(std::string const& line) {
    std::vector<std::string> fields;
    std::stringstream s(line);
    std::string field;
    while (std::getline(s, field, ',')) fields.push_back(field);
    return fields;
}
std::vector<RegressionRow> readRows(const char* path) {
    std::ifstream in(path);
    if (!in) throw std::runtime_error("cannot open training CSV");
    std::string line;
    if (!std::getline(in, line)) throw std::runtime_error("missing training header");
    auto header = split(line);
    if (header.size() < 2 || header.back() != "y")
        throw std::runtime_error("unexpected training header");
    for (std::size_t j = 0; j + 1 < header.size(); ++j)
        if (header[j] != "x" + std::to_string(j))
            throw std::runtime_error("training columns are not anonymous x0..xN-1");
    std::vector<RegressionRow> rows;
    while (std::getline(in, line)) {
        auto fields = split(line);
        if (fields.size() != header.size()) throw std::runtime_error("malformed CSV");
        RegressionRow row;
        for (std::size_t j = 0; j + 1 < fields.size(); ++j)
            row.inputs.push_back(number(fields[j]));
        row.target = number(fields.back());
        rows.push_back(std::move(row));
    }
    if (rows.empty()) throw std::runtime_error("empty training split");
    return rows;
}
}

int main(int argc, char** argv) {
    const auto wall0 = std::chrono::steady_clock::now();
    const auto cpu0 = std::clock();
    try {
        if (argc != 4)
            throw std::runtime_error("usage: run_genetik SEED TRAIN.csv INTERNAL_WALL_SECONDS");
        const auto seed = seedValue(argv[1]);
        const double wallLimit = number(argv[3]);
        if (wallLimit <= 0 || wallLimit >= 120)
            throw std::runtime_error("internal wall cap must be below the 120s outer cap");
        auto rows = readRows(argv[2]);
        auto problem = RegressionProblem::create(rows, ExpressionLimits{25, 8, 8.0});

        SymbolicRegressionConfig cfg;
        cfg.population = 128;
        cfg.maxGenerationAttempts = UINT32_MAX;
        cfg.maxEvaluations = UINT64_MAX;
        cfg.maxTrainingLossAttempts = UINT64_MAX;
        cfg.grammar.operators = {ExpressionKind::Add, ExpressionKind::Subtract,
                                 ExpressionKind::Multiply, ExpressionKind::Divide,
                                 ExpressionKind::Sin};
        cfg.grammar.continuousProbability = 1.0;
        cfg.grammar.continuousLower = -8.0;
        cfg.grammar.continuousUpper = 8.0;
        cfg.grammar.initialMaxDepth = 8;
        cfg.grammar.mutationMaxDepth = 8;
        ConstantFitConfig fit;
        fit.method = ConstantFitMethod::LevenbergMarquardt;
        fit.lower = -8.0;
        fit.upper = 8.0;
        fit.initialStep = 1.0;
        fit.minimumStep = 1e-6;
        fit.maxLossAttempts = 64;
        fit.maxSweeps = 32;
        fit.maxProposals = 2048;
        fit.levenbergMarquardt.maxIterations = 64;
        fit.levenbergMarquardt.maxObjectiveEvaluations = 64;
        fit.levenbergMarquardt.maxJacobianEvaluations = 64;
        fit.levenbergMarquardt.maxMathematicalOperations = 1000000;
        fit.levenbergMarquardt.lossTolerance = 1e-24;
        fit.rankTolerance = 1e-10;
        cfg.fitting = fit;

        ExecutionContext execution(ExecutionConfig{1});
        RandomContext random(seed, execution);
        std::mutex mutex;
        std::condition_variable cv;
        bool done = false;
        std::thread timer([&] {
            std::unique_lock lock(mutex);
            if (!cv.wait_for(lock, std::chrono::duration<double>(wallLimit), [&] { return done; }))
                execution.requestStop();
        });
        const auto searchStart = std::chrono::steady_clock::now();
        SymbolicRegressionResult result;
        try {
            result = symbolicRegression(problem, cfg, random);
        } catch (...) {
            { std::lock_guard lock(mutex); done = true; }
            cv.notify_all();
            timer.join();
            throw;
        }
        { std::lock_guard lock(mutex); done = true; }
        cv.notify_all();
        timer.join();
        const auto now = std::chrono::steady_clock::now();
        const double cpu = double(std::clock() - cpu0) / CLOCKS_PER_SEC;
        const double wall = std::chrono::duration<double>(now - wall0).count();
        const double searchWall = std::chrono::duration<double>(now - searchStart).count();
        std::cout.precision(17);
        std::cout << "{\"seed\":" << seed << ",\"equation\":";
        if (result.best)
            std::cout << quote(formatExpression(result.best->expression(), ExpressionTextFormat::Canonical));
        else
            std::cout << "null";
        std::cout << ",\"training_mse\":";
        if (result.best) std::cout << result.best->fitness(); else std::cout << "null";
        std::cout << ",\"nodes\":";
        if (result.best) std::cout << result.best->expression().nodeCount(); else std::cout << "null";
        std::cout << ",\"candidate_evaluations\":" << result.candidateEvaluations
                  << ",\"training_loss_attempts\":" << result.trainingWork.lossAttempts
                  << ",\"fitting_loss_attempts\":" << result.trainingWork.fittingLossAttempts
                  << ",\"lm_objective_evaluations\":" << result.optimizerWork.objectiveEvaluations
                  << ",\"lm_jacobian_evaluations\":" << result.optimizerWork.jacobianEvaluations
                  << ",\"lm_arithmetic\":" << result.optimizerWork.mathematicalOperations
                  << ",\"stop\":" << quote(searchStopName(result.stoppingReason))
                  << ",\"search_seconds\":" << searchWall
                  << ",\"cpu_seconds\":" << cpu << ",\"wall_seconds\":" << wall << "}\n";
        return result.best ? 0 : 4;
    } catch (const std::exception& e) {
        std::cerr << "adapter_error=" << e.what() << '\n';
        return 2;
    }
}
