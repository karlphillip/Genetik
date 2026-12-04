#include <ConstantFitting.hpp>
#include <ExpressionFormatting.hpp>
#include <RationalFunctionRegression.hpp>
#include <SymbolicRegression.hpp>
#include <charconv>
#include <chrono>
#include <condition_variable>
#include <ctime>
#include <fstream>
#include <iostream>
#include <mutex>
#include <sstream>
#include <thread>

namespace {
double number(std::string_view s) { double v=0; auto r=std::from_chars(s.data(),s.data()+s.size(),v); if(r.ec!=std::errc{}||r.ptr!=s.data()+s.size()) throw std::runtime_error("invalid number"); return v; }
std::uint32_t seedValue(std::string_view s) { std::uint32_t v=0; auto r=std::from_chars(s.data(),s.data()+s.size(),v); if(r.ec!=std::errc{}||r.ptr!=s.data()+s.size()) throw std::runtime_error("invalid seed"); return v; }
std::string quote(std::string_view s) { std::string r="\""; for(char c:s){if(c=='\\'||c=='\"')r.push_back('\\'); if(c=='\n')r+="\\n"; else if(c=='\r')r+="\\r"; else r.push_back(c);} return r+"\""; }
std::vector<RegressionRow> readRows(const char* path) {
 std::ifstream in(path); if(!in) throw std::runtime_error("cannot open training CSV"); std::string line;
 if(!std::getline(in,line)||line!="x0,y") throw std::runtime_error("unexpected training header");
 std::vector<RegressionRow> rows; while(std::getline(in,line)){std::istringstream ss(line);std::string x,y,extra;if(!std::getline(ss,x,',')||!std::getline(ss,y,',')||std::getline(ss,extra,','))throw std::runtime_error("malformed CSV");rows.push_back({{number(x)},number(y)});} if(rows.empty())throw std::runtime_error("empty training split"); return rows;
}
}
int main(int argc,char** argv) {
 const auto wall0=std::chrono::steady_clock::now(); const auto cpu0=std::clock();
 try {
  if(argc<6||argc>8) throw std::runtime_error("usage: run_genetik METHOD SEED TRAIN.csv INTERNAL_WALL_SECONDS RUN_ID [POPULATION] [MAX_EVALUATIONS]");
  std::string method=argv[1]; auto seed=seedValue(argv[2]); double wallLimit=number(argv[4]);
  std::string runId=argv[5];
  if(wallLimit<=0||wallLimit>=120) throw std::runtime_error("internal wall cap must be below 120s");
  auto rows=readRows(argv[3]);
  if(method=="rational_control") {
   std::vector<RationalObservation> obs; for(auto r:rows) obs.push_back({r.inputs[0],r.target});
   RationalConfig c; c.maximumNumeratorDegree=2; c.maximumDenominatorDegree=2; c.refineWithLM=true;
   auto fit=fitRationalFunction(obs,c);
   std::cout.precision(17); std::cout<<"{\"run_id\":"<<quote(runId)<<",\"task\":\"synthetic_rational\",\"framework\":\"GenetikRationalControl\",\"seed\":"<<seed<<",\"status\":"<<quote(rationalStatusName(fit.status))<<",\"detail\":"<<quote(fit.detail)<<",\"selected\":";
   if(fit.selected){auto const& m=fit.models[*fit.selected]; auto equation=formatExpression(m.expression,ExpressionTextFormat::Canonical);
    std::cout<<*fit.selected<<",\"equation\":"<<quote(equation)<<",\"expression\":"<<quote(equation)<<",\"selected_expression\":"<<quote(equation)<<",\"denominator_expression\":"<<quote(formatExpression(m.denominatorExpression,ExpressionTextFormat::Canonical))<<",\"training_sse\":"<<m.trainingSSE<<",\"numerator_degree\":"<<m.numeratorDegree<<",\"denominator_degree\":"<<m.denominatorDegree<<",\"domain_status\":";
    std::vector<double> xs; for(int i=0;i<=2000;++i) xs.push_back(-1.+i/1000.);
    auto domain=assessRationalDomain(m,xs,{-1,1},c.minimumAbsoluteDenominator); std::cout<<quote(domainStatusName(domain.status));
    std::cout<<",\"public_model_predictions\":["; for(std::size_t i=0;i<obs.size();++i){if(i)std::cout<<','; auto prediction=m.predict(obs[i].x,c.minimumAbsoluteDenominator); if(!prediction)throw std::runtime_error("selected public model failed prediction"); std::cout<<*prediction;} std::cout<<']';
   } else std::cout<<"null,\"equation\":null,\"training_sse\":null,\"numerator_degree\":null,\"denominator_degree\":null,\"domain_status\":\"unavailable\"";
   double mse=fit.selected?fit.models[*fit.selected].trainingSSE/static_cast<double>(obs.size()):0.0;
   std::cout<<",\"training_mse\":";if(fit.selected)std::cout<<mse;else std::cout<<"null";
   std::cout<<",\"candidate_evaluations\":0,\"training_loss_attempts\":"<<fit.trainingLossEvaluations<<",\"fitting_loss_attempts\":"<<fit.trainingLossEvaluations<<",\"lm_objective_evaluations\":"<<fit.lmWork.objectiveEvaluations<<",\"lm_jacobian_evaluations\":"<<fit.lmWork.jacobianEvaluations<<",\"lm_arithmetic\":"<<fit.lmWork.mathematicalOperations<<",\"stop\":"<<quote(rationalStatusName(fit.status))<<",\"cpu_seconds\":"<<double(std::clock()-cpu0)/CLOCKS_PER_SEC<<",\"wall_seconds\":"<<std::chrono::duration<double>(std::chrono::steady_clock::now()-wall0).count()<<",\"attempted_families\":"<<fit.attemptedFamilies<<",\"training_loss_evaluations\":"<<fit.trainingLossEvaluations<<",\"arithmetic_operations\":"<<fit.arithmeticOperations<<",\"linear_algebra_operations\":"<<fit.linearAlgebraOperations<<",\"lm_objective_evaluations\":"<<fit.lmWork.objectiveEvaluations<<",\"lm_jacobian_evaluations\":"<<fit.lmWork.jacobianEvaluations<<",\"status_code\":"<<quote(rationalStatusName(fit.status))<<"}\n"; return 0;
  }
  if(method!="ordinary_lm") throw std::runtime_error("unknown method");
  auto problem=RegressionProblem::create(rows,ExpressionLimits{25,8,8.0});
  SymbolicRegressionConfig cfg; cfg.population=argc>=7?static_cast<std::size_t>(number(argv[6])):128; if(!cfg.population||cfg.population>128)throw std::runtime_error("population outside [1,128]"); cfg.maxGenerationAttempts=UINT32_MAX; cfg.maxEvaluations=argc==8?static_cast<std::uint64_t>(number(argv[7])):UINT64_MAX; cfg.maxTrainingLossAttempts=UINT64_MAX;
  cfg.grammar.operators={ExpressionKind::Add,ExpressionKind::Subtract,ExpressionKind::Multiply,ExpressionKind::Divide,ExpressionKind::Sin};
  cfg.grammar.continuousProbability=1.;cfg.grammar.continuousLower=-8.;cfg.grammar.continuousUpper=8.;cfg.grammar.initialMaxDepth=8;cfg.grammar.mutationMaxDepth=8;
  ConstantFitConfig f;f.method=ConstantFitMethod::LevenbergMarquardt;f.lower=-8.;f.upper=8.;f.initialStep=1.;f.minimumStep=1e-6;f.maxLossAttempts=64;f.maxSweeps=32;f.maxProposals=2048;
  f.levenbergMarquardt.maxIterations=64;f.levenbergMarquardt.maxObjectiveEvaluations=64;f.levenbergMarquardt.maxJacobianEvaluations=64;f.levenbergMarquardt.maxMathematicalOperations=1000000;f.levenbergMarquardt.lossTolerance=1e-24;f.rankTolerance=1e-10;cfg.fitting=f;
  ExecutionContext execution(ExecutionConfig{1});RandomContext random(seed,execution);std::mutex m;std::condition_variable cv;bool done=false;
  std::thread timer([&]{std::unique_lock lock(m);if(!cv.wait_for(lock,std::chrono::duration<double>(wallLimit),[&]{return done;}))execution.requestStop();});
  const auto searchStart=std::chrono::steady_clock::now();
  SymbolicRegressionResult result;
  try { result=symbolicRegression(problem,cfg,random); }
  catch (...) { {std::lock_guard lock(m);done=true;} cv.notify_all(); timer.join(); throw; }
  {std::lock_guard lock(m);done=true;}cv.notify_all();timer.join();
  auto cpu=double(std::clock()-cpu0)/CLOCKS_PER_SEC;auto now=std::chrono::steady_clock::now();auto wall=std::chrono::duration<double>(now-wall0).count();auto searchWall=std::chrono::duration<double>(now-searchStart).count();auto startupWall=std::chrono::duration<double>(searchStart-wall0).count();
  std::cout.precision(17);std::cout<<"{\"run_id\":"<<quote(runId)<<",\"task\":\"synthetic_sinusoid\",\"framework\":\"Genetik\",\"seed\":"<<seed<<",\"equation\":";
  if(result.best)std::cout<<quote(formatExpression(result.best->expression(),ExpressionTextFormat::Canonical));else std::cout<<"null";
  std::cout<<",\"expression\":";if(result.best)std::cout<<quote(formatExpression(result.best->expression(),ExpressionTextFormat::Canonical));else std::cout<<"null";
  std::cout<<",\"training_mse\":";if(result.best)std::cout<<result.best->fitness();else std::cout<<"null";
  std::cout<<",\"candidate_evaluations\":"<<result.candidateEvaluations<<",\"training_loss_attempts\":"<<result.trainingWork.lossAttempts<<",\"fitting_loss_attempts\":"<<result.trainingWork.fittingLossAttempts<<",\"lm_objective_evaluations\":"<<result.optimizerWork.objectiveEvaluations<<",\"lm_jacobian_evaluations\":"<<result.optimizerWork.jacobianEvaluations<<",\"lm_arithmetic\":"<<result.optimizerWork.mathematicalOperations<<",\"selector_evaluations\":0,\"ordinary_singular_stops\":0,\"fallback_attempts\":0,\"fits_improved\":0,\"stop\":"<<quote(searchStopName(result.stoppingReason))<<",\"startup_seconds\":"<<startupWall<<",\"search_seconds\":"<<searchWall<<",\"cpu_seconds\":"<<cpu<<",\"wall_seconds\":"<<wall<<"}\n";
  return result.best?0:4;
 } catch(const std::exception& e){std::cerr<<"adapter_error="<<e.what()<<'\n';return 2;}
}
