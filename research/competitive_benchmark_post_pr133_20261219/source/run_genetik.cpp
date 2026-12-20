#include <ConstructiveInitializer.hpp>
#include <ExpressionFormatting.hpp>

#include <charconv>
#include <chrono>
#include <ctime>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

namespace {
using Clock = std::chrono::steady_clock;

double parseNumber(std::string_view text) {
    double value = 0.0;
    const auto parsed = std::from_chars(text.data(), text.data() + text.size(), value);
    if (parsed.ec != std::errc{} || parsed.ptr != text.data() + text.size() ||
        !std::isfinite(value))
        throw std::runtime_error("invalid finite number in command or CSV");
    return value;
}

std::uint64_t parseSeed(std::string_view text) {
    std::uint64_t value = 0;
    const auto parsed = std::from_chars(text.data(), text.data() + text.size(), value);
    if (parsed.ec != std::errc{} || parsed.ptr != text.data() + text.size())
        throw std::runtime_error("invalid seed");
    return value;
}

std::string jsonString(std::string_view text) {
    std::string out = "\"";
    for (const unsigned char c : text) {
        switch (c) {
        case '"': out += "\\\""; break;
        case '\\': out += "\\\\"; break;
        case '\n': out += "\\n"; break;
        case '\r': out += "\\r"; break;
        case '\t': out += "\\t"; break;
        default:
            if (c < 0x20) throw std::runtime_error("control byte in JSON string");
            out.push_back(static_cast<char>(c));
        }
    }
    out.push_back('"');
    return out;
}

std::vector<std::string> splitCsv(const std::string& line) {
    std::vector<std::string> fields;
    std::stringstream stream(line);
    std::string field;
    while (std::getline(stream, field, ',')) fields.push_back(field);
    if (!line.empty() && line.back() == ',') fields.emplace_back();
    return fields;
}

std::vector<RegressionRow> readRows(const char* path, std::size_t& dimensions) {
    std::ifstream input(path);
    if (!input) throw std::runtime_error("cannot open training CSV");
    std::string line;
    if (!std::getline(input, line)) throw std::runtime_error("missing training header");
    const auto header = splitCsv(line);
    if (header.size() < 2 || header.back() != "y")
        throw std::runtime_error("expected x0,...,xN,y training header");
    dimensions = header.size() - 1;
    for (std::size_t i = 0; i < dimensions; ++i)
        if (header[i] != "x" + std::to_string(i))
            throw std::runtime_error("training columns must be ordered x0,...,xN-1");

    std::vector<RegressionRow> rows;
    while (std::getline(input, line)) {
        const auto fields = splitCsv(line);
        if (fields.size() != header.size()) throw std::runtime_error("malformed training row");
        RegressionRow row;
        row.inputs.reserve(dimensions);
        for (std::size_t i = 0; i < dimensions; ++i) row.inputs.push_back(parseNumber(fields[i]));
        row.target = parseNumber(fields.back());
        rows.push_back(std::move(row));
    }
    if (rows.empty()) throw std::runtime_error("empty training split");
    return rows;
}

ExpressionGrammar grammarFor(std::string_view family) {
    ExpressionGrammar grammar;
    if (family == "historical" || family == "feynman") {
        grammar.operators = {ExpressionKind::Add, ExpressionKind::Subtract,
                             ExpressionKind::Multiply, ExpressionKind::Divide,
                             ExpressionKind::Sin};
    } else if (family == "recent") {
        grammar.operators = {ExpressionKind::Add, ExpressionKind::Subtract,
                             ExpressionKind::Multiply, ExpressionKind::Divide,
                             ExpressionKind::Sin, ExpressionKind::Cos,
                             ExpressionKind::Exp, ExpressionKind::Log,
                             ExpressionKind::Sqrt};
    } else {
        throw std::runtime_error("unknown frozen grammar family");
    }
    grammar.continuousProbability = 1.0;
    grammar.continuousLower = -8.0;
    grammar.continuousUpper = 8.0;
    grammar.initialMaxDepth = 8;
    grammar.mutationMaxDepth = 8;
    return grammar;
}

} // namespace

