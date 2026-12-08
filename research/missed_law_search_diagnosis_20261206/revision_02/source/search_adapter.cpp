#include <ExpressionFormatting.hpp>
#include <SymbolicRegression.hpp>
#include <charconv>
#include <chrono>
#include <condition_variable>
#include <cerrno>
#include <ctime>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <mutex>
#include <sstream>
#include <thread>
#include <fcntl.h>
#include <unistd.h>

namespace fs = std::filesystem;
namespace {
using Clock = std::chrono::steady_clock;
double number(std::string_view s) {
    double v = 0;
    auto r = std::from_chars(s.data(), s.data() + s.size(), v);
    if (r.ec != std::errc{} || r.ptr != s.data() + s.size())
        throw std::runtime_error("invalid number");
    return v;
}
std::uint64_t integer(std::string_view s) {
    std::uint64_t v = 0;
    auto r = std::from_chars(s.data(), s.data() + s.size(), v);
    if (r.ec != std::errc{} || r.ptr != s.data() + s.size())
        throw std::runtime_error("invalid integer");
    return v;
}
std::uint32_t seedValue(std::string_view s) {
    auto v = integer(s);
    if (v > UINT32_MAX)
        throw std::runtime_error("seed exceeds uint32");
    return static_cast<std::uint32_t>(v);
}
std::string quote(std::string_view s) {
    std::string r = "\"";
    for (unsigned char c : s) {
        if (c == '\\' || c == '"')
            r.push_back('\\');
        if (c == '\n')
            r += "\\n";
        else if (c == '\r')
            r += "\\r";
        else if (c == '\t')
            r += "\\t";
        else if (c < 0x20)
            r += "?";
        else
            r.push_back(static_cast<char>(c));
    }
    return r + '"';
}
std::string decimal(double value) {
    std::ostringstream s;
    s.precision(17);
    s << value;
    return s.str();
}
std::vector<std::string> split(const std::string& line) {
    std::vector<std::string> fields;
    std::stringstream s(line);
    std::string field;
    while (std::getline(s, field, ','))
        fields.push_back(field);
    return fields;
}
std::vector<RegressionRow> readRows(const char* path) {
    std::ifstream in(path);
    if (!in)
        throw std::runtime_error("cannot open training CSV");
    std::string line;
    if (!std::getline(in, line))
        throw std::runtime_error("missing training header");
    if (!line.empty() && line.back() == '\r')
        line.pop_back();
    auto header = split(line);
    if (header.size() < 2 || header.back() != "y")
        throw std::runtime_error("unexpected training header");
    for (std::size_t j = 0; j + 1 < header.size(); ++j)
        if (header[j] != "x" + std::to_string(j))
            throw std::runtime_error("non-anonymous training inputs");
    std::vector<RegressionRow> rows;
    while (std::getline(in, line)) {
        if (!line.empty() && line.back() == '\r')
            line.pop_back();
        auto fields = split(line);
        if (fields.size() != header.size())
            throw std::runtime_error("malformed CSV");
        RegressionRow row;
        for (std::size_t j = 0; j + 1 < fields.size(); ++j)
            row.inputs.push_back(number(fields[j]));
        row.target = number(fields.back());
        rows.push_back(std::move(row));
    }
    if (rows.empty())
        throw std::runtime_error("empty training split");
    return rows;
}
struct RunConfig {
    std::uint32_t seed;
    std::string training, trace, snapshots, runId;
    double internalWall;
    std::uint64_t fixedEvaluations;
};
RunConfig readConfig(const char* path) {
    std::ifstream in(path);
    std::vector<std::string> lines;
    std::string line;
    while (std::getline(in, line))
        lines.push_back(line);
    if (!in.eof() || lines.size() != 7)
        throw std::runtime_error("run config must contain seven newline-delimited fields");
    return {seedValue(lines[0]), lines[1],         lines[3], lines[4], lines[5],
            number(lines[2]),    integer(lines[6])};
}
void writeAll(int fd, std::string_view data) {
    while (!data.empty()) {
        const auto n = ::write(fd, data.data(), data.size());
        if (n < 0) {
            if (errno == EINTR)
                continue;
            throw std::runtime_error("trace write failed");
        }
        data.remove_prefix(static_cast<std::size_t>(n));
    }
}
const char* fitnessStatus(Fitness f) {
    switch (f.state()) {
    case FitnessState::Valid:
        return "valid";
    case FitnessState::Invalid:
        return "invalid";
    case FitnessState::Unevaluated:
        return "unknown";
    }
    return "unknown";
}
std::string fitnessValue(Fitness f) {
    return f.state() == FitnessState::Valid ? decimal(f.score()) : "null";
}
std::string jsonStringArray(const std::vector<ExpressionCandidate>& candidates) {
    std::string s = "[";
    for (std::size_t i = 0; i < candidates.size(); ++i) {
        if (i)
            s += ',';
        const auto state = candidates[i].fitnessState();
        const char* status = state == FitnessState::Valid     ? "valid"
                             : state == FitnessState::Invalid ? "invalid"
                                                              : "unknown";
        s += "{\"equation\":" +
             quote(formatExpression(candidates[i].expression(), ExpressionTextFormat::Canonical)) +
             ",\"fitness_status\":" + quote(status) + ",\"training_mse\":" +
             (state == FitnessState::Valid ? decimal(candidates[i].fitness()) : "null") + "}";
    }
    return s + ']';
}
void atomicWrite(const fs::path& path, const std::string& bytes) {
    const auto temp = path.string() + ".tmp";
    int fd = ::open(temp.c_str(), O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (fd < 0)
        throw std::runtime_error("cannot create snapshot temporary");
    try {
        writeAll(fd, bytes);
        if (::fsync(fd) != 0)
            throw std::runtime_error("snapshot fsync failed");
    } catch (...) {
        ::close(fd);
        throw;
    }
    if (::close(fd) != 0)
        throw std::runtime_error("snapshot close failed");
    if (::rename(temp.c_str(), path.c_str()) != 0)
        throw std::runtime_error("snapshot rename failed");
    int dir = ::open(path.parent_path().c_str(), O_RDONLY | O_DIRECTORY);
    if (dir >= 0) {
        (void)::fsync(dir);
        (void)::close(dir);
    }
}
} // namespace

int main(int argc, char** argv) {
    const auto invocationStart = Clock::now();
    const auto cpu0 = std::clock();
    try {
        if (argc != 5 || std::string_view(argv[1]) != "--config" ||
            std::string_view(argv[3]) != "--candidate-output")
            throw std::runtime_error(
                "usage: adapter --config RUN.tsv --candidate-output RESULT.json");
        const auto config = readConfig(argv[2]);
        const auto seed = config.seed;
        const double wallLimit = config.internalWall;
        const auto runId = config.runId;
        const std::uint64_t fixedEvaluations = config.fixedEvaluations;
        if (wallLimit <= 0 || wallLimit >= 120)
            throw std::runtime_error("internal wall cap must be below 120 seconds");
        auto rows = readRows(config.training.c_str());
        auto problem = RegressionProblem::create(rows, ExpressionLimits{25, 8, 8.0});
        SymbolicRegressionConfig cfg;
        cfg.population = 128;
        cfg.maxGenerationAttempts = UINT32_MAX;
        cfg.maxEvaluations = fixedEvaluations ? fixedEvaluations : UINT64_MAX;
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
        auto diagnostics = std::make_shared<RefinementDiagnostics>(4096);
        fs::path tracePath(config.trace), snapshotPath(config.snapshots);
        const bool tracing = config.trace != "-";
        if (tracing)
            cfg.diagnostics = diagnostics;
        if (tracing)
            fs::create_directories(tracePath.parent_path());
        fs::create_directories(snapshotPath.parent_path());
        int traceFd =
            tracing ? ::open(tracePath.c_str(), O_WRONLY | O_CREAT | O_TRUNC | O_APPEND, 0644) : -1;
        if (tracing && traceFd < 0)
            throw std::runtime_error("cannot open trace output");
        std::uint64_t traceCount = 0, traceDropped = 0;
        constexpr std::uint64_t traceLimit = 1000000;
        const auto elapsed = [&] {
            return std::chrono::duration<double>(Clock::now() - invocationStart).count();
        };
        diagnostics->trace = [&](const RefinementDiagnostics::TraceRecord& record) {
            if (!tracing)
                return;
            if (traceCount >= traceLimit) {
                ++traceDropped;
                return;
            }
            std::string after =
                record.afterExpression.empty() ? "null" : quote(record.afterExpression);
            const auto beforeScore = fitnessValue(record.beforeFitness);
            const auto afterScore = fitnessValue(record.afterFitness);
            std::string line = "{\"type\":\"fit\",\"sequence\":" + std::to_string(traceCount) +
                               ",\"generation\":" + std::to_string(record.generation) +
                               ",\"elapsed_seconds\":" + std::to_string(elapsed()) +
                               ",\"before_equation\":" + quote(record.beforeExpression) +
                               ",\"before_status\":" + quote(fitnessStatus(record.beforeFitness)) +
                               ",\"before_training_mse\":" + beforeScore +
                               ",\"after_equation\":" + after + ",\"after_status\":" +
                               quote(record.completed ? fitnessStatus(record.afterFitness)
                                                      : "unknown_fit_aborted") +
                               ",\"after_training_mse\":" +
                               (record.completed ? fitnessValue(record.afterFitness) : "null") +
                               ",\"fit_completed\":" + (record.completed ? "true" : "false") +
                               "}\n";
            try {
                writeAll(traceFd, line);
                ++traceCount;
            } catch (...) {
                ++traceDropped;
            }
        };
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
        cfg.generationSnapshot = [&](const SymbolicRegressionSnapshot& snapshot) {
            std::string record =
                "{\"type\":\"generation\",\"run_id\":" + quote(runId) +
                ",\"generation\":" + std::to_string(snapshot.generation) +
                ",\"elapsed_seconds\":" + std::to_string(elapsed()) + ",\"best_equation\":" +
                quote(
                    formatExpression(snapshot.best.expression(), ExpressionTextFormat::Canonical)) +
                ",\"best_training_mse\":" + decimal(snapshot.best.fitness()) +
                ",\"candidates\":" + jsonStringArray(snapshot.committedCandidates) + "}\n";
            int fd = ::open(snapshotPath.c_str(), O_WRONLY | O_CREAT | O_APPEND, 0644);
            if (fd < 0)
                throw std::runtime_error("cannot append committed snapshot");
            try {
                writeAll(fd, record);
                (void)::fsync(fd);
            } catch (...) {
                ::close(fd);
                throw;
            }
            (void)::close(fd);
            atomicWrite(snapshotPath.parent_path() / "latest.json", record);
            const auto committedElapsed = elapsed();
            const auto commitRecord =
                "{\"run_id\":" + quote(runId) +
                ",\"generation\":" + std::to_string(snapshot.generation) +
                ",\"snapshot_durable_by_elapsed_seconds\":" + decimal(committedElapsed) + "}\n";
            const auto commitPath = snapshotPath.parent_path() / "snapshot-commits.jsonl";
            int commitFd = ::open(commitPath.c_str(), O_WRONLY | O_CREAT | O_APPEND, 0644);
            if (commitFd < 0)
                throw std::runtime_error("cannot create snapshot commit receipt");
            try {
                writeAll(commitFd, commitRecord);
                if (::fsync(commitFd) != 0)
                    throw std::runtime_error("snapshot commit fsync failed");
            } catch (...) {
                (void)::close(commitFd);
                throw;
            }
            (void)::close(commitFd);
            return false;
        };
        SymbolicRegressionResult result;
        try {
            result = symbolicRegression(problem, cfg, random);
        } catch (...) {
            {
                std::lock_guard lock(mutex);
                done = true;
            }
            cv.notify_all();
            timer.join();
            if (traceFd >= 0)
                ::close(traceFd);
            throw;
        }
        {
            std::lock_guard lock(mutex);
            done = true;
        }
        cv.notify_all();
        timer.join();
        if (traceFd >= 0)
            (void)::close(traceFd);
        std::ostringstream resultJson;
        resultJson.precision(17);
        resultJson << "{\"run_id\":" << quote(runId) << ",\"seed\":" << seed
                   << ",\"status\":\"completed\",\"equation\":";
        if (result.best)
            resultJson << quote(
                formatExpression(result.best->expression(), ExpressionTextFormat::Canonical));
        else
            resultJson << "null";
        resultJson << ",\"training_mse\":";
        if (result.best)
            resultJson << result.best->fitness();
        else
            resultJson << "null";
        resultJson << ",\"nodes\":";
        if (result.best)
            resultJson << result.best->expression().nodeCount();
        else
            resultJson << "null";
        resultJson << ",\"candidate_evaluations\":" << result.candidateEvaluations
                   << ",\"training_loss_attempts\":" << result.trainingWork.lossAttempts
                   << ",\"fitting_loss_attempts\":" << result.trainingWork.fittingLossAttempts
                   << ",\"lm_objective_evaluations\":" << result.optimizerWork.objectiveEvaluations
                   << ",\"lm_jacobian_evaluations\":" << result.optimizerWork.jacobianEvaluations
                   << ",\"lm_arithmetic\":" << result.optimizerWork.mathematicalOperations
                   << ",\"attempted_generations\":" << result.attemptedGenerations
                   << ",\"published_generations\":" << result.publishedGenerations
                   << ",\"best_generation\":";
        if (result.bestGeneration)
            resultJson << *result.bestGeneration;
        else
            resultJson << "null";
        resultJson << ",\"stop\":" << quote(searchStopName(result.stoppingReason))
                   << ",\"trace_records\":" << traceCount << ",\"trace_dropped\":" << traceDropped
                   << ",\"pareto_frontier_configured\":false,\"cpu_seconds\":"
                   << double(std::clock() - cpu0) / CLOCKS_PER_SEC
                   << ",\"invocation_wall_seconds\":" << elapsed() << "}\n";
        fs::path candidateOutput(argv[4]);
        fs::create_directories(candidateOutput.parent_path());
        const auto candidateBytes = resultJson.str();
        atomicWrite(candidateOutput, candidateBytes);
        std::cout << candidateBytes;
        return result.best ? 0 : 4;
    } catch (const std::exception& e) {
        std::cerr << "adapter_error=" << e.what() << '\n';
        return 2;
    }
}
