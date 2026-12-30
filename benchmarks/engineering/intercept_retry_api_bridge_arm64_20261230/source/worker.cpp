// Training-only consumer. The reference targets, assessment data and archived
// decisions stay entirely in the external verification program.
#include "Composition.hpp"
#include <iomanip>
#include <iostream>
#include <string>
#include <string_view>
#include <sys/resource.h>

int main(int argc, char** argv) try {
    using namespace genetik_experiment;
    if (argc != 2 || (std::string_view(argv[1]) != "N" && std::string_view(argv[1]) != "S"))
        return 2;
    std::vector<RegressionRow> rows;
    for (std::size_t i = 0; i < 128; ++i) {
        double x, y, z, t;
        if (!(std::cin >> x >> y >> z >> t))
            return 2;
        rows.push_back({{x, y, z}, t});
    }
    std::string extra;
    if (std::cin >> extra)
        return 2;
    auto policy = argv[1][0] == 'S' ? CompositionPolicy::ranked : CompositionPolicy::original;
    const auto result =
        fitNonlinearComposition(RegressionProblem::create(rows, {31, 8, 2}), policy);
    if (!result.succeeded() && result.status != CompositionStatus::residual) {
        std::cerr << "unexpected status " << static_cast<int>(result.status) << '\n';
        return 3;
    }
    const auto& w = result.work;
    std::cout << std::setprecision(17);
    for (std::size_t i = 0; i < w.starts; ++i) {
        const auto& t = w.trials[i];
        std::cout << "start\t" << static_cast<int>(t.kind) << '\t' << t.sourceSlot << '\t'
                  << t.featurePair << '\t' << t.affineRank << '\t' << t.attempts << '\t'
                  << t.score.relative << '\t' << t.score.l2 << '\t'
                  << t.reconstruction.evaluations() << '\n';
    }
    if (w.starts && w.trials[w.starts - 1].kind == StartKind::profiled) {
        const auto& p = w.profiledLM;
        std::cout << "profile\t" << p.objectiveEvaluations << '\t' << p.jacobianEvaluations << '\t'
                  << p.forwardEvaluations << '\t' << p.derivativeEvaluations << '\t'
                  << p.rowsProcessed << '\t' << p.mathematicalOperations << '\t'
                  << p.linearAlgebraOperations << '\t' << p.peakWorkspaceBytes << '\t'
                  << w.profileRows << '\t' << w.profileOperations << '\t' << w.centeredRows << '\t'
                  << w.centeredColumns << '\n';
    }
    std::cout << "final\t" << w.visits << '\t' << w.singularPairs << '\t' << w.fitLossAttempts
              << '\t' << (result.winner ? static_cast<int>(*result.winner) : -1) << '\t'
              << (result.expression ? result.expression->toString() : ".") << '\n';
    rusage usage{};
    if (getrusage(RUSAGE_SELF, &usage))
        return 4;
    std::cout << "peakrss_kib\t" << usage.ru_maxrss << '\n';
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
