#include <SymbolicRegression.hpp>

#include <array>
#include <chrono>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
using Clock = std::chrono::steady_clock;

std::string quote(const std::string& value) {
    std::ostringstream out;
    out << '"';
    for (const unsigned char ch : value) {
        if (ch == '"' || ch == '\\')
            out << '\\' << static_cast<char>(ch);
        else if (ch < 0x20)
            out << "\\u" << std::hex << std::setw(4) << std::setfill('0')
                << static_cast<unsigned>(ch) << std::dec;
        else
            out << static_cast<char>(ch);
    }
    out << '"';
    return out.str();
}

std::vector<std::string> split(const std::string& row) {
    std::vector<std::string> values;
    std::istringstream input(row);
    std::string value;
    while (std::getline(input, value, ','))
        values.push_back(value);
    return values;
}

std::vector<RegressionRow> loadTraining(const std::filesystem::path& path,
                                        std::size_t& dimensions) {
    std::ifstream input(path);
    if (!input)
        throw std::runtime_error("cannot open training csv");
    std::string line;
    if (!std::getline(input, line))
        throw std::runtime_error("training csv has no header");
    const auto header = split(line);
    if (header.size() < 2 || header.back() != "y")
        throw std::runtime_error("training csv must end with y");
    dimensions = header.size() - 1;
    for (std::size_t i = 0; i < dimensions; ++i)
        if (header[i] != "x" + std::to_string(i))
            throw std::runtime_error("training input columns must be ordered x0..xN");
    std::vector<RegressionRow> rows;
    while (std::getline(input, line)) {
        if (line.empty())
            continue;
        const auto values = split(line);
        if (values.size() != header.size())
            throw std::runtime_error("training csv row width differs from header");
        RegressionRow row;
        row.inputs.reserve(dimensions);
        for (std::size_t i = 0; i < dimensions; ++i)
            row.inputs.push_back(std::stod(values[i]));
        row.target = std::stod(values.back());
        rows.push_back(std::move(row));
    }
    if (rows.empty())
        throw std::runtime_error("training csv is empty");
    return rows;
}

double targetRms(const std::vector<RegressionRow>& rows) {
    double sum = 0;
    for (const auto& row : rows)
        sum += row.target * row.target;
    return std::sqrt(sum / static_cast<double>(rows.size()));
}

void atomicSnapshot(const std::filesystem::path& path,
                    const SymbolicRegressionSnapshot& snapshot,
                    std::uint64_t evaluations, double elapsed) {
    if (path.empty())
        return;
    const auto temporary = path.string() + ".tmp";
    {
        std::ofstream out(temporary, std::ios::binary | std::ios::trunc);
        if (!out)
            throw std::runtime_error("cannot create incumbent snapshot");
        out << std::setprecision(17) << "{\"equation\":" << quote(snapshot.best.text())
            << ",\"training_mse\":" << snapshot.best.fitness()
            << ",\"generation\":" << snapshot.generation
            << ",\"candidate_evaluations\":" << evaluations
            << ",\"elapsed_seconds\":" << elapsed << "}\n";
        if (!out)
            throw std::runtime_error("incumbent snapshot write failed");
    }
    std::filesystem::rename(temporary, path);
}
} // namespace

