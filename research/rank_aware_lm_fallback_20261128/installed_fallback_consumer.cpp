#include <ScalarMathematicsRun.hpp>

#include <array>

int main() {
    const auto x = Expression::variable(0);
    const auto shared = Expression::binary(ExpressionKind::Add, Expression::constant(.5, 1),
                                           Expression::constant(.5, 1));
    const auto model = Expression::binary(ExpressionKind::Add,
                                          Expression::binary(ExpressionKind::Multiply, shared, x),
                                          Expression::constant(0, 1));
    std::vector<RegressionRow> rows;
    for (double value : {-2., -1., 0., 1., 2.})
        rows.push_back({{value}, 2 * value + 3});
    const auto problem = RegressionProblem::create(std::move(rows), {32, 8, 8});
    TrainingObjective objective(problem, 1000);
    ConstantFitConfig fit;
    fit.method = ConstantFitMethod::LevenbergMarquardt;
    fit.rankAwareFallback = true;
    fit.lower = -8;
    fit.upper = 8;
    fit.maxLossAttempts = 256;
    fit.levenbergMarquardt.maxObjectiveEvaluations = 64;
    fit.levenbergMarquardt.maxJacobianEvaluations = 64;
    fit.levenbergMarquardt.lossTolerance = 1e-20;
    const auto result = fitConstants(model, objective, fit);
    return result.rankAwareFallbackAttempted && result.loss.state() == FitnessState::Valid &&
                   result.loss.score() < 1e-18
               ? 0
               : 1;
}
