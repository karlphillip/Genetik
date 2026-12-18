#define GENETIK_JOINT_FEATURE_SELECTION_NO_MAIN
#include "joint_feature_selection.cpp"
#include <ExpressionParsing.hpp>

#ifdef GENETIK_ALLOC_DIAGNOSTICS
#include <atomic>
#include <cstdlib>
#include <new>
namespace constructor_alloc_diagnostic {
inline std::atomic<bool> active{false};
inline std::atomic<std::uint64_t> calls{0};
inline std::atomic<std::uint64_t> bytes{0};
inline void* allocate(std::size_t size) {
    if (void* p = std::malloc(size ? size : 1)) {
        if (active.load(std::memory_order_relaxed)) {
            calls.fetch_add(1, std::memory_order_relaxed);
            bytes.fetch_add(size, std::memory_order_relaxed);
        }
        return p;
    }
    throw std::bad_alloc();
}
} // namespace constructor_alloc_diagnostic
void* operator new(std::size_t n) {
    return constructor_alloc_diagnostic::allocate(n);
}
void* operator new[](std::size_t n) {
    return constructor_alloc_diagnostic::allocate(n);
}
void operator delete(void* p) noexcept {
    std::free(p);
}
void operator delete[](void* p) noexcept {
    std::free(p);
}
void operator delete(void* p, std::size_t) noexcept {
    std::free(p);
}
void operator delete[](void* p, std::size_t) noexcept {
    std::free(p);
}
void constructorAllocationStart() {
    constructor_alloc_diagnostic::calls.store(0, std::memory_order_relaxed);
    constructor_alloc_diagnostic::bytes.store(0, std::memory_order_relaxed);
    constructor_alloc_diagnostic::active.store(true, std::memory_order_relaxed);
}
void constructorAllocationStop() {
    constructor_alloc_diagnostic::active.store(false, std::memory_order_relaxed);
}
#endif

#include <charconv>
#include <filesystem>

