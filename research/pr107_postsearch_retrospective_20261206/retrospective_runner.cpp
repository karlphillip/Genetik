#include <PostSearchLinearCombination.hpp>
#include <ExpressionParsing.hpp>

#include <algorithm>
#include <chrono>
#include <cmath>
#include <ctime>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <memory>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
struct ArchivedCandidate {
    std::size_t index;
    std::string equation;
    double archivedMSE;
};

using Pools = std::map<std::string, std::vector<ArchivedCandidate>>;
const ExpressionLimits kLimits{31, 8, 8.0, 1024};

Pools readPools(const char* path) {
    std::ifstream input(path);
    if (!input) throw std::runtime_error("cannot open frozen pool input");
    Pools pools;
    std::string line;
    while (std::getline(input, line)) {
        if (line.empty()) continue;
        std::istringstream row(line);
        std::string run, indexText, scoreText, equation, extra;
        if (!std::getline(row, run, '\t') || !std::getline(row, indexText, '\t') ||
            !std::getline(row, scoreText, '\t') || !std::getline(row, equation, '\t') ||
            std::getline(row, extra, '\t'))
            throw std::runtime_error("malformed frozen pool input row");
        pools[run].push_back({static_cast<std::size_t>(std::stoull(indexText)), equation,
                              std::stod(scoreText)});
    }
    if (pools.size() != 8) throw std::runtime_error("expected eight archived pools");
    for (const auto& [run, candidates] : pools) {
        if (candidates.empty() || candidates.front().index != 0)
            throw std::runtime_error("pool has no incumbent at index zero: " + run);
        for (std::size_t i = 0; i < candidates.size(); ++i)
            if (candidates[i].index != i)
                throw std::runtime_error("non-contiguous candidate order: " + run);
    }
    return pools;
}

std::vector<RegressionRow> readRows(const std::string& path) {
    std::ifstream input(path);
    if (!input) throw std::runtime_error("cannot open frozen training rows: " + path);
    std::string line;
    if (!std::getline(input, line) || line != "x0,y")
        throw std::runtime_error("unexpected training CSV header: " + path);
    std::vector<RegressionRow> rows;
    while (std::getline(input, line)) {
        const auto comma = line.find(',');
        if (comma == std::string::npos || line.find(',', comma + 1) != std::string::npos)
            throw std::runtime_error("malformed training CSV row: " + path);
        rows.push_back({{std::stod(line.substr(0, comma))}, std::stod(line.substr(comma + 1))});
    }
    if (rows.size() != 31) throw std::runtime_error("training row count is not 31: " + path);
    return rows;
}

std::string taskFor(const std::string& run) { return run.at(0) == 'A' ? "A" : "B"; }
std::shared_ptr<const RegressionProblem> problemFor(const std::string& inputDir,
                                                    const std::string& run) {
    const auto path = inputDir + "/task-" + taskFor(run) + "-training.csv";
    return RegressionProblem::create(readRows(path), kLimits);
}

ExpressionGrammar originalGrammar() {
    ExpressionGrammar grammar;
    grammar.operators = {ExpressionKind::Add, ExpressionKind::Subtract,
                         ExpressionKind::Multiply, ExpressionKind::Divide,
                         ExpressionKind::Sin, ExpressionKind::Powi};
    grammar.constants = {-8.0, 8.0};
    grammar.exponents = {2};
    grammar.continuousProbability = 1.0;
    grammar.continuousLower = -8.0;
    grammar.continuousUpper = 8.0;
    return grammar;
}

PostSearchCombinationConfig frozenConfig() {
    PostSearchCombinationConfig config;
    config.maximumCandidatePool = 32;
    config.maximumPairsConsidered = 256;
    config.maximumRows = 31;
    config.maximumWorkspaceBytes = 32 * 1024 * 1024;
    config.maximumWorkUnits = 1'000'000;
    config.certificationDomain = FiniteBox{{-1.0}, {1.0}};
    return config;
}

ExpressionCandidate scored(const std::string& text,
                           const std::shared_ptr<const RegressionProblem>& problem) {
    auto expression = parseExpression(text, 1, {}, kLimits);
    ExpressionCandidate result(expression, problem);
    result.calculateFitness();
    if (result.fitnessState() != FitnessState::Valid)
        throw std::runtime_error("archived candidate has invalid public training fitness");
    return result;
}

void reconcile(const Pools& pools, const std::string& inputDir) {
    std::cout << "run_id\tcandidate_index\tarchive_mse\tpublic_api_training_mse\tmatch\n";
    for (const auto& [run, candidates] : pools) {
        const auto problem = problemFor(inputDir, run);
        for (const auto& archived : candidates) {
            const auto candidate = scored(archived.equation, problem);
            const auto measured = problem->measure(candidate.expression()).loss.score();
            const bool match = candidate.fitness() == archived.archivedMSE &&
                               measured == archived.archivedMSE;
            std::cout << run << '\t' << archived.index << '\t' << std::setprecision(17)
                      << archived.archivedMSE << '\t' << measured << '\t'
                      << (match ? "match" : "MISMATCH") << '\n';
            if (!match)
                throw std::runtime_error("public API training score does not reconcile: " + run +
                                         " candidate " + std::to_string(archived.index));
        }
    }
}

