#include "common.hpp"
#include <ConservationDiscovery.hpp>
#include <PolynomialConservationDiscovery.hpp>
#include <array>
extern "C" int mixed_c(void);
bool constructive_recurrence_check();
bool multivariate_rational_check();
bool post_search_combination_check();
bool quadratic_fit_check();
bool nonlinear_pair_check();
bool coefficient_reconstruction_check();
bool guarded_coefficient_refinement_check();
bool nonlinear_composition_check();
bool expression_simplification_check();
class Scalar final : public Creature_i<double> {
public:
    explicit Scalar(std::mt19937& rng):Creature_i<double>({std::uniform_real_distribution<double>(-1,1)(rng)}){}
    bool parallelEvaluationSafe() const noexcept override {return true;}
    std::string stats() override{return std::to_string(gene(0));}
protected:
    Fitness evaluate() const override{return Fitness::valid(gene(0)*gene(0));}
    double mutatedGene(unsigned int,std::mt19937& rng) const override{return std::uniform_real_distribution<double>(-1,1)(rng);}
};
int main() {
    {
        const auto x = Expression::variable(0);
        const auto pair = Expression::binary(ExpressionKind::Add, Expression::constant(.5, 1),
                                             Expression::constant(.5, 1));
        const auto scaled = Expression::binary(ExpressionKind::Multiply, pair, x);
        const auto model =
            Expression::binary(ExpressionKind::Add, scaled, Expression::constant(0, 1));
        std::vector<RegressionRow> rows;
        for (double value : {-2., -1., 0., 1., 2.})
            rows.push_back({{value}, 2 * value + 3});
        auto problem = RegressionProblem::create(std::move(rows), {32, 8, 8});
        TrainingObjective objective(problem, 1000);
        ConstantFitConfig fit;
        fit.method = ConstantFitMethod::LevenbergMarquardt;
        fit.rankAware = true;
        fit.lower = -8;
        fit.upper = 8;
        fit.maxLossAttempts = 256;
        fit.levenbergMarquardt.maxObjectiveEvaluations = 64;
        fit.levenbergMarquardt.maxJacobianEvaluations = 64;
        fit.levenbergMarquardt.lossTolerance = 1e-20;
        const auto result = fitConstants(model, objective, fit);
        if (result.selectedDirections.size() != 2 || result.loss.score() > 1e-18 ||
            result.rankSelectionWork.derivativeEvaluations == 0)
            return 3;
    }
    {
        const auto x = Expression::variable(0);
        const auto pair = Expression::binary(ExpressionKind::Add, Expression::constant(.5, 1),
                                             Expression::constant(.5, 1));
        const auto scaled = Expression::binary(ExpressionKind::Multiply, pair, x);
        const auto model =
            Expression::binary(ExpressionKind::Add, scaled, Expression::constant(0, 1));
        std::vector<RegressionRow> rows;
        for (double value : {-2., -1., 0., 1., 2.})
            rows.push_back({{value}, 2 * value + 3});
        auto problem = RegressionProblem::create(std::move(rows), {32, 8, 8});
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
        if (result.ordinaryOptimizerStop != LMStop::SingularSystem ||
            !result.rankAwareFallbackAttempted || !result.rankAwareFallbackImproved ||
            result.loss.score() > 1e-18)
            return 4;
    }
    {
        std::vector<ConservationTrajectory> groups;
        constexpr double pi = 3.14159265358979323846;
        for (double radius : {1.0, 2.0, 3.0}) {
            ConservationTrajectory group;
            for (int i = 0; i < 16; ++i) {
                const double t = 2.0 * pi * i / 16.0;
                group.states.push_back({radius * std::cos(t), -radius * std::sin(t)});
            }
            groups.push_back(std::move(group));
        }
        const ConservationDiscoveryProblem problem(groups);
        const auto discovered = discoverPolynomialConservation(problem);
        if (!discovered.found || discovered.degree != 2 ||
            !discovered.trainingAssessment.withinFraction ||
            *discovered.trainingAssessment.withinFraction > 1e-6)
            return 2;
    }
    {auto e=parseDiscreteExpression("sum(k0,1,x0,k0)",1);auto value=e.evaluate(std::array<std::int64_t,1>{5});if(!value.valid()||value.value->integer()!=15)return 1;}
    { auto e=parseDiscreteExpression("if(x0 == 0, 0, 10 % x0)",1);
      if(!e.evaluate(std::array<std::int64_t,1>{0}).valid() || parseDiscreteExpression(e.toString(),1).toString()!=e.toString())return 1;
      auto p=DiscreteRegressionProblem::create(1,{{{0},0},{{2},0}});
      if(p->measure(e).loss!=Fitness::valid(0))return 1;
    }
    IntegralExpression integral(1,parseExpression("0",1),parseExpression("x0",1),parseExpression("2*x1+1",2),1);
    auto estimate=integral.evaluate(std::array{2.});
    if(!estimate.accepted() || std::abs(*estimate.estimate-6)>1e-10)return 1;
    const auto observed=DerivativeRegressionProblem::create(1,{{0,{{{1},2}},1,1}});
    if(observed->measure(parseExpression("x0*x0",1)).loss!=Fitness::valid(0))return 1;
    if(evaluatePartial(parseExpression("sin(x0)",1),std::array{0.},0).derivative()!=1)return 1;
    if(parseExpression("powi(2,3)",0).evaluate({}).value()!=8)return 1;
    const ScalarExpressionTemplate rootTemplate(Expression::constant(0,1),0,{3,2,8},{3,2,8});
    if(rootTemplate.materialize(parseExpression("x0+1",1)).evaluate(std::array{2.}).value()!=3)return 1;
    RandomContext rng(7,{3});
    Population<Scalar> p(8,rng,ObjectiveDirection::Minimize);
    GeneticAlgorithm<decltype(p),Scalar> ga(.9f,.3f,rng);
    for(int i=0;i<3;++i)if(ga.evolve(p)!=GenerationOutcome::Committed)return 1;
    const auto state=RunCheckpointAccess::population(p);RandomContext fresh(7,{3});RunCheckpointAccess::restoreRandom(fresh,RunCheckpointAccess::random(rng));
    auto restored=RunCheckpointAccess::restorePopulation<Scalar>(state,fresh);
    if(restored->generation()!=p.generation()||fresh.engine()!=rng.engine()||fresh.evaluationAttempts()!=rng.evaluationAttempts())return 1;
    const auto typedScalar=TypedExpression::constant(TypedValue::scalar(-0.0)).evaluate({});
    if(!typedScalar.valid() || !std::signbit(typedScalar.value().scalarValue()))return 1;
    const auto x=Expression::variable(0);
    const auto log=Expression::unary(ExpressionKind::Log,x);
    const auto div=Expression::binary(ExpressionKind::Divide,x,Expression::constant(-0.0,1));
    if(log.evaluate(std::array{-1.}).valid() || div.evaluate(std::array{1.}).valid())return 1;
    return p.bestSeen() && rng.evaluationAttempts() == 32 && mixed_c() == 3 && symbolic_check() &&
                   typed_check() && rational_check() && constructive_recurrence_check() &&
                   multivariate_rational_check() && post_search_combination_check() &&
                   quadratic_fit_check() && nonlinear_pair_check() && coefficient_reconstruction_check() &&
                   guarded_coefficient_refinement_check() && nonlinear_composition_check() &&
                   expression_simplification_check()
               ? 0
               : 1;
}
