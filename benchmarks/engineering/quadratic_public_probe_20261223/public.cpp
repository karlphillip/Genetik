// Engineering smoke only. Reuse precisely the published synthetic law and row generators.
#define main archived_compact_main
#include "reference/compact_api_probe_confirmation.cpp"
#undef main
#include <quadratic_fitter.hpp>
#include <stdexcept>

namespace q = genetik_quadratic_probe;
namespace {
void require(bool ok) {
    if (!ok) throw std::runtime_error("public smoke invariant failed");
}

double loss(const RegressionProblem& p, const Expression& e) {
    auto f = p.measure(e).loss;
    require(f.state() == FitnessState::Valid);
    return f.score();
}

void run(std::size_t i) {
    const auto& spec = specs[i];
    const std::uint64_t dataset = 2026122300 + i;
    const auto seed = static_cast<std::uint32_t>(40601 + i);
    const auto train = RegressionProblem::create(rowsFor(i, spec.rows, dataset, dataset, 0), {31,6,2});
    SymbolicRegressionConfig cfg;
    cfg.grammar = grammar();
    cfg.population = 48;
    cfg.elites = 2;
    cfg.maxGenerationAttempts = 4;
    cfg.maxTrainingLossAttempts = cfg.maxEvaluations = 600000;
    cfg.initialExpressionSlots = 2;
    cfg.maximumInitializerWorkUnits = 100000000;
    cfg.fitting.emplace();
    auto& fit = *cfg.fitting;
    fit.lower = -2;
    fit.upper = 2;
    fit.initialStep = .5;
    fit.minimumStep = 1e-8;
    fit.maxSweeps = 4;
    fit.maxProposals = fit.maxLossAttempts = 64;
    SymbolicFinalRefinementConfig rf;
    rf.maxLossAttempts = 1200;
    rf.fitting = cfg.fitting;
    rf.fitting->minimumStep = 1e-10;
    rf.fitting->maxSweeps = 128;
    rf.fitting->maxProposals = 8192;
    rf.fitting->maxLossAttempts = 400;
    cfg.finalRefinement = rf;
    ConstructiveInitializerConfig cc;
    cc.seed = seed ^ 0x9e3779b97f4a7c15ULL;
    auto provider = constructiveInitialExpressionProvider(cfg.grammar, cc);
    auto objective = std::make_shared<TrainingObjective>(train, cfg.maxTrainingLossAttempts);
    RandomContext rng(seed);
    auto result = symbolicRegression(train, cfg, rng, objective, provider);
    require(result.best && result.initializerWorkUnits <= cfg.maximumInitializerWorkUnits);
    const auto engine = rng.engine();
    const auto baseline = result.best->fitness();
    const auto before = objective->work().lossAttempts;
    const auto left = cfg.maximumInitializerWorkUnits - result.initializerWorkUnits;
    q::Result candidate;
    bool attempted = false;
    bool selected = false;
    const Expression* chosen = &result.best->expression();
    if (result.stoppingReason == SearchStop::GenerationLimit && baseline > 0 &&
        before < cfg.maxTrainingLossAttempts && left > 0) {
        attempted = true;
        q::Config config;
        config.maximumWorkUnits = left;
        candidate = q::fit(*train, cfg.grammar, config);
        if (candidate.expression) {
            const auto& e = *candidate.expression;
            require(e.limits().maxDepth == train->limits().maxDepth &&
                    genetik_constructive_detail::expressionAllowedBy(e, cfg.grammar, train->limits()));
            const auto scored = objective->measure(e).loss;
            if (scored.state() == FitnessState::Valid && std::isfinite(scored.score()) &&
                scored.score() <= 1e-12 && scored.score() < baseline) {
                chosen = &e;
                selected = true;
            }
        }
    }
    const auto after = objective->work().lossAttempts;
    require(rng.engine() == engine && after == before + candidate.expression.has_value() &&
            after <= cfg.maxTrainingLossAttempts && candidate.workUnits <= left);
    // Diagnostic replay and held-out observations begin only after selection.
    auto test = RegressionProblem::create(rowsFor(i, 512, dataset + 100000, dataset, 1), {31,6,2});
    auto wide = RegressionProblem::create(rowsFor(i, 512, dataset + 200000, dataset, 2), {31,6,2});
    require(loss(*train, result.best->expression()) == baseline);
    std::cout << spec.name << '\t' << dataset << '\t' << searchStopName(result.stoppingReason)
              << '\t' << result.initializerStatus << '\t' << result.initializerWorkUnits << '\t'
              << result.finalRefinementWork.lossAttempts << '\t' << before << '\t' << after << '\t'
              << (attempted ? q::declineName(candidate.decline) : "skipped") << '\t'
              << candidate.workUnits << '\t' << candidate.factored << '\t' << selected << '\t'
              << baseline << '\t' << loss(*train, *chosen) << '\t'
              << loss(*test, result.best->expression()) << '\t' << loss(*test, *chosen) << '\t'
              << loss(*wide, result.best->expression()) << '\t' << loss(*wide, *chosen) << '\t'
              << makeLaw(i, dataset).targetText << '\t' << result.best->expression().toString()
              << '\t' << chosen->toString() << std::endl;
}
} // namespace

int main() {
    std::cout << std::setprecision(17)
              << "workload\tdataset_seed\tstop\tinit_status\tinit_work\trefinement_losses\tlosses_before\t"
                 "losses_after\tproposal\tproposal_work\tfactored\tselected\tbase_train\tchosen_train\t"
                 "base_test\tchosen_test\tbase_wide\tchosen_wide\ttarget\tbaseline\tchosen\n";
    for (std::size_t i = 0; i < std::size(specs); ++i) run(i);
}
