// Qualification adapter: emits the archived private trace while also calling
// the installed-facing public wrapper and checking its mapped result.
#include "NonlinearCompositionRegression.hpp"
#include <iomanip>
#include <iostream>
#include <string>
#include <string_view>
#include <sys/resource.h>

struct ReplayTraceObserver : genetik_nonlinear_composition_detail::composition_detail::NoopObserver {
    static constexpr bool captureDiagnostics = true;
};

int main(int argc, char** argv) try {
    using namespace genetik_nonlinear_composition_detail;
    if (argc != 2 || (std::string_view(argv[1]) != "N" && std::string_view(argv[1]) != "S"))
        return 2;
    std::vector<RegressionRow> rows;
    for (std::size_t i = 0; i < NonlinearCompositionFitConfig::requiredTrainingRows; ++i) {
        double x, y, z, target;
        if (!(std::cin >> x >> y >> z >> target))
            return 2;
        rows.push_back({{x, y, z}, target});
    }
    std::string extra;
    if (std::cin >> extra)
        return 2;
    ExpressionGrammar grammar;
    grammar.operators = {ExpressionKind::Add, ExpressionKind::Subtract, ExpressionKind::Multiply,
                         ExpressionKind::Sin, ExpressionKind::Cos, ExpressionKind::Exp,
                         ExpressionKind::Log, ExpressionKind::Sqrt};
    const auto problem = RegressionProblem::create(rows, {31, 8, 2.0});
    const auto policy = std::string_view(argv[1]) == "S" ? CompositionPolicy::ranked
                                                          : CompositionPolicy::original;
    CompositionOptions options;
    ReplayTraceObserver traceObserver;
    const auto trace = composition_detail::invokeWithObserver(problem, policy, options, grammar,
                                                               traceObserver);
    NonlinearCompositionFitConfig config;
    config.policy = policy == CompositionPolicy::ranked
                        ? NonlinearCompositionFitPolicy::residualRankedProfiledRetry
                        : NonlinearCompositionFitPolicy::original;
    const auto publicResult = fitNonlinearComposition(problem, grammar, config);
    if (publicResult.reason != trace.status || publicResult.work.screenVisits != trace.work.visits ||
        publicResult.work.starts != trace.work.starts ||
        publicResult.work.fitLossAttempts != trace.work.fitLossAttempts ||
        publicResult.work.reconstructionEvaluations != trace.work.reconstructionEvaluations ||
        publicResult.work.reconstructionUnits != trace.work.reconstructionUnits ||
        publicResult.work.estimatedScreeningWorkspaceBytes != CompositionPlan::estimatedScreenBytes() ||
        publicResult.expression.has_value() != trace.expression.has_value() ||
        (trace.expression && !publicResult.expression->sameRepresentation(*trace.expression)))
        throw std::logic_error("public API mapping differs from internal qualified execution");
    if (!publicResult.succeeded() && publicResult.reason != NonlinearCompositionFitReason::residualRejected) {
        std::cerr << "unexpected status " << nonlinearCompositionFitReasonName(publicResult.reason) << '\n';
        return 3;
    }
    const auto& work = trace.work;
    std::cout << std::setprecision(17);
    for (std::size_t i = 0; i < work.starts; ++i) {
        const auto& trial = work.trials[i];
        std::cout << "start\t" << static_cast<int>(trial.kind) << '\t' << trial.sourceSlot << '\t'
                  << trial.featurePair << '\t' << trial.affineRank << '\t' << trial.attempts << '\t'
                  << trial.score.relative << '\t' << trial.score.l2 << '\t'
                  << trial.reconstruction.evaluations() << '\n';
    }
    if (work.starts && work.trials[work.starts - 1].kind == StartKind::profiled) {
        const auto& profile = work.profiledLM;
        std::cout << "profile\t" << profile.objectiveEvaluations << '\t' << profile.jacobianEvaluations
                  << '\t' << profile.forwardEvaluations << '\t' << profile.derivativeEvaluations << '\t'
                  << profile.rowsProcessed << '\t' << profile.mathematicalOperations << '\t'
                  << profile.linearAlgebraOperations << '\t' << profile.peakWorkspaceBytes << '\t'
                  << work.profileRows << '\t' << work.profileOperations << '\t' << work.centeredRows
                  << '\t' << work.centeredColumns << '\n';
    }
    std::cout << "final\t" << work.visits << '\t' << work.singularPairs << '\t'
              << work.fitLossAttempts << '\t'
              << (trace.winner ? static_cast<int>(*trace.winner) : -1) << '\t'
              << (trace.expression ? trace.expression->toString() : ".") << '\n';
    rusage usage{};
    if (getrusage(RUSAGE_SELF, &usage))
        return 4;
    std::cout << "peakrss_kib\t" << usage.ru_maxrss << '\n';
    return 0;
} catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
}