int main(int argc, char** argv) {
    try {
        if (argc != 6)
            throw std::invalid_argument(
                "usage: search_adapter SEED ARM TRAINING.csv STOP_SECONDS SNAPSHOT.json");
        const std::uint64_t seed = std::stoull(argv[1]);
        const std::string arm = argv[2];
        if (arm != "ordinary" && arm != "residual")
            throw std::invalid_argument("arm must be ordinary or residual");
        const auto started = Clock::now();
        std::size_t dimensions = 0;
        const auto rows = loadTraining(argv[3], dimensions);
        const double stopSeconds = std::stod(argv[4]);
        const std::filesystem::path snapshotPath(argv[5]);
        if (!std::isfinite(stopSeconds) || stopSeconds <= 0)
            throw std::invalid_argument("stop time must be finite and positive");

        constexpr ExpressionLimits limits{63, 8, 8, 16384};
        auto problem = RegressionProblem::create(rows, limits);
        SymbolicRegressionConfig config;
        config.population = 32;
        config.elites = 2;
        config.maxGenerationAttempts = 1'000'000;
        config.maxEvaluations = 10'000'000;
        config.maxTrainingLossAttempts = 10'000'000;
        config.grammar.operators = {ExpressionKind::Add, ExpressionKind::Subtract,
                                    ExpressionKind::Multiply, ExpressionKind::Divide,
                                    ExpressionKind::Sin, ExpressionKind::Powi};
        config.grammar.constants = {-2, -1, 0, 1, 2};
        config.grammar.exponents = {2};
        config.grammar.initialMaxDepth = 5;
        config.grammar.mutationMaxDepth = 3;
        config.grammar.proposalLimit = 8;
        config.grammar.continuousProbability = .25;
        config.grammar.continuousLower = -8;
        config.grammar.continuousUpper = 8;
        if (arm == "residual") {
            ResidualAdditiveProposalConfig residual;
            residual.probability = .2;
            residual.fitting.method = ConstantFitMethod::LevenbergMarquardt;
            residual.fitting.lower = -8;
            residual.fitting.upper = 8;
            residual.fitting.maxLossAttempts = 48;
            residual.fitting.lossThreshold = 1e-20;
            residual.fitting.levenbergMarquardt.maxIterations = 64;
            residual.fitting.levenbergMarquardt.maxObjectiveEvaluations = 64;
            residual.fitting.levenbergMarquardt.maxJacobianEvaluations = 64;
            residual.fitting.levenbergMarquardt.maxMathematicalOperations = 1'000'000;
            config.residualAdditiveProposal = residual;
        }

        RandomContext random(seed, ExecutionConfig{1});
        config.generationSnapshot = [&](const SymbolicRegressionSnapshot& snapshot) {
            const double elapsed = std::chrono::duration<double>(Clock::now() - started).count();
            atomicSnapshot(snapshotPath, snapshot, random.evaluationAttempts(), elapsed);
            return elapsed >= stopSeconds;
        };
        const auto result = symbolicRegression(problem, config, random);
        const double elapsed = std::chrono::duration<double>(Clock::now() - started).count();
        if (!result.best)
            throw std::runtime_error("search returned no incumbent");
        const auto& work = result.trainingWork;
        const auto& residual = result.residualProposalWork;
        std::cout << std::setprecision(17)
                  << "{\"status\":\"returned\",\"arm\":" << quote(arm)
                  << ",\"seed\":" << seed << ",\"dimensions\":" << dimensions
                  << ",\"equation\":" << quote(result.best->text())
                  << ",\"training_mse\":" << result.best->fitness()
                  << ",\"training_target_rms\":" << targetRms(rows)
                  << ",\"nodes\":" << result.best->expression().nodeCount()
                  << ",\"generation\":" << result.bestGeneration.value_or(0)
                  << ",\"stop_reason\":" << quote(searchStopName(result.stoppingReason))
                  << ",\"candidate_evaluations\":" << result.candidateEvaluations
                  << ",\"training_loss_attempts\":" << work.lossAttempts
                  << ",\"training_row_attempts\":" << work.rowAttempts
                  << ",\"ordinary_loss_attempts\":" << work.ordinaryLossAttempts
                  << ",\"fitting_loss_attempts\":" << work.fittingLossAttempts
                  << ",\"fitting_row_attempts\":" << result.residualProposalWork.fittingRowAttempts
                  << ",\"residual_attempts\":" << residual.attempts
                  << ",\"residual_generated\":" << residual.generated
                  << ",\"residual_fitted\":" << residual.fitted
                  << ",\"residual_useful\":" << residual.useful
                  << ",\"residual_rejections\":" << residual.grammarOrLimitRejections
                  << ",\"residual_invalid_fits\":" << residual.invalidFits
                  << ",\"residual_loss_attempts\":" << residual.fittingLossAttempts
                  << ",\"residual_row_attempts\":" << residual.fittingRowAttempts
                  << ",\"residual_proposal_node_visits\":" << residual.proposalNodeVisits
                  << ",\"residual_lm_objectives\":" << residual.optimizerWork.objectiveEvaluations
                  << ",\"residual_lm_jacobians\":" << residual.optimizerWork.jacobianEvaluations
                  << ",\"residual_lineage\":" << quote(residual.winnerLineage)
                  << ",\"elapsed_seconds\":" << elapsed << "}\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "search_adapter_error=" << error.what() << '\n';
        return 2;
    }
}