void qualifySynthetic() {
    std::vector<RegressionRow> rows;
    for (int i = 0; i <= 20; ++i) {
        const double x = -1.0 + 0.1 * i;
        rows.push_back({{x}, 1.0 + 2.0 * x});
    }
    auto training = RegressionProblem::create(rows, kLimits);
    SymbolicRegressionResult search;
    auto incumbent = Expression::constant(0.0, 1, kLimits);
    search.best.emplace(incumbent, training);
    search.best->calculateFitness();
    auto retained = Expression::variable(0, 1, kLimits);
    ExpressionCandidate term(retained, training);
    term.calculateFitness();
    const auto nodes = retained.nodeCount();
    search.paretoFrontier.push_back({std::move(term), search.paretoFrontier.empty() ? 0.0 : 0.0,
                                     nodes, static_cast<long double>(nodes), {}});
    search.paretoFrontier.back().predictionLoss = search.paretoFrontier.back().candidate.fitness();
    const auto begin = std::clock();
    const auto result = postSearchLinearCombination(search, *training, originalGrammar(), frozenConfig());
    const auto cpu = static_cast<double>(std::clock() - begin) / CLOCKS_PER_SEC;
    if (!result.replacedIncumbent || !result.selectedExpression ||
        training->measure(*result.selectedExpression).loss.score() > 1e-24)
        throw std::runtime_error("synthetic public API qualification failed");
    std::cout << "synthetic\t" << result.status << '\t' << result.selectedExpression->toString()
              << '\t' << std::setprecision(17)
              << training->measure(*result.selectedExpression).loss.score() << '\t'
              << result.work.totalWorkUnits << '\t' << cpu << '\n';
}

void runTargets(const Pools& pools, const std::string& inputDir) {
    std::cout << "run_id\tstatus\tincumbent_equation\tselected_equation\tincumbent_mse"
                 "\tselected_training_mse\treplaced\tcpu_seconds\tcandidates_seen"
                 "\tcandidate_pool_size\tpairs_considered\twork_units\tgrammar_units"
                 "\tterm_units\tdesign_units\tls_units\tscore_units\twork_limit"
                 "\tpool_truncated\n";
    for (const auto& [run, archived] : pools) {
        const auto training = problemFor(inputDir, run);
        SymbolicRegressionResult search;
        search.best = scored(archived.front().equation, training);
        for (std::size_t i = 1; i < archived.size(); ++i) {
            auto candidate = scored(archived[i].equation, training);
            const auto nodes = candidate.expression().nodeCount();
            search.paretoFrontier.push_back({std::move(candidate), archived[i].archivedMSE,
                                             nodes, static_cast<long double>(nodes), {}});
        }
        const auto cpuStart = std::clock();
        const auto result = postSearchLinearCombination(search, *training, originalGrammar(),
                                                       frozenConfig());
        const auto cpu = static_cast<double>(std::clock() - cpuStart) / CLOCKS_PER_SEC;
        const auto& selected = result.selectedExpression ? *result.selectedExpression
                                                         : search.best->expression();
        const auto selectedMSE = result.selectedTrainingMSE.value_or(search.best->fitness());
        std::cout << run << '\t' << result.status << '\t' << search.best->expression().toString()
                  << '\t' << selected.toString() << '\t' << std::setprecision(17)
                  << search.best->fitness() << '\t' << selectedMSE << '\t'
                  << (result.replacedIncumbent ? 1 : 0) << '\t' << cpu << '\t'
                  << result.work.candidatesSeen << '\t' << result.work.candidatePoolSize << '\t'
                  << result.work.pairsConsidered << '\t' << result.work.totalWorkUnits << '\t'
                  << result.work.grammarValidationUnits << '\t'
                  << result.work.termEvaluationUnits << '\t'
                  << result.work.designPreparationUnits << '\t'
                  << result.work.leastSquaresWorkUnits << '\t'
                  << result.work.scoreEvaluationUnits << '\t'
                  << (result.work.workLimitReached ? 1 : 0) << '\t'
                  << (result.work.candidatePoolTruncated ? 1 : 0) << '\n';
    }
}
} // namespace

int main(int argc, char** argv) {
    try {
        if (argc != 4) throw std::runtime_error("usage: runner MODE POOLS.tsv INPUT_DIR");
        const std::string mode = argv[1];
        if (mode == "qualify") qualifySynthetic();
        else {
            const auto pools = readPools(argv[2]);
            if (mode == "baseline") reconcile(pools, argv[3]);
            else if (mode == "target") runTargets(pools, argv[3]);
            else throw std::runtime_error("unknown runner mode");
        }
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "retrospective runner: " << error.what() << '\n';
        return 2;
    }
}
