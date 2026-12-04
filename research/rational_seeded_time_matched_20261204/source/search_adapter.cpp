#include <RationalSymbolicRegression.hpp>
#include <ExpressionFormatting.hpp>
#include <charconv>
#include <condition_variable>
#include <ctime>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <thread>
#include <sched.h>

namespace {
using Clock = std::chrono::steady_clock;
double number(std::string_view s) {
    double v = 0;
    auto r = std::from_chars(s.data(), s.data() + s.size(), v);
    if (r.ec != std::errc{} || r.ptr != s.data() + s.size() || !std::isfinite(v))
        throw std::runtime_error("invalid numeric argument");
    return v;
}
std::uint64_t integer(std::string_view s) {
    std::uint64_t v = 0;
    auto r = std::from_chars(s.data(), s.data() + s.size(), v);
    if (r.ec != std::errc{} || r.ptr != s.data() + s.size())
        throw std::runtime_error("invalid integer argument");
    return v;
}
std::string quote(std::string_view s) {
    std::string out = "\"";
    for (char c : s) {
        if (c == '\\' || c == '"') out.push_back('\\');
        if (c == '\n') out += "\\n";
        else if (c == '\r') out += "\\r";
        else out.push_back(c);
    }
    out.push_back('"');
    return out;
}
std::vector<RegressionRow> rowsFromCsv(const char* path) {
    std::ifstream in(path);
    if (!in) throw std::runtime_error("cannot open training rows");
    std::string line;
    if (!std::getline(in, line) || line != "x0,y") throw std::runtime_error("unexpected CSV header");
    std::vector<RegressionRow> rows;
    while (std::getline(in, line)) {
        std::istringstream row(line);
        std::string x, y, extra;
        if (!std::getline(row, x, ',') || !std::getline(row, y, ',') || std::getline(row, extra, ','))
            throw std::runtime_error("malformed training row");
        rows.push_back({{number(x)}, number(y)});
    }
    if (rows.empty()) throw std::runtime_error("empty training rows");
    return rows;
}
}

