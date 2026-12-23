#include "quadratic_polynomial_api.hpp"

#include <cmath>
#include <future>
#include <iostream>
#include <stdexcept>

namespace {
void require(bool value, const char* message) {
    if (!value) throw std::runtime_error(message);
}
ExpressionGrammar grammar() {
    ExpressionGrammar g;
    g.operators = {ExpressionKind::Add, ExpressionKind::Multiply};
    g.constants = {-1.0, 0.0, 1.0};
    return g;
}
std::vector<RegressionRow> rows(double c0, double c1, double c2, double c3) {
    std::vector<RegressionRow> out;
    for (int i = -4; i <= 4; ++i)
        for (int j = -3; j <= 3; ++j) {
            const double x = i / 4.0, z = j / 3.0;
            out.push_back({{x, z}, c0 + c1 * x + c2 * z + c3 * x * z});
        }
    return out;
}
}

int main() try {
    using genetik_quadratic_audit::Decline;
    require(!genetik_quadratic_audit::Config{}.allowOneSharedFactor,
            "public prototype defaults to the measured simple factor-off path");
    auto cfg = genetik_quadratic_audit::Config{};
    cfg.allowOneSharedFactor = false;

    // Intercept, linear terms and a cross term; require deterministic repeat.
    const auto normal = RegressionProblem::create(rows(.75, .5, -.25, -.375), {31, 6, 2.0});
    const auto first = genetik_quadratic_audit::fitQuadraticPolynomial(*normal, grammar(), cfg);
    const auto repeat = genetik_quadratic_audit::fitQuadraticPolynomial(*normal, grammar(), cfg);
    require(first.expression && repeat.expression, "representable affine quadratic accepted");
    require(first.expression->sameRepresentation(*repeat.expression) && first.workUnits == repeat.workUnits,
            "deterministic output and work");
    require(first.nodes <= 31 && first.depth <= 6 && first.normalizedTrainingSse <= 1e-12,
            "limits and training fit");
    require(normal->measure(*first.expression).loss.state() == FitnessState::Valid,
            "ordinary public scorer accepts expression");
    auto concurrentA = std::async(std::launch::async, [&] {
        return genetik_quadratic_audit::fitQuadraticPolynomial(*normal, grammar(), cfg);
    });
    auto concurrentB = std::async(std::launch::async, [&] {
        return genetik_quadratic_audit::fitQuadraticPolynomial(*normal, grammar(), cfg);
    });
    const auto ca = concurrentA.get(), cb = concurrentB.get();
    require(ca.expression && cb.expression && ca.expression->sameRepresentation(*first.expression) &&
            cb.expression->sameRepresentation(*first.expression), "independent concurrent calls deterministic");

    // A linear-only target remains in scope and receives a legal compact model.
    const auto linear = RegressionProblem::create(rows(0.0, .5, 0.0, 0.0), {31, 6, 2.0});
    const auto line = genetik_quadratic_audit::fitQuadraticPolynomial(*linear, grammar(), cfg);
    require(line.expression && line.normalizedTrainingSse <= 1e-12, "linear target accepted");

    // Constant-only response has no variance for the scale-normalized gate.
    const auto constant = RegressionProblem::create(rows(1.0, 0.0, 0.0, 0.0), {31, 6, 2.0});
    const auto constantResult = genetik_quadratic_audit::fitQuadraticPolynomial(*constant, grammar(), cfg);
    require(!constantResult.expression && constantResult.decline == Decline::GrammarOrExpressionLimit,
            "constant-only target explicitly unsupported");
    require(constantResult.detail.find("constant_only_unsupported") != std::string::npos,
            "constant-only decline has a specific explanation");

    // A distinct objective is rejected before the quadratic loss is claimed.
    auto objective = RegressionObjectiveConfig{};
    objective.loss = RegressionLoss::MeanAbsoluteError;
    const auto mae = RegressionProblem::createWithObjective(rows(.75, .5, -.25, -.375), objective, {31, 6, 2.0});
    const auto unsupported = genetik_quadratic_audit::fitQuadraticPolynomial(*mae, grammar(), cfg);
    require(!unsupported.expression && unsupported.decline == Decline::InvalidInput,
            "non-MSE objective declined");
    require(unsupported.detail.find("unsupported_objective") != std::string::npos,
            "objective decline differs from ordinary lack of fit");

    // Duplicate sites cause rank failure/conditioning decline, never an exception.
    auto duplicatedRows = rows(.75, .5, -.25, -.375);
    for (std::size_t i = 7; i < duplicatedRows.size(); ++i) duplicatedRows[i] = duplicatedRows[i % 7];
    const auto duplicate = RegressionProblem::create(duplicatedRows, {31, 6, 2.0});
    const auto deficient = genetik_quadratic_audit::fitQuadraticPolynomial(*duplicate, grammar(), cfg);
    require(!deficient.expression && (deficient.decline == Decline::RankDeficient ||
                                      deficient.decline == Decline::IllConditioned),
            "rank-deficient data explicitly declined");

    auto lowWork = cfg;
    lowWork.maximumWorkUnits = 1;
    const auto limited = genetik_quadratic_audit::fitQuadraticPolynomial(*normal, grammar(), lowWork);
    require(!limited.expression && limited.decline == Decline::ResourceLimit && limited.workUnits <= 1,
            "work cap enforced with decline");
    auto lowMemory = cfg;
    lowMemory.maximumWorkspaceBytes = 1;
    const auto memoryLimited = genetik_quadratic_audit::fitQuadraticPolynomial(*normal, grammar(), lowMemory);
    require(!memoryLimited.expression && memoryLimited.decline == Decline::ResourceLimit,
            "workspace cap enforced with decline");

    auto narrow = rows(0.0, 3.0, 0.0, 0.0);
    const auto overBoundProblem = RegressionProblem::create(narrow, {31, 6, 2.0});
    const auto overBound = genetik_quadratic_audit::fitQuadraticPolynomial(*overBoundProblem, grammar(), cfg);
    require(!overBound.expression && overBound.decline == Decline::CoefficientBound,
            "fitted coefficient respects expression constant bound");

    std::cout << "quadratic standalone contracts passed\n";
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
