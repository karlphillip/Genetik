#include <RationalSymbolicRegression.hpp>
#include <ExpressionFormatting.hpp>
#include <cmath>
#include <ctime>
#include <iomanip>
#include <iostream>
#include <string>
#include <vector>

namespace {
constexpr ExpressionLimits limits{127,16,8.0,2048};
Expression makeSeed() {
    const auto x=Expression::variable(0,1,limits);
    auto c=[](double v){return Expression::constant(v,1,limits);};
    const auto numerator=Expression::binary(ExpressionKind::Add,
        Expression::binary(ExpressionKind::Add,c(.7),
            Expression::binary(ExpressionKind::Multiply,c(-.1),x,limits),limits),
        Expression::binary(ExpressionKind::Multiply,c(.1),Expression::power(x,2,limits),limits),limits);
    // Keep an explicit denominator constant literal equal to one, as in #95.
    const auto denominator=Expression::binary(ExpressionKind::Add,c(1.0),
        Expression::binary(ExpressionKind::Multiply,c(.10),x,limits),limits);
    return Expression::binary(ExpressionKind::Divide,numerator,denominator,limits);
}
std::vector<RegressionRow> rows(bool structural,std::size_t n,bool heldout) {
    std::vector<RegressionRow> out;
    for(std::size_t i=0;i<n;++i){
        const double x=heldout ? -1.0+2.0*(static_cast<double>(i)+.5)/static_cast<double>(n)
                               : -1.0+2.0*static_cast<double>(i)/static_cast<double>(n-1);
        const double rational=(.8-.3*x+.2*x*x)/(1+.25*x);
        out.push_back({{x},rational+(structural?.2*std::sin(2*x):0.0)});
    }
    return out;
}
ConstantFitConfig fitConfig(bool fallback=false) {
    ConstantFitConfig c; c.method=ConstantFitMethod::LevenbergMarquardt;
    c.lower=-8;c.upper=8;c.maxLossAttempts=64;c.maxSweeps=16;c.maxProposals=1024;
    c.lossThreshold=1e-24;c.rankAwareFallback=fallback;
    c.levenbergMarquardt.maxIterations=64;c.levenbergMarquardt.maxObjectiveEvaluations=64;
    c.levenbergMarquardt.maxJacobianEvaluations=64;
    c.levenbergMarquardt.maxMathematicalOperations=1'000'000;
    c.levenbergMarquardt.maxWorkspaceBytes=64*1024*1024;
    c.levenbergMarquardt.lossTolerance=1e-24;return c;
}
const char* lmStop(std::optional<LMStop> s){
    if(!s)return "none"; switch(*s){case LMStop::GradientTolerance:return "gradient_tolerance";
    case LMStop::StepTolerance:return "step_tolerance";case LMStop::LossTolerance:return "loss_tolerance";
    case LMStop::IterationLimit:return "iteration_limit";case LMStop::EvaluationLimit:return "evaluation_limit";
    case LMStop::DerivativeLimit:return "derivative_limit";case LMStop::WorkspaceLimit:return "workspace_limit";
    case LMStop::SingularSystem:return "singular_system";case LMStop::InvalidStart:return "invalid_start";
    case LMStop::DampingLimit:return "damping_limit";case LMStop::Cancelled:return "cancelled";}return "unknown";
}
double mse(const Expression& e,const std::vector<RegressionRow>& r){
    long double sum=0;for(const auto& row:r){auto y=e.evaluate(row.inputs);if(!y.valid())return INFINITY;const long double d=y.value()-row.target;sum+=d*d;}return static_cast<double>(sum/r.size());
}
double targetRms(const std::vector<RegressionRow>& r){long double s=0;for(const auto& row:r)s+=static_cast<long double>(row.target)*row.target;return std::sqrt(static_cast<double>(s/r.size()));}
bool validDomain(const Expression& e){for(int i=0;i<=20000;++i){double x=-1+2.0*i/20000;auto y=e.evaluate(std::array<double,1>{x});if(!y.valid())return false;}return true;}
std::vector<std::size_t> literalIndices(const Expression& e){std::vector<std::size_t> out;auto n=e.nodes();for(std::size_t i=0;i<n.size();++i)if(n[i].kind()==ExpressionKind::Constant)out.push_back(i);return out;}
void fitOne(bool structural,const char* mode,bool fallback){
    const auto train=rows(structural,31,false);auto p=RegressionProblem::create(train,limits);
    const auto start=makeSeed();const auto literals=literalIndices(start);
    std::vector<std::size_t> selected=literals;
    // Postfix construction puts the denominator's explicit constant 1 at index 10.
    if(std::string(mode)=="fixed_denominator")selected.erase(std::remove(selected.begin(),selected.end(),10),selected.end());
    TrainingObjective objective(p,2000);auto cfg=fitConfig(fallback);
    const auto wall0=std::chrono::steady_clock::now();const auto cpu0=std::clock();
    auto f=fitSelectedConstants(start,objective,selected,cfg);
    const double cpu=double(std::clock()-cpu0)/CLOCKS_PER_SEC;
    const double wall=std::chrono::duration<double>(std::chrono::steady_clock::now()-wall0).count();
    // Held-out target values are generated only after the fit result is frozen.
    const auto test=rows(structural,32,true);
    const auto nodes=f.expression.nodes();std::cout<<std::setprecision(17)<<"{\"kind\":\"fit\",\"task\":\""<<(structural?"rational_plus_sine":"rational")
      <<"\",\"mode\":\""<<mode<<"\",\"fallback_enabled\":"<<(fallback?"true":"false")
      <<",\"equation\":\""<<formatExpression(f.expression,ExpressionTextFormat::Canonical)<<"\",\"coefficients\":[";
    for(std::size_t i=0;i<literals.size();++i){if(i)std::cout<<',';std::cout<<nodes[literals[i]].constantValue();}
    std::cout<<"],\"native_lm_stop\":\""<<lmStop(f.optimizerStop)<<"\",\"fit_stop\":\""<<constantFitStopName(f.stop)
      <<"\",\"starting_training_mse\":"<<f.startingLoss.score()<<",\"training_mse\":"<<mse(f.expression,train)
      <<",\"heldout_mse\":"<<mse(f.expression,test)<<",\"heldout_rmse\":"<<std::sqrt(mse(f.expression,test))
      <<",\"heldout_normalized_rmse\":"<<std::sqrt(mse(f.expression,test))/std::max(1.0,targetRms(train))
      <<",\"domain_valid_sampled\":"<<(validDomain(f.expression)?"true":"false")
      <<",\"loss_attempts\":"<<f.lossAttempts<<",\"objective_evaluations\":"<<f.optimizerWork.objectiveEvaluations
      <<",\"jacobian_evaluations\":"<<f.optimizerWork.jacobianEvaluations<<",\"iterations\":"<<f.optimizerWork.parameterUpdates
      <<",\"math_operations\":"<<f.optimizerWork.mathematicalOperations<<",\"selector_stop\":\""<<f.rankSelectionStop
      <<"\",\"fit_improved_flag\":"<<(f.improved?"true":"false")<<",\"fallback_outcome\":\""<<f.rankAwareFallbackOutcome
      <<"\",\"total_budget_units\":"<<f.totalBudgetUnits<<",\"objective_row_attempts\":"<<objective.work().rowAttempts
      <<",\"selected_directions\":[";for(std::size_t i=0;i<f.selectedDirections.size();++i)std::cout<<(i?",":"")<<f.selectedDirections[i];
    std::cout<<"],\"selector_derivative_evaluations\":"<<f.rankSelectionWork.derivativeEvaluations
      <<",\"selector_derivative_operations\":"<<f.rankSelectionWork.derivativeOperations
      <<",\"fallback_attempted\":"<<(f.rankAwareFallbackAttempted?"true":"false")
      <<",\"fallback_improved\":"<<(f.rankAwareFallbackImproved?"true":"false")
      <<",\"fallback_stop\":\""<<constantFitStopName(f.rankAwareFallbackStop)<<"\",\"fallback_optimizer_stop\":\""<<lmStop(f.rankAwareFallbackOptimizerStop)
      <<"\",\"total_objective_work\":"<<objective.work().lossAttempts<<",\"cpu_seconds\":"<<cpu<<",\"wall_seconds\":"<<wall<<"}\n";
}
void searchOne(bool fallback,std::uint32_t seed){
    const auto train=rows(false,31,false);auto p=RegressionProblem::create(train,limits);auto seedExpr=makeSeed();
    SymbolicRegressionConfig cfg;cfg.population=24;cfg.elites=2;cfg.maxGenerationAttempts=20;cfg.maxEvaluations=96;
    cfg.maxTrainingLossAttempts=512;cfg.initialExpressionSlots=1;cfg.maximumInitializerWorkUnits=2000;
    cfg.grammar.operators={ExpressionKind::Add,ExpressionKind::Subtract,ExpressionKind::Multiply,ExpressionKind::Divide,ExpressionKind::Sin,ExpressionKind::Powi};
    cfg.grammar.exponents={2};cfg.grammar.continuousProbability=1;cfg.grammar.continuousLower=-8;cfg.grammar.continuousUpper=8;
    cfg.grammar.initialMaxDepth=5;cfg.grammar.mutationMaxDepth=8;cfg.fitting=fitConfig(fallback);
    cfg.fitting->maxLossAttempts=64;
    std::string offered=formatExpression(seedExpr,ExpressionTextFormat::Canonical);InitialExpressionProvider provider=[&](const RegressionProblem&,std::size_t,std::uint64_t){return InitialExpressionBatch{{seedExpr},1,"success",{}};};
    ExecutionContext ex(ExecutionConfig{1});RandomContext random(seed,ex);auto result=symbolicRegression(p,cfg,random,{},provider);
    std::size_t raw=999,prepared=999;for(std::size_t i=0;i<result.rawInitialExpressions.size();++i)if(result.rawInitialExpressions[i]==offered)raw=i;
    for(std::size_t i=0;i<result.preparedInitialExpressions.size();++i)if(result.preparedInitialExpressions[i]==offered)prepared=i;
    std::cout<<std::setprecision(17)<<"{\"kind\":\"search\",\"arm\":\""<<(fallback?"fallback":"ordinary")<<"\",\"seed\":"<<seed
      <<",\"offered_before_preparation\":\""<<offered<<"\",\"raw_slot\":"<<raw<<",\"prepared_slot\":"<<prepared
      <<",\"offered_training_mse\":"<<mse(seedExpr,train)
      <<",\"prepared_expression\":"<<(prepared==999?"null":"\""+result.preparedInitialExpressions[prepared]+"\"")
      <<",\"prepared_mse\":"<<(prepared==999?NAN:result.preparedInitialFitness[prepared].score())
      <<",\"winner\":"<<(result.best?"\""+formatExpression(result.best->expression(),ExpressionTextFormat::Canonical)+"\"":"null")
      <<",\"winner_training_mse\":"<<(result.best?result.best->fitness():NAN)<<",\"winner_heldout_mse\":"<<(result.best?mse(result.best->expression(),rows(false,32,true)):NAN)<<",\"candidate_evaluations\":"<<result.candidateEvaluations
      <<",\"training_loss_attempts\":"<<result.trainingWork.lossAttempts<<",\"fitting_loss_attempts\":"<<result.trainingWork.fittingLossAttempts
      <<",\"rank_selector_derivative_evaluations\":"<<result.rankSelectionWork.derivativeEvaluations
      <<",\"rank_fallback_attempts\":"<<result.rankAwareFallbackWork.attempts<<",\"search_stop\":\""<<searchStopName(result.stoppingReason)<<"\"}\n";
}
}
int main(){try{fitOne(false,"ordinary_all",false);fitOne(false,"fixed_denominator",false);fitOne(false,"fallback_all",true);
    fitOne(true,"ordinary_all",false);fitOne(true,"fixed_denominator",false);fitOne(true,"fallback_all",true);
    searchOne(false,202612031);searchOne(true,202612032);return 0;}catch(const std::exception& e){std::cerr<<"diagnostic_error="<<e.what()<<'\n';return 2;}}
