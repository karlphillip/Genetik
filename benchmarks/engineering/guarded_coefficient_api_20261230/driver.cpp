#include <GuardedCoefficientRefinement.hpp>
#include <ExpressionParsing.hpp>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

void scan(const GuardedCoefficientScanWork& m) {
    std::cout << '[' << m.candidates << ',' << m.checks << ',' << m.rows << ',' << m.iterations
              << ',' << m.hits << ']';
}

int main() try {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    ExpressionGrammar grammar;
    using K = ExpressionKind;
    grammar.operators = {K::Add, K::Subtract, K::Multiply, K::Sin, K::Cos, K::Exp};
    const ExpressionLimits envelope{31, 8, 2};
    const GuardedCoefficientRefinementConfig cfg{grammar};
    std::string source;
    while (std::getline(std::cin, source)) {
        if (source.empty() || source.size() > 2048)
            throw std::runtime_error("expression size");
        const auto old = parseExpression(source, 3, {}, envelope);
        const auto copy = old;
        std::vector<RegressionRow> rows;
        for (int i = 0; i < 128; ++i) {
            double x, y, z, t;
            if (!(std::cin >> x >> y >> z >> t))
                throw std::runtime_error("packet");
            rows.push_back({{x, y, z}, t});
        }
        std::string tail;
        if (!std::getline(std::cin, tail) || !tail.empty())
            throw std::runtime_error("record");
        const RegressionProblem training(rows, envelope);
        const auto result = refineCoefficientsWithGuard(training, old, cfg);
        const auto& w = result.work;
        const auto* accepted = result.replacementExpression();
        const auto& selected = accepted ? *accepted : old;
        if (!old.sameRepresentation(copy) ||
            !selected.sameRepresentation(parseExpression(selected.toString(), 3, {}, envelope)) ||
            result.replacement.has_value() != result.refined() ||
            w.evaluations() > cfg.maxRowEvaluations)
            throw std::runtime_error("API invariant");
        std::cout << "[" << std::quoted(guardedCoefficientRefinementReasonName(result.reason))
                  << ',' << std::quoted(selected.toString()) << ',' << w.exact << ',' << w.layouts
                  << ',' << w.pruned << ',' << w.validationRows << ',' << w.guardChecks << ','
                  << w.guardTrials << ',' << w.collisions << ',';
        scan(w.independent);
        std::cout << ',';
        scan(w.tied);
        std::cout << ',' << w.incumbentRows << ',' << w.probes << ',' << w.evaluations() << ','
                  << result.refined() << "]\n";
    }
    if (!std::cin.eof() || !std::cout)
        throw std::runtime_error("stream");
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