namespace {
std::uint64_t mixSeed(std::uint64_t x) {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}
std::size_t nodeCount(const Expression& e) {
    return e.nodeCount();
}
struct Candidate {
    Expression expression;
    double train = std::numeric_limits<double>::infinity();
    double test = std::numeric_limits<double>::infinity();
    std::size_t nodes = 0;
    std::size_t restart = 0;
    std::string source;
    Candidate() : expression(Expression::variable(0, 1, ExpressionLimits{31, 6, 2})) {}
};
struct Improvement {
    std::uint64_t generation = 0, lossAttempts = 0;
    double cpu = 0, trainingMse = std::numeric_limits<double>::infinity();
};
bool better(const Candidate& a, const Candidate& b) {
    if (a.train != b.train)
        return a.train < b.train;
    if (a.nodes != b.nodes)
        return a.nodes < b.nodes;
    if (a.expression.toString() != b.expression.toString())
        return a.expression.toString() < b.expression.toString();
    return a.restart < b.restart;
}
std::string key(const Expression& e) {
    return structureKey(e);
}
struct Run {
    std::string arm;
    std::uint64_t seed;
    std::uint64_t attempts = 0, finalAttempts = 0, candidates = 0, generations = 0;
    std::uint64_t attemptedGenerations = 0, publishedGenerations = 0, unpublishedLoss = 0;
    std::uint64_t uniqueCommitted = 0;
    std::uint64_t initializerWork = 0;
    std::uint64_t fittingInvocations = 0, fittingLossAttempts = 0;
    std::uint64_t finalFittingStarts = 0, finalFittingLossAttempts = 0;
    double initializerCpu = 0;
    double cpu = 0, wall = 0, initialTrain = std::numeric_limits<double>::infinity();
    double evolutionTrain = std::numeric_limits<double>::infinity();
    double evolutionTest = std::numeric_limits<double>::infinity();
    double evolutionCpu = 0;
    std::string evolutionExpression;
    double firstTrainRecoveryCpu = -1;
    double firstTestRecoveryCpu = -1;
    bool anyTrainRecovery = false, anyTestRecovery = false;
    bool generatedTestRecovery = false, initialBatchTestRecovery = false;
    double initialTest = std::numeric_limits<double>::infinity();
    bool initialStructurePresentLater = false, finalStructureInInitialBatch = false;
    std::string initialExpression;
    std::size_t initialNodes = 0;
    std::string initialStructure;
    Candidate chosen;
    std::string stop;
    std::uint64_t rng = 0;
    std::vector<std::string> initials;
    std::vector<std::string> structureKeys;
    std::vector<Improvement> improvements;
};
Run oneSearch(const Workload& workload, int w, std::uint64_t seed, std::string arm,
              std::uint64_t lossBudget, std::uint64_t genBudget, std::uint64_t finalReserve,
              double cpuCap, const std::shared_ptr<const RegressionProblem>& testing) {
    Run rec;
    rec.arm = arm;
    rec.seed = seed;
    auto cfg = baseConfig(workload, true);
    cfg.maxTrainingLossAttempts = lossBudget;
    cfg.maxGenerationAttempts = genBudget;
    const auto evalScale = std::max<std::uint64_t>(1, (lossBudget * 1488) / 12000);
    cfg.maxEvaluations = std::max<std::uint64_t>(cfg.population, evalScale);
    cfg.finalRefinement->maxLossAttempts = std::min(finalReserve, lossBudget / 4);
    InitialExpressionProvider provider;
    if (arm == "F") {
        cfg.initialExpressionSlots =
            std::getenv("GENETIK_CONSTRUCTOR_SLOTS")
                ? static_cast<std::size_t>(std::stoull(std::getenv("GENETIK_CONSTRUCTOR_SLOTS")))
                : 8;
        cfg.maximumInitializerWorkUnits = kInitializerWorkLimit;
        provider = [&](const RegressionProblem& p, std::size_t count, std::uint64_t) {
#ifdef GENETIK_ALLOC_DIAGNOSTICS
            const bool countAllocations = std::getenv("GENETIK_COUNT_ALLOCATIONS") != nullptr;
            if (countAllocations)
                constructorAllocationStart();
#endif
            const auto t0 = processCpu();
            const auto beam =
                std::getenv("GENETIK_CONSTRUCTOR_BEAM")
                    ? static_cast<std::size_t>(std::stoull(std::getenv("GENETIK_CONSTRUCTOR_BEAM")))
                    : 4;
            const double initializerFraction =
                std::getenv("GENETIK_CONSTRUCTOR_CPU_FRACTION")
                    ? std::stod(std::getenv("GENETIK_CONSTRUCTOR_CPU_FRACTION"))
                    : 0.30;
            if (!(initializerFraction >= 0.0 && initializerFraction <= 0.70))
                throw std::invalid_argument("constructor CPU fraction must be in [0, 0.70]");
            auto built = buildJointCandidates(p, workload.grammar, false, seed, count, beam,
                                              cpuCap > 0 ? cpuCap * initializerFraction : 0.0);
#ifdef GENETIK_ALLOC_DIAGNOSTICS
            if (countAllocations) {
                constructorAllocationStop();
                std::cout << "ALLOC\t" << w << '\t' << seed << '\t'
                          << constructor_alloc_diagnostic::calls.load(std::memory_order_relaxed)
                          << '\t'
                          << constructor_alloc_diagnostic::bytes.load(std::memory_order_relaxed)
                          << '\n';
            }
#endif
            if (std::getenv("GENETIK_PROFILE_CONSTRUCTOR"))
                printBuilder(w, seed, 'F', built.stats, peakRssBytes(), "profile");
            rec.initializerCpu = processCpu() - t0;
            rec.initializerWork = built.batch.workUnits;
            rec.initials = built.stats.selectedEquations;
            return std::move(built.batch);
        };
    }
    auto objective = std::make_shared<TrainingObjective>(workload.training, lossBudget);
    std::set<std::string> structures;
    std::set<std::string> potentiallySuccessfulKeys;
    std::vector<std::pair<Expression, double>> potentiallySuccessfulCandidates;
    const auto cpu0 = processCpu();
    const auto wall0 = Clock::now();
    double lastTrain = std::numeric_limits<double>::infinity();
    cfg.generationSnapshot = [&](const SymbolicRegressionSnapshot& snap) {
        rec.generations = std::max<std::uint64_t>(rec.generations, snap.generation);
        const double now = processCpu() - cpu0;
        const double bestScore = snap.best.fitnessState() == FitnessState::Valid
                                     ? snap.best.fitness()
                                     : std::numeric_limits<double>::infinity();
        if (snap.generation == 0) {
            rec.initialTrain = bestScore;
            rec.initialExpression = snap.best.expression().toString();
            rec.initialNodes = snap.best.expression().nodeCount();
            rec.initialStructure = key(snap.best.expression());
        }
        if (bestScore <= 1e-4) {
            rec.anyTrainRecovery = true;
            if (rec.firstTrainRecoveryCpu < 0)
                rec.firstTrainRecoveryCpu = now;
        }
        if (bestScore < lastTrain) {
            lastTrain = bestScore;
            rec.improvements.push_back(
                {snap.generation, objective->work().lossAttempts, now, bestScore});
        }
        for (const auto& c : snap.committedCandidates) {
            const auto k = key(c.expression());
            structures.insert(k);
            if (snap.generation > 0 && k == rec.initialStructure)
                rec.initialStructurePresentLater = true;
            if (c.fitnessState() == FitnessState::Valid && c.fitness() <= 1e-4 &&
                potentiallySuccessfulKeys.insert(genetik_detail::expressionExactKey(c.expression()))
                    .second)
                potentiallySuccessfulCandidates.emplace_back(c.expression(), now);
        }
        if (cpuCap > 0 && now >= cpuCap * .82)
            objective->setPhaseMaximum(objective->work().lossAttempts);
        return false;
    };
    RandomContext rng(seed);
    auto result = symbolicRegression(workload.training, cfg, rng, objective,
                                     provider ? provider : InitialExpressionProvider{});
    rec.cpu = processCpu() - cpu0;
    rec.wall = std::chrono::duration<double>(Clock::now() - wall0).count();
    rec.attempts = result.trainingWork.lossAttempts;
    rec.finalAttempts = result.finalRefinementWork.lossAttempts;
    rec.candidates = result.candidateEvaluations;
    rec.attemptedGenerations = result.attemptedGenerations;
    rec.publishedGenerations = result.publishedGenerations;
    rec.unpublishedLoss = result.unpublishedLossAttempts;
    rec.fittingInvocations = result.trainingWork.fittingInvocations;
    rec.fittingLossAttempts = result.trainingWork.fittingLossAttempts;
    rec.finalFittingStarts = result.finalRefinementWork.fittingStarts;
    for (const auto& attempt : result.finalRefinementWork.attempts)
        rec.finalFittingLossAttempts += attempt.lossAttempts;
    rec.uniqueCommitted = structures.size();
    rec.structureKeys.assign(structures.begin(), structures.end());
    rec.stop = searchStopName(result.stoppingReason);
    rec.rng = rngDigest(rng.engine());
    if (result.finalRefinementWork.incumbentFitness)
        rec.evolutionTrain = *result.finalRefinementWork.incumbentFitness;
    else if (result.best && result.best->fitnessState() == FitnessState::Valid)
        rec.evolutionTrain = result.best->fitness();
    rec.evolutionExpression = result.finalRefinementWork.incumbentExpression;
    rec.evolutionCpu = std::max(0.0, rec.cpu - result.finalRefinementWork.cpuSeconds);
    if (!rec.evolutionExpression.empty()) {
        try {
            const auto beforeFinal =
                parseExpression(rec.evolutionExpression, workload.training->dimensions(), {},
                                workload.training->limits());
            rec.evolutionTest = scoreOrInfinity(testing->measure(beforeFinal).loss);
        } catch (...) {}
    }
    if (!rec.initialExpression.empty()) {
        try {
            const auto initial =
                parseExpression(rec.initialExpression, workload.training->dimensions(), {},
                                workload.training->limits());
            rec.initialTest = scoreOrInfinity(testing->measure(initial).loss);
        } catch (...) {}
    }
    for (const auto& [candidate, candidateCpu] : potentiallySuccessfulCandidates)
        if (scoreOrInfinity(testing->measure(candidate).loss) <= 1e-4) {
            rec.generatedTestRecovery = true;
            if (rec.firstTestRecoveryCpu < 0 || candidateCpu < rec.firstTestRecoveryCpu)
                rec.firstTestRecoveryCpu = candidateCpu;
        }
    for (const auto& text : rec.initials) {
        try {
            const auto candidate = parseExpression(text, workload.training->dimensions(), {},
                                                   workload.training->limits());
            if (scoreOrInfinity(testing->measure(candidate).loss) <= 1e-4)
                rec.initialBatchTestRecovery = true;
        } catch (...) {}
    }
    if (rec.initialBatchTestRecovery &&
        (rec.firstTestRecoveryCpu < 0 || rec.initializerCpu < rec.firstTestRecoveryCpu))
        rec.firstTestRecoveryCpu = rec.initializerCpu;
    if (result.best) {
        rec.chosen.expression = result.best->expression();
        rec.chosen.train = result.best->fitnessState() == FitnessState::Valid
                               ? result.best->fitness()
                               : std::numeric_limits<double>::infinity();
        rec.chosen.test = scoreOrInfinity(testing->measure(rec.chosen.expression).loss);
        rec.chosen.nodes = nodeCount(rec.chosen.expression);
        rec.chosen.restart = 0;
        rec.chosen.source = "evolution_or_final";
        const auto finalStructure = key(rec.chosen.expression);
        rec.finalStructureInInitialBatch =
            finalStructure == rec.initialStructure ||
            std::any_of(rec.initials.begin(), rec.initials.end(), [&](const auto& text) {
                try {
                    return key(parseExpression(text, workload.training->dimensions(), {},
                                               workload.training->limits())) == finalStructure;
                } catch (...) {
                    return false;
                }
            });
        rec.anyTestRecovery = rec.chosen.test <= 1e-4;
        if (rec.anyTestRecovery && rec.firstTestRecoveryCpu < 0)
            rec.firstTestRecoveryCpu = rec.cpu;
        rec.anyTrainRecovery = rec.anyTrainRecovery || rec.chosen.train <= 1e-4;
        if (rec.firstTrainRecoveryCpu < 0 && rec.chosen.train <= 1e-4)
            rec.firstTrainRecoveryCpu = rec.cpu;
    }
    return rec;
}
struct Summary {
    Candidate selected;
    std::vector<Run> runs;
    double totalCpu = 0, totalWall = 0;
    std::size_t uniqueAcross = 0;
    double meanJaccard = 0;
};
Summary searchSet(const Workload& workload, int w, std::uint64_t groupSeed, std::string arm,
                  unsigned restarts, std::uint64_t totalLoss, std::uint64_t totalGenerationAttempts,
                  std::uint64_t totalReserve, double totalCpuCap) {
    Summary out;
    const auto perLoss = totalLoss / restarts;
    const auto remLoss = totalLoss % restarts;
    const auto baseGen = totalGenerationAttempts / restarts;
    const auto remGen = totalGenerationAttempts % restarts;
    const auto perReserve = std::min<std::uint64_t>(totalReserve / restarts, perLoss / 4);
    const auto perCpuCap = totalCpuCap > 0 ? totalCpuCap / restarts : 0;
    std::set<std::string> unionStructures;
    for (unsigned i = 0; i < restarts; ++i) {
        const auto subSeed = mixSeed(groupSeed ^ (0xd1b54a32d192ed03ULL * (i + 1)));
        const auto elapsedBefore = out.totalCpu;
        const auto perGen = std::max<std::uint64_t>(1, baseGen + (i < remGen));
        auto r = oneSearch(workload, w, subSeed, arm, perLoss + (i < remLoss), perGen, perReserve,
                           perCpuCap, workload.testing);
        if (r.firstTrainRecoveryCpu >= 0)
            r.firstTrainRecoveryCpu += elapsedBefore;
        if (r.firstTestRecoveryCpu >= 0)
            r.firstTestRecoveryCpu += elapsedBefore;
        r.chosen.restart = i;
        out.totalCpu += r.cpu;
        out.totalWall += r.wall;
        unionStructures.insert(r.structureKeys.begin(), r.structureKeys.end());
        if (out.runs.empty() || better(r.chosen, out.selected))
            out.selected = r.chosen;
        out.runs.push_back(std::move(r));
    }
    out.uniqueAcross = unionStructures.size();
    double jaccardSum = 0;
    std::size_t jaccardPairs = 0;
    for (std::size_t i = 0; i < out.runs.size(); ++i)
        for (std::size_t j = i + 1; j < out.runs.size(); ++j) {
            std::vector<std::string> intersection;
            std::set_intersection(
                out.runs[i].structureKeys.begin(), out.runs[i].structureKeys.end(),
                out.runs[j].structureKeys.begin(), out.runs[j].structureKeys.end(),
                std::back_inserter(intersection));
            const auto joined = out.runs[i].structureKeys.size() +
                                out.runs[j].structureKeys.size() - intersection.size();
            jaccardSum += joined ? static_cast<double>(intersection.size()) / joined : 1.0;
            ++jaccardPairs;
        }
    out.meanJaccard = jaccardPairs ? jaccardSum / jaccardPairs : 0;
    return out;
}
Workload makeIndependentWorkload(int w, std::uint64_t dataSeed) {
    const std::size_t n = w == 0 ? 32 : 96;
    const bool two = w == 1 || w >= 4;
    auto sample = [&](std::uint64_t seed, std::size_t count) {
        std::mt19937_64 engine(seed);
        std::uniform_real_distribution<double> xdist(-1.5, 1.5), zdist(-1.0, 1.0);
        std::vector<RegressionRow> rows;
        rows.reserve(count);
        for (std::size_t i = 0; i < count; ++i) {
            const double x = xdist(engine), z = zdist(engine);
            rows.push_back(
                {two ? std::vector<double>{x, z} : std::vector<double>{x}, target(w, x, z)});
        }
        return rows;
    };
    ExpressionLimits limits{31, 6, 2};
    auto training = RegressionProblem::create(sample(dataSeed, n), limits);
    auto testing = RegressionProblem::create(sample(dataSeed ^ 0xa0761d6478bd642fULL, 41), limits);
    return {std::move(training), std::move(testing), grammar(w)};
}
} // namespace

