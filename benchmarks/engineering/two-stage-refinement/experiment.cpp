#include <SymbolicRegression.hpp>
#include <bit>
#include <chrono>
#include <ctime>
#include <iomanip>
#include <iostream>
#include <map>
#include <numeric>
#include <set>
#include <sstream>

static double target(int w, double x, double z) {
    switch (w) {
    case 0:
        return 1.5 * x - .75;
    case 1:
        return .5 * x * x + 1.25 * z - .5;
    case 2:
        return (1.7 * x + .7) * (x - 1.2);
    default:
        return std::sin(1.2 * x) + .3;
    }
}
static std::string structureKey(const Expression& e) {
    std::string s;
    for (const auto& n : e.nodes()) {
        s += std::to_string((unsigned)n.kind()) + ":";
        if (n.kind() == ExpressionKind::Variable)
            s += "x" + std::to_string(n.variableIndex());
        if (n.kind() == ExpressionKind::Constant)
            s += "c";
        if (expressionPowerMetadata(n.kind()))
            s += "p" + std::to_string(n.exponent());
        s += ';';
    }
    return s;
}
static std::string exactKey(const Expression& e) {
    std::string s;
    for (const auto& n : e.nodes()) {
        s += std::to_string((unsigned)n.kind()) + ":";
        if (n.kind() == ExpressionKind::Variable)
            s += "x" + std::to_string(n.variableIndex());
        if (n.kind() == ExpressionKind::Constant)
            s += "c" + std::to_string(std::bit_cast<uint64_t>(n.constantValue()));
        if (expressionPowerMetadata(n.kind()))
            s += "p" + std::to_string(n.exponent());
        s += ';';
    }
    return s;
}
static ExpressionGrammar grammar(int w) {
    ExpressionGrammar g;
    g.initialMaxDepth = 4;
    if (w == 3)
        g.operators = {ExpressionKind::Add, ExpressionKind::Subtract, ExpressionKind::Multiply,
                       ExpressionKind::Sin, ExpressionKind::Cos};
    return g;
}
static Expression alternative(const Expression& e, int mode) {
    Expression q = e;
    size_t c = 0;
    for (size_t i = 0; i < e.nodeCount(); ++i)
        if (e.nodes()[i].kind() == ExpressionKind::Constant) {
            double v = mode == 1 ? .5 : (c++ % 2 ? -1. : 1.);
            if (mode == 1)
                ++c;
            q = q.withConstant(i, v);
        }
    return q;
}
struct Archived {
    Expression e;
    double loss;
    std::string structural;
};
struct FitRecord {
    size_t rank;
    int start;
    double startLoss, loss;
    uint64_t attempts, sweeps, proposals;
    ConstantFitStop stop;
    bool improved;
    std::string source;
};
static bool archiveLess(const Archived& a, const Archived& b) {
    if (a.loss != b.loss)
        return a.loss < b.loss;
    if (a.structural != b.structural)
        return a.structural < b.structural;
    return exactKey(a.e) < exactKey(b.e);
}
int main(int argc, char** argv) {
    if (argc < 4 || argc > 5) {
        std::cerr << "usage: experiment WORKLOAD SEED CONFIG(A|B|C) [trace]\n";
        return 2;
    }
    int w = std::stoi(argv[1]);
    unsigned seed = std::stoul(argv[2]);
    char mode = argv[3][0];
    size_t n = w == 0 ? 32 : 96;
    const bool trace = argc == 5 && std::string(argv[4]) == "trace";
    std::vector<RegressionRow> rows, test;
    for (size_t i = 0; i < n; ++i) {
        double x = -1.5 + 3. * i / (n - 1), z = -1. + 2. * ((i * 37) % n) / (n - 1);
        rows.push_back(
            {w == 1 ? std::vector<double>{x, z} : std::vector<double>{x}, target(w, x, z)});
    }
    for (size_t i = 0; i < 41; ++i) {
        double x = -1.47 + 2.94 * (i + .37) / 41., z = -.93 + 1.86 * ((i * 19 + 7) % 41) / 40.;
        test.push_back(
            {w == 1 ? std::vector<double>{x, z} : std::vector<double>{x}, target(w, x, z)});
    }
    auto p = RegressionProblem::create(rows), tp = RegressionProblem::create(test);
    SymbolicRegressionConfig c;
    c.population = 48;
    c.elites = 2;
    c.maxGenerationAttempts = 30;
    c.maxEvaluations = 1488;
    c.maxTrainingLossAttempts = mode == 'A' ? 12000 : 10800;
    c.grammar = grammar(w);
    ConstantFitConfig f;
    f.maxSweeps = 4;
    f.maxProposals = 64;
    f.maxLossAttempts = 64;
    f.lower = -2;
    f.upper = 2;
    c.fitting = f;
    if (mode == 'B') {
        SymbolicFinalRefinementConfig final;
        final.maxLossAttempts = 1200;
        final.fitting.emplace();
        final.fitting->lower = -2;
        final.fitting->upper = 2;
        final.fitting->initialStep = .5;
        final.fitting->minimumStep = 1e-10;
        final.fitting->maxSweeps = 128;
        final.fitting->maxProposals = 8192;
        final.fitting->maxLossAttempts = 400;
        c.maxTrainingLossAttempts = 12000;
        c.finalRefinement = final;
    }
    std::map<std::string, Archived> archive;
    std::set<std::string> seenS, seenE;
    std::vector<uint64_t> snapshotLoss;
    auto diagnostic = trace ? std::make_shared<RefinementDiagnostics>(4096)
                            : std::shared_ptr<RefinementDiagnostics>{};
    c.diagnostics = diagnostic;
    auto objective = std::make_shared<TrainingObjective>(p, c.maxTrainingLossAttempts, diagnostic);
    if ((mode == 'C') || trace)
        c.generationSnapshot = [&](const SymbolicRegressionSnapshot& s) {
            snapshotLoss.push_back(objective->work().lossAttempts);
            for (const auto& x : s.committedCandidates) {
                auto sk = structureKey(x.expression());
                seenS.insert(sk);
                seenE.insert(exactKey(x.expression()));
                if (mode == 'C') {
                    Archived candidate{x.expression(), x.fitness(), sk};
                    auto it = archive.find(sk);
                    if (it != archive.end()) {
                        if (archiveLess(candidate, it->second))
                            it->second = std::move(candidate);
                    } else if (archive.size() < 3)
                        archive.emplace(sk, std::move(candidate));
                    else {
                        auto worst = std::max_element(archive.begin(), archive.end(),
                                                      [](const auto& a, const auto& b) {
                                                          return archiveLess(a.second, b.second);
                                                      });
                        if (archiveLess(candidate, worst->second)) {
                            archive.erase(worst);
                            archive.emplace(sk, std::move(candidate));
                        }
                    }
                }
                if (trace)
                    std::cerr << "Q\t" << w << '\t' << seed << '\t' << mode << '\t' << s.generation
                              << '\t' << objective->work().lossAttempts << '\t'
                              << std::setprecision(17) << x.fitness() << '\t' << sk << '\t'
                              << x.text() << '\n';
            }
            return false;
        };
    RandomContext rng(seed);
    auto wall0 = std::chrono::steady_clock::now();
    auto cpu0 = std::clock();
    auto out = symbolicRegression(p, c, rng, objective);
    auto cpu1 = std::clock();
    auto wall1 = std::chrono::steady_clock::now();
    Expression incumbent = out.best->expression();
    double incumbentTrain = out.best->fitness();
    Expression chosen = incumbent;
    double chosenTrain = incumbentTrain;
    int chosenRank = -1, chosenStart = -1;
    uint64_t refineLoss = 0;
    uint64_t totalFits = out.trainingWork.fittingInvocations;
    std::vector<FitRecord> fitRecords;
    std::vector<Archived> candidates;
    for (auto& [k, v] : archive)
        candidates.push_back(v);
    std::sort(candidates.begin(), candidates.end(), [](auto& a, auto& b) {
        if (a.loss != b.loss)
            return a.loss < b.loss;
        return a.structural < b.structural;
    });
    if (candidates.size() > 3)
        candidates.erase(candidates.begin() + 3, candidates.end());
    std::string incumbentText = incumbent.toString();
    size_t incumbentNodes = incumbent.nodeCount();
    if (mode == 'B') {
        incumbentTrain = out.finalRefinementWork.incumbentFitness.value_or(incumbentTrain);
        incumbentText = out.finalRefinementWork.incumbentExpression;
        incumbentNodes = out.finalRefinementWork.incumbentNodeCount;
        refineLoss = out.finalRefinementWork.lossAttempts;
        chosen = out.best->expression();
        chosenTrain = out.best->fitness();
        chosenRank = out.finalRefinementWork.selectedStructure
                         ? int(*out.finalRefinementWork.selectedStructure)
                         : -1;
        chosenStart = chosenRank < 0 ? -1 : 0;
        for (const auto& a : out.finalRefinementWork.attempts)
            fitRecords.push_back({a.structure, 0, a.startingLoss, a.finalLoss, a.lossAttempts,
                                  a.sweeps, a.proposals, a.stop, a.improved, a.startingExpression});
    }
    if (mode == 'C' && !candidates.empty() && incumbentTrain != 0.0) {
        auto refineObjective = std::make_shared<TrainingObjective>(p, 1200, diagnostic);
        ConstantFitConfig rf;
        rf.lower = -2;
        rf.upper = 2;
        rf.initialStep = .5;
        rf.minimumStep = 1e-10;
        rf.maxSweeps = 128;
        rf.maxProposals = 8192;
        rf.maxLossAttempts = 1200;
        for (size_t rank = 0; rank < candidates.size(); ++rank) {
            const uint64_t slotBudget = 1200 / 3 + (rank < 1200 % 3 ? 1 : 0);
            for (int start = 0; start < (mode == 'B' ? 1 : 3); ++start) {
                uint64_t startBudget =
                    mode == 'B' ? slotBudget : (slotBudget / 3 + (start < slotBudget % 3 ? 1 : 0));
                if (!startBudget || !refineObjective->remaining())
                    continue;
                auto e = start ? alternative(candidates[rank].e, start) : candidates[rank].e;
                rf.maxLossAttempts = std::min(startBudget, refineObjective->remaining());
                auto fit = fitConstants(e, *refineObjective, rf);
                ++totalFits;
                fitRecords.push_back({rank, start, fit.startingLoss.score(), fit.loss.score(),
                                      fit.lossAttempts, fit.sweeps, fit.proposals, fit.stop,
                                      fit.improved, candidates[rank].e.toString()});
                if (fit.loss.score() < chosenTrain) {
                    chosen = fit.expression;
                    chosenTrain = fit.loss.score();
                    chosenRank = (int)rank;
                    chosenStart = start;
                }
            }
        }
        refineLoss = refineObjective->work().lossAttempts;
    }
    auto train = chosenTrain;
    auto testLoss = tp->measure(chosen).loss.score();
    auto cpu2 = std::clock();
    auto wall2 = std::chrono::steady_clock::now();
    std::ostringstream rs;
    rs << rng.engine();
    uint64_t h = 1469598103934665603ULL;
    for (unsigned char b : rs.str()) {
        h ^= b;
        h *= 1099511628211ULL;
    }
    const uint64_t evolutionaryLoss =
        mode == 'B' ? out.trainingWork.lossAttempts - refineLoss : out.trainingWork.lossAttempts;
    const size_t finalStructures =
        mode == 'B' ? out.finalRefinementWork.structures : candidates.size();
    const uint64_t evolutionaryFits =
        mode == 'B' ? out.trainingWork.fittingInvocations - out.finalRefinementWork.fittingStarts
                    : out.trainingWork.fittingInvocations;
    std::cout << std::setprecision(17) << "RUN\t" << w << '\t' << seed << '\t' << mode << '\t'
              << out.initialBestMSE.value_or(INFINITY) << '\t' << incumbentTrain << '\t' << train
              << '\t' << testLoss << '\t' << incumbentNodes << '\t' << chosen.nodeCount() << '\t'
              << evolutionaryLoss << '\t' << refineLoss << '\t' << out.candidateEvaluations << '\t'
              << out.publishedGenerations << '\t' << out.attemptedGenerations << '\t'
              << out.unpublishedLossAttempts << '\t' << evolutionaryFits << '\t' << totalFits
              << '\t' << finalStructures << '\t' << chosenRank << '\t' << chosenStart << '\t'
              << double(cpu1 - cpu0) / CLOCKS_PER_SEC << '\t'
              << std::chrono::duration<double>(wall1 - wall0).count() << '\t'
              << double(cpu2 - cpu0) / CLOCKS_PER_SEC << '\t'
              << std::chrono::duration<double>(wall2 - wall0).count() << '\t' << seenS.size()
              << '\t' << seenE.size() << '\t' << h << '\t' << incumbentText << '\t'
              << chosen.toString() << '\t' << searchStopName(out.stoppingReason) << '\n';
    const uint64_t finalStarts = fitRecords.size(),
                   finalImproved = std::count_if(fitRecords.begin(), fitRecords.end(),
                                                 [](const auto& f) { return f.improved; });
    const uint64_t finalProbeLoss = refineLoss > finalStarts ? refineLoss - finalStarts : 0;
    const uint64_t evoLoss =
        mode == 'B' ? out.trainingWork.lossAttempts - refineLoss : out.trainingWork.lossAttempts;
    const uint64_t evoFitLoss = mode == 'B' ? out.trainingWork.fittingLossAttempts - refineLoss
                                            : out.trainingWork.fittingLossAttempts;
    const uint64_t evoFitBase = mode == 'B' ? out.trainingWork.fittingBaselineAttempts - finalStarts
                                            : out.trainingWork.fittingBaselineAttempts;
    const uint64_t evoFitProbe = mode == 'B'
                                     ? out.trainingWork.fittingProbeAttempts - finalProbeLoss
                                     : out.trainingWork.fittingProbeAttempts;
    const uint64_t evoFitCalls = mode == 'B' ? out.trainingWork.fittingInvocations - finalStarts
                                             : out.trainingWork.fittingInvocations;
    const uint64_t evoFitImproved = mode == 'B' ? out.trainingWork.fittingImproved - finalImproved
                                                : out.trainingWork.fittingImproved;
    std::cout << "WORK\t" << w << '\t' << seed << '\t' << mode << '\t' << evoLoss << '\t'
              << out.trainingWork.ordinaryLossAttempts << '\t' << evoFitLoss << '\t' << evoFitBase
              << '\t' << evoFitProbe << '\t' << evoFitCalls << '\t' << evoFitImproved << '\t'
              << refineLoss << '\t' << finalStarts << '\t' << finalImproved << '\t' << finalStarts
              << '\t' << finalProbeLoss << '\t' << out.optimizerWork.jacobianEvaluations << '\t'
              << std::accumulate(fitRecords.begin(), fitRecords.end(), uint64_t{0},
                                 [](uint64_t n, const auto& f) { return n + f.proposals; })
              << '\t' << out.trainingWork.proposals << '\t' << out.trainingWork.accepted << '\t'
              << out.trainingWork.invalid << '\t' << out.trainingWork.infeasible << '\t'
              << out.trainingWork.duplicates << '\t' << out.optimizerWork.objectiveEvaluations
              << '\t' << out.optimizerWork.forwardEvaluations << '\t'
              << out.optimizerWork.derivativeEvaluations << '\t' << out.optimizerWork.rowsProcessed
              << '\t' << out.optimizerWork.parameterUpdates << '\t'
              << out.optimizerWork.linearSolves << '\t' << out.optimizerWork.acceptedSteps << '\t'
              << out.optimizerWork.rejectedSteps << '\t' << out.optimizerWork.mathematicalOperations
              << '\t' << out.optimizerWork.linearAlgebraOperations << '\n';
    if (mode == 'B')
        std::cout << "STAGE\t" << w << '\t' << seed << '\t' << mode << '\t' << std::setprecision(17)
                  << out.finalRefinementWork.cpuSeconds << '\t'
                  << out.finalRefinementWork.elapsedSeconds << '\n';
    if (trace)
        std::cerr << "D\t" << w << '\t' << seed << '\t' << mode << '\t'
                  << diagnostic->datasetSeconds << '\t' << diagnostic->fittingDatasetSeconds << '\t'
                  << diagnostic->fittingSeconds << '\t' << diagnostic->preparationSeconds << '\t'
                  << diagnostic->generationSeconds << '\t' << diagnostic->publicationSeconds << '\t'
                  << diagnostic->observed << '\t' << diagnostic->untracked << '\t'
                  << diagnostic->capacityDrops << '\t' << diagnostic->repeated << '\t'
                  << diagnostic->repeatLosses << '\t' << diagnostic->repeatNoChangeLosses << '\t'
                  << diagnostic->repeatImproved << '\n';
    for (const auto& f : fitRecords)
        std::cout << "FIT\t" << w << '\t' << seed << '\t' << mode << '\t' << f.rank << '\t'
                  << f.start << '\t' << std::setprecision(17) << f.startLoss << '\t' << f.loss
                  << '\t' << f.attempts << '\t' << f.sweeps << '\t' << f.proposals << '\t'
                  << constantFitStopName(f.stop) << '\t' << f.improved << '\t' << f.source << '\n';
    for (size_t i = 0; i < candidates.size(); ++i)
        std::cout << "ARCH\t" << w << '\t' << seed << '\t' << mode << '\t' << i << '\t'
                  << std::setprecision(17) << candidates[i].loss << '\t'
                  << candidates[i].e.nodeCount() << '\t' << candidates[i].e.toString() << '\n';
    const uint64_t combinedLoss =
        mode == 'B' ? out.trainingWork.lossAttempts : out.trainingWork.lossAttempts + refineLoss;
    return combinedLoss > 12000 ? 3 : 0;
}
