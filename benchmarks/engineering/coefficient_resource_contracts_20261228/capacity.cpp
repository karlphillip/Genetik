#include "CoefficientReconstruction.hpp"
#include <iostream>
#include <limits>
#include <string_view>

int main(int argc, char** argv) try {
    using namespace reconstruction;
    ExpressionGrammar grammar;
    const RegressionProblem problem({{{0.}, 2.5}, {{1.}, 2.5}});
    const auto fit = parseExpression(
        "(0.500000000000004 + 0.2500000000004) + (0.75000000004 + 1.000000004)", 1);
    const bool historical = argc == 2 && std::string_view(argv[1]) == "--historical";
    for (std::size_t n : {std::size_t{0}, std::size_t{8}, std::size_t{9},
                          std::numeric_limits<std::size_t>::max()}) {
        Config cfg{Policy::combined, grammar};
        cfg.maxProposals = n;
        const auto result = reconstructCoefficients(problem, fit, cfg);
        const auto& w = result.work;
#ifndef PRIOR_VERSION
        if (n != 8 && (w.units.total() || w.estimatedScratchBytes || w.retainedNodeBytes ||
                       w.attempts || w.evaluations() || result.selected || result.baseline))
            throw std::runtime_error("cap must stop before work");
#endif
        std::cout << "cap=" << n << " attempts=" << w.attempts << " proposals=" << w.proposals
                  << " evaluations=" << w.evaluations()
                  << " invalidConfig=" << (result.reason == Reason::invalidConfig) << '\n';
        if (n == 0) {
            if (result.reason != Reason::budget || w.proposals != 0 || result.replacement)
                throw std::runtime_error("zero proposals");
        } else if (n == 8 || historical) {
            if (w.attempts != 8 || w.proposals != 8 || !result.replacement ||
                result.source != Source::rational || result.selected->l2 != 0.)
                throw std::runtime_error("full eight trials");
        } else if (result.reason != Reason::invalidConfig || w.evaluations() != 0 ||
                   w.attempts != 0 || result.replacement) {
            throw std::runtime_error("over-cap configuration accepted");
        }
    }
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
