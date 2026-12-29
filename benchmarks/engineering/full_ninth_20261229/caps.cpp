// Exercise the real LM entry point and independent global/local limits on a disposable case.
#include <ConstantFitting.hpp>
#include <ExpressionParsing.hpp>
#include <algorithm>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

int main() try {
    constexpr ExpressionLimits limits{31, 8, 2.0};
    std::string source;
    if (!std::getline(std::cin, source))
        throw std::runtime_error("missing seed");
    const auto expr = parseExpression(source, 3, {}, limits);
    auto original = expr.toString();
    std::vector<RegressionRow> rows;
    for (int i = 0; i < 128; ++i) {
        double x, y, z, t;
        if (!(std::cin >> x >> y >> z >> t))
            throw std::runtime_error("input");
        rows.push_back({{x, y, z}, t});
    }
    const auto training = RegressionProblem::create(rows, limits);
    ConstantFitConfig cfg;
    cfg.lower = -2;
    cfg.upper = 2;
    cfg.initialStep = 0.5;
    cfg.minimumStep = 1e-8;
    cfg.maxSweeps = 1024;
    cfg.maxProposals = 2048;
    cfg.method = ConstantFitMethod::LevenbergMarquardt;
    cfg.levenbergMarquardt.gradientTolerance = 1.e-14;
    unsigned saturated = 0;
    for (unsigned cap = 1; cap <= 128; ++cap) {
        std::string selected;
        for (unsigned mode = 0; mode < 3; ++mode) {
            cfg.maxLossAttempts = mode == 1 ? 128 : cap;
            TrainingObjective objective(training, mode == 2 ? 128 : cap);
            const auto answer = fitConstants(expr, objective, cfg);
            const auto used = answer.lossAttempts;
            if (used == 0 || used > cap || used != objective.work().lossAttempts ||
                expr.toString() != original)
                throw std::logic_error("limit or seed");
            const auto observed = std::to_string(used) + " " + answer.expression.toString();
            if (mode == 0) {
                selected = observed;
                if (used == cap)
                    ++saturated;
            } else if (selected != observed)
                throw std::logic_error("local and objective cap differ");
        }
    }
    std::cout << "128 caps, 384 checks, " << saturated << " saturated caps\n";
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