int main(int argc, char** argv) {
    const auto wallStart = Clock::now();
    const auto cpuStart = std::clock();
    try {
        if (argc != 5)
            throw std::runtime_error(
                "usage: run_genetik CONFIG(A|B|C) SEED TRAIN.csv GRAMMAR(historical|recent|feynman)");
        const std::string configName = argv[1];
        if (configName != "A" && configName != "B" && configName != "C")
            throw std::runtime_error("unknown Genetik configuration");
        const auto seed = parseSeed(argv[2]);
        std::size_t dimensions = 0;
        auto rows = readRows(argv[3], dimensions);
        auto problem = RegressionProblem::create(rows, ExpressionLimits{25, 8, 8.0});

        SymbolicRegressionConfig config;
        config.population = 128;
        config.maxGenerationAttempts = std::numeric_limits<std::uint32_t>::max();
        config.maxEvaluations = std::numeric_limits<std::uint64_t>::max();
        config.maxTrainingLossAttempts = 12'000;
        config.grammar = grammarFor(argv[4]);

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
        fitting.levenbergMarquardt.maxMathematicalOperations = 1'000'000;
        fitting.levenbergMarquardt.lossTolerance = 1e-24;
        fitting.rankTolerance = 1e-10;
        config.fitting = fitting;

        InitialExpressionProvider provider;
        std::size_t constructedCount = 0;
        std::uint64_t providerWorkUnits = 0;
        std::string providerStatus = "disabled";
        std::string providerDetail;
        bool providerCalled = false;
        if (configName != "A") {
            SymbolicFinalRefinementConfig finalRefinement;
            finalRefinement.maxLossAttempts = 1'200;
            config.finalRefinement = finalRefinement;
        }
        if (configName == "C") {
            config.initialExpressionSlots = 2;
            config.maximumInitializerWorkUnits = 100'000'000;
            ConstructiveInitializerConfig initializerConfig;
            initializerConfig.seed = seed ^ 0x9e3779b97f4a7c15ULL;
            const auto inner = constructiveInitialExpressionProvider(config.grammar,
                                                                      initializerConfig);
            provider = [&, inner = std::move(inner)](
                           const RegressionProblem& currentProblem, std::size_t slots,
                           std::uint64_t workAllowance) {
                providerCalled = true;
                auto batch = inner(currentProblem, slots, workAllowance);
                constructedCount = batch.expressions.size();
                providerWorkUnits = batch.workUnits;
                providerStatus = batch.status;
                providerDetail = batch.detail;
                return batch;
            };
        }

        RandomContext random(seed, ExecutionConfig{1});
        const auto searchStart = Clock::now();
        auto result = symbolicRegression(problem, config, random, {}, std::move(provider));
        const auto stop = Clock::now();
        const double wall = std::chrono::duration<double>(stop - wallStart).count();
        const double searchWall = std::chrono::duration<double>(stop - searchStart).count();
        const double cpu = static_cast<double>(std::clock() - cpuStart) / CLOCKS_PER_SEC;
        std::vector<double> nativePredictions;
        if (result.best) {
            nativePredictions.reserve(rows.size());
            for (const auto& row : rows) {
                const auto prediction = result.best->expression().evaluate(row.inputs);
                if (!prediction.valid()) throw std::runtime_error("best expression invalid on training data");
                nativePredictions.push_back(prediction.value());
            }
        }

        std::cout << std::setprecision(17)
                  << "{\"framework\":\"Genetik\",\"config\":" << jsonString(configName)
                  << ",\"seed\":" << seed << ",\"dimensions\":" << dimensions
                  << ",\"expression\":";
        if (result.best)
            std::cout << jsonString(formatExpression(result.best->expression(),
                                                      ExpressionTextFormat::Canonical));
        else
            std::cout << "null";
        std::cout << ",\"training_mse\":";
        if (result.best) std::cout << result.best->fitness(); else std::cout << "null";
        std::cout << ",\"final_fitness\":";
        if (result.finalRefinementWork.finalFitness)
            std::cout << *result.finalRefinementWork.finalFitness;
        else
            std::cout << "null";
        std::cout << ",\"nodes\":";
        if (result.best) std::cout << result.best->expression().nodeCount(); else std::cout << "null";
        std::cout << ",\"depth\":";
        if (result.best) std::cout << result.best->expression().depth(); else std::cout << "null";
        std::cout << ",\"candidate_evaluations\":" << result.candidateEvaluations
                  << ",\"attempted_generations\":" << result.attemptedGenerations
                  << ",\"published_generations\":" << result.publishedGenerations
                  << ",\"unpublished_loss_attempts\":" << result.unpublishedLossAttempts
                  << ",\"training_loss_attempts\":" << result.trainingWork.lossAttempts
                  << ",\"fitting_loss_attempts\":" << result.trainingWork.fittingLossAttempts
                  << ",\"lm_objective_evaluations\":" << result.optimizerWork.objectiveEvaluations
                  << ",\"lm_jacobian_evaluations\":" << result.optimizerWork.jacobianEvaluations
                  << ",\"lm_mathematical_operations\":" << result.optimizerWork.mathematicalOperations
                  << ",\"final_refinement_attempts\":" << result.finalRefinementWork.lossAttempts
                  << ",\"final_refinement_structures\":" << result.finalRefinementWork.structures
                  << ",\"final_refinement_starts\":" << result.finalRefinementWork.fittingStarts
                  << ",\"initializer_called\":" << (providerCalled ? "true" : "false")
                  << ",\"initializer_status\":" << jsonString(providerStatus)
                  << ",\"initializer_detail\":" << jsonString(providerDetail)
                  << ",\"initializer_work_units\":" << providerWorkUnits
                  << ",\"initializer_work_limit\":" << config.maximumInitializerWorkUnits
                  << ",\"constructed_expressions\":" << constructedCount
                  << ",\"initializer_fallback\":"
                  << ((configName == "C" && constructedCount < config.initialExpressionSlots)
                          ? "true"
                          : "false")
                  << ",\"stop\":" << jsonString(searchStopName(result.stoppingReason))
                  << ",\"process_cpu_seconds\":" << cpu
                  << ",\"search_wall_seconds\":" << searchWall
                  << ",\"process_elapsed_seconds\":" << wall
                  << ",\"rng_candidate_evaluations\":" << random.evaluationAttempts()
                  << ",\"native_training_predictions\":[";
        for (std::size_t i = 0; i < nativePredictions.size(); ++i) {
            if (i) std::cout << ',';
            std::cout << nativePredictions[i];
        }
        std::cout << "]}\n";
        return result.best ? 0 : 4;
    } catch (const std::exception& error) {
        std::cerr << "adapter_error=" << error.what() << '\n';
        return 2;
    }
}