int main(int argc, char** argv) {
    cpu_set_t available;
    CPU_ZERO(&available);
    if (sched_getaffinity(0, sizeof(available), &available) != 0)
        throw std::runtime_error("cannot read CPU affinity");
    int selectedCpu = -1;
    for (int cpu = 0; cpu < CPU_SETSIZE; ++cpu) if (CPU_ISSET(cpu, &available)) { selectedCpu = cpu; break; }
    if (selectedCpu < 0) throw std::runtime_error("empty CPU affinity mask");
    cpu_set_t singleCpu;
    CPU_ZERO(&singleCpu); CPU_SET(selectedCpu, &singleCpu);
    if (sched_setaffinity(0, sizeof(singleCpu), &singleCpu) != 0)
        throw std::runtime_error("cannot enforce one-core affinity");
    const auto launch = Clock::now();
    const auto cpuStart = std::clock();
    ExecutionContext execution(ExecutionConfig{1});
    std::mutex timerMutex;
    std::condition_variable timerCv;
    bool finished = false;
    std::thread timer([&] {
        std::unique_lock lock(timerMutex);
        if (!timerCv.wait_until(lock, launch + std::chrono::seconds(100), [&] { return finished; }))
            execution.requestStop();
    });
    try {
        if (argc != 7)
            throw std::runtime_error("usage: search_adapter ARM SEED TRAIN.csv INITIALIZER_WORK EVALUATIONS LOSS_ATTEMPTS");
        const std::string arm = argv[1];
        if (arm != "ordinary" && arm != "seeded") throw std::runtime_error("bad arm");
        const auto seed = integer(argv[2]);
        const auto initBudget = integer(argv[4]);
        const auto evaluations = integer(argv[5]);
        const auto losses = integer(argv[6]);
        const auto rows = rowsFromCsv(argv[3]);
        auto problem = RegressionProblem::create(rows, {31, 8, 8.0, 1024});

        RationalConfig rational;
        rational.maximumNumeratorDegree = 2;
        rational.maximumDenominatorDegree = 2;
        rational.maximumParameters = 7;
        rational.maximumAbsoluteCoefficient = 8.0;
        rational.complexityWeight = 0.0;
        rational.refineWithLM = false;
        rational.maximumArithmeticOperations = static_cast<std::size_t>(initBudget);
        rational.maximumLinearAlgebraOperations = static_cast<std::size_t>(initBudget);
        InitialExpressionBatch observedBatch;
        double initCpu = 0.0;
        auto provider = rationalInitialExpressionProvider(rational);
        InitialExpressionProvider observed = [&](const RegressionProblem& p, std::size_t slots,
                                                 std::uint64_t work) {
            const auto start = std::clock();
            observedBatch = provider(p, slots, work);
            initCpu = static_cast<double>(std::clock() - start) / CLOCKS_PER_SEC;
            return observedBatch;
        };

        SymbolicRegressionConfig cfg;
        cfg.population = 24;
        cfg.elites = 2;
        cfg.maxGenerationAttempts = 1'000'000;
        cfg.maxEvaluations = evaluations;
        cfg.maxTrainingLossAttempts = losses;
        cfg.initialExpressionSlots = 1;
        cfg.maximumInitializerWorkUnits = initBudget;
        cfg.grammar.operators = {ExpressionKind::Add, ExpressionKind::Subtract,
                                 ExpressionKind::Multiply, ExpressionKind::Divide,
                                 ExpressionKind::Sin, ExpressionKind::Powi};
        cfg.grammar.exponents = {2};
        cfg.grammar.continuousProbability = 1.0;
        cfg.grammar.continuousLower = -8.0;
        cfg.grammar.continuousUpper = 8.0;
        cfg.grammar.initialMaxDepth = 5;
        cfg.grammar.mutationMaxDepth = 8;
        ConstantFitConfig fit;
        fit.method = ConstantFitMethod::LevenbergMarquardt;
        fit.lower = -8.0;
        fit.upper = 8.0;
        fit.initialStep = 1.0;
        fit.minimumStep = 1e-6;
        fit.maxLossAttempts = 64;
        fit.maxSweeps = 16;
        fit.maxProposals = 1024;
        fit.levenbergMarquardt.maxIterations = 64;
        fit.levenbergMarquardt.maxObjectiveEvaluations = 64;
        fit.levenbergMarquardt.maxJacobianEvaluations = 64;
        fit.levenbergMarquardt.maxMathematicalOperations = 1'000'000;
        fit.levenbergMarquardt.lossTolerance = 1e-24;
        cfg.fitting = fit;

        RandomContext random(static_cast<std::uint32_t>(integer(argv[2])), execution);
        const auto searchStart = Clock::now();
        InitialExpressionProvider selectedProvider = observed;
        if (arm == "ordinary") {
            selectedProvider = [](const RegressionProblem&, std::size_t, std::uint64_t) {
                return InitialExpressionBatch{};
            };
        }
        const auto result = symbolicRegression(problem, cfg, random, {}, selectedProvider);
        {
            std::lock_guard lock(timerMutex);
            finished = true;
        }
        timerCv.notify_one();
        timer.join();
        const double totalCpu = static_cast<double>(std::clock() - cpuStart) / CLOCKS_PER_SEC;
        const double searchWall = std::chrono::duration<double>(Clock::now() - searchStart).count();
        const double totalWall = std::chrono::duration<double>(Clock::now() - launch).count();
        std::cout << std::setprecision(17)
                  << "{\"arm\":" << quote(arm) << ",\"seed\":" << seed
                  << ",\"status\":\"completed\",\"initializer_status\":" << quote(result.initializerStatus)
                  << ",\"initializer_detail\":" << quote(result.initializerDetail)
                  << ",\"initializer_work_units\":" << result.initializerWorkUnits
                  << ",\"initializer_cpu_seconds\":" << initCpu
                  << ",\"initializer_offered\":" << (observedBatch.expressions.empty() ? "false" : "true")
                  << ",\"initializer_equation\":";
        if (observedBatch.expressions.empty()) std::cout << "null";
        else std::cout << quote(formatExpression(observedBatch.expressions.front(), ExpressionTextFormat::Canonical));
        const auto offeredText = observedBatch.expressions.empty() ? std::string{} :
            formatExpression(observedBatch.expressions.front(), ExpressionTextFormat::Canonical);
        const auto admittedAt = std::find(result.preparedInitialExpressions.begin(),
                                          result.preparedInitialExpressions.end(), offeredText);
        const auto admittedIndex = static_cast<std::size_t>(admittedAt - result.preparedInitialExpressions.begin());
        const bool admitted = !observedBatch.expressions.empty() &&
            admittedAt != result.preparedInitialExpressions.end() &&
            admittedIndex < result.preparedInitialFitness.size() &&
            result.preparedInitialFitness[admittedIndex].state() == FitnessState::Valid;
        std::cout << ",\"admitted\":" << (admitted ? "true" : "false")
                  << ",\"seeded_training_mse\":";
        if (admitted) std::cout << result.preparedInitialFitness[admittedIndex].score(); else std::cout << "null";
        std::cout << ",\"equation\":";
        if (result.best) std::cout << quote(formatExpression(result.best->expression(), ExpressionTextFormat::Canonical));
        else std::cout << "null";
        std::cout << ",\"training_mse\":";
        if (result.best) std::cout << result.best->fitness(); else std::cout << "null";
        std::cout << ",\"candidate_evaluations\":" << result.candidateEvaluations
                  << ",\"loss_attempts\":" << result.trainingWork.lossAttempts
                  << ",\"row_attempts\":" << result.trainingWork.rowAttempts
                  << ",\"fitting_loss_attempts\":" << result.trainingWork.fittingLossAttempts
                  << ",\"lm_objective_evaluations\":" << result.optimizerWork.objectiveEvaluations
                  << ",\"lm_jacobian_evaluations\":" << result.optimizerWork.jacobianEvaluations
                  << ",\"lm_math_operations\":" << result.optimizerWork.mathematicalOperations
                  << ",\"stop\":" << quote(searchStopName(result.stoppingReason))
                  << ",\"search_wall_seconds\":" << searchWall
                  << ",\"total_wall_seconds\":" << totalWall
                  << ",\"total_cpu_seconds\":" << totalCpu
                  << ",\"public_model_predictions\":[";
        if (result.best) {
            for (std::size_t i = 0; i < rows.size(); ++i) {
                if (i) std::cout << ',';
                const auto prediction = result.best->expression().evaluate(rows[i].inputs);
                if (!prediction.valid()) throw std::runtime_error("selected search model failed public prediction");
                std::cout << prediction.value();
            }
        }
        std::cout << "]}\n";
        return result.best ? 0 : 4;
    } catch (const std::exception& e) {
        {
            std::lock_guard lock(timerMutex);
            finished = true;
        }
        timerCv.notify_one();
        timer.join();
        std::cerr << "adapter_error=" << e.what() << '\n';
        return 2;
    }
}