int main(int argc, char** argv) {
    if (argc < 7 || argc > 10) {
        std::cerr
            << "usage: restart_experiment WORKLOAD GROUP_SEED ARM(A|B|C|D|E|F) RESTARTS TOTAL_LOSS "
               "TOTAL_GENERATION_ATTEMPTS [TOTAL_RESERVE] [CPU_CAP_SECONDS] [DATASET_SEED]\n";
        return 2;
    }
    const int w = std::stoi(argv[1]);
    const auto group = std::stoull(argv[2]);
    const std::string arm = argv[3];
    const auto restarts = static_cast<unsigned>(std::stoul(argv[4]));
    const auto totalLoss = std::stoull(argv[5]);
    const auto totalGen = std::stoull(argv[6]);
    const auto totalReserve = argc >= 8 ? std::stoull(argv[7]) : 1200;
    const auto cpuCap = argc >= 9 ? std::stod(argv[8]) : 0.0;
    const auto datasetSeed = argc >= 10 ? std::stoull(argv[9]) : 0;
    const bool supportedWorkload = w >= 0 && w <= 10;
    if (!supportedWorkload ||
        (arm != "A" && arm != "B" && arm != "C" && arm != "D" && arm != "E" && arm != "F") ||
        restarts == 0 || totalLoss < restarts * 2)
        return 2;
    auto workload = datasetSeed ? makeIndependentWorkload(w, datasetSeed) : makeWorkload(w);
    const auto start = processCpu();
    const auto wall = Clock::now();
    auto summary =
        searchSet(workload, w, group, arm, restarts, totalLoss, totalGen, totalReserve, cpuCap);
    bool anyTrain = false, anyTest = false, anyGeneratedTest = false;
    double firstRecovery = -1;
    std::uint64_t attempts = 0, refineAttempts = 0, candidates = 0, generations = 0, unique = 0;
    std::uint64_t attemptedGenerations = 0, publishedGenerations = 0, unpublishedLoss = 0;
    for (std::size_t i = 0; i < summary.runs.size(); ++i) {
        const auto& r = summary.runs[i];
        attempts += r.attempts;
        refineAttempts += r.finalAttempts;
        candidates += r.candidates;
        generations += r.generations;
        unique += r.uniqueCommitted;
        attemptedGenerations += r.attemptedGenerations;
        publishedGenerations += r.publishedGenerations;
        unpublishedLoss += r.unpublishedLoss;
        anyTrain |= r.anyTrainRecovery;
        anyTest |= r.anyTestRecovery;
        anyGeneratedTest |= r.generatedTestRecovery || r.initialBatchTestRecovery;
        if (r.firstTrainRecoveryCpu >= 0 &&
            (firstRecovery < 0 || r.firstTrainRecoveryCpu < firstRecovery))
            firstRecovery = r.firstTrainRecoveryCpu;
        std::cout << std::setprecision(17) << "RESTART\t" << w << '\t' << group << '\t' << arm
                  << '\t' << i << '\t' << r.seed << '\t' << r.initialTrain << '\t' << r.initialTest
                  << '\t' << r.initialNodes << '\t' << r.evolutionTrain << '\t' << r.evolutionTest
                  << '\t' << r.evolutionCpu << '\t' << r.chosen.train << '\t' << r.chosen.test
                  << '\t' << r.chosen.nodes << '\t' << r.anyTrainRecovery << '\t'
                  << r.anyTestRecovery << '\t' << r.initialBatchTestRecovery << '\t'
                  << r.generatedTestRecovery << '\t' << r.attempts << '\t' << r.finalAttempts
                  << '\t' << r.candidates << '\t' << r.attemptedGenerations << '\t'
                  << r.publishedGenerations << '\t' << r.unpublishedLoss << '\t'
                  << r.uniqueCommitted << '\t' << r.cpu << '\t' << r.wall << '\t'
                  << r.firstTrainRecoveryCpu << '\t' << r.firstTestRecoveryCpu << '\t'
                  << r.initializerCpu << '\t' << r.initializerWork << '\t'
                  << r.initialStructurePresentLater << '\t' << r.finalStructureInInitialBatch
                  << '\t' << r.stop << '\t' << r.rng << '\t' << r.initialExpression << '\t'
                  << r.evolutionExpression << '\t' << r.chosen.expression.toString() << '\t'
                  << r.fittingInvocations << '\t' << r.fittingLossAttempts << '\t'
                  << r.finalFittingStarts << '\t' << r.finalFittingLossAttempts << '\n';
        for (const auto& imp : r.improvements)
            std::cout << "TRACE\t" << w << '\t' << group << '\t' << arm << '\t' << i << '\t'
                      << imp.generation << '\t' << imp.lossAttempts << '\t' << std::setprecision(17)
                      << imp.cpu << '\t' << imp.trainingMse << '\n';
        for (const auto& e : r.initials)
            std::cout << "INITIAL\t" << w << '\t' << group << '\t' << arm << '\t' << i << '\t' << e
                      << '\n';
    }
    const auto cpuOver = cpuCap > 0 ? std::max(0.0, summary.totalCpu - cpuCap) : 0.0;
    const auto cpuUnused = cpuCap > 0 ? std::max(0.0, cpuCap - summary.totalCpu) : 0.0;
    const double firstTestRecovery = std::accumulate(
        summary.runs.begin(), summary.runs.end(), -1.0, [](double bestCpu, const Run& run) {
            return run.firstTestRecoveryCpu >= 0 &&
                           (bestCpu < 0 || run.firstTestRecoveryCpu < bestCpu)
                       ? run.firstTestRecoveryCpu
                       : bestCpu;
        });
    std::cout << std::setprecision(17) << "SET\t" << w << '\t' << group << '\t' << arm << '\t'
              << restarts << '\t' << totalLoss << '\t' << attempts << '\t'
              << (attempts >= totalLoss ? 0 : totalLoss - attempts) << '\t' << refineAttempts
              << '\t' << candidates << '\t' << attemptedGenerations << '\t' << publishedGenerations
              << '\t' << unpublishedLoss << '\t' << generations << '\t' << unique << '\t'
              << summary.uniqueAcross << '\t' << summary.meanJaccard << '\t'
              << summary.selected.train << '\t' << summary.selected.test << '\t'
              << summary.selected.nodes << '\t' << anyTrain << '\t' << anyTest << '\t'
              << anyGeneratedTest << '\t' << firstRecovery << '\t' << firstTestRecovery << '\t'
              << summary.totalCpu << '\t' << summary.totalWall << '\t' << cpuCap << '\t'
              << cpuUnused << '\t' << cpuOver << '\t' << (processCpu() - start) << '\t'
              << std::chrono::duration<double>(Clock::now() - wall).count() << '\t'
              << summary.selected.restart << '\t' << summary.selected.expression.toString() << '\n';
}
