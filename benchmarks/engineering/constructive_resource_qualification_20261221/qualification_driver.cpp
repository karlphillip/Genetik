#include <ConstructiveInitializer.hpp>
#include <ExpressionParsing.hpp>
#include <set>
#include <sys/resource.h>
#include <chrono>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <random>
#include <sstream>
#include <string>
#include <vector>
#ifdef GENETIK_ALLOCATION_PROBE
#include <atomic>
#include <cstdlib>
#include <new>
namespace allocation_probe {
inline std::atomic<std::uint64_t> count{0};
inline std::atomic<std::uint64_t> bytes{0};
}
void* operator new(std::size_t size) {
  if (void* memory = std::malloc(size ? size : 1)) {
    allocation_probe::count.fetch_add(1, std::memory_order_relaxed);
    allocation_probe::bytes.fetch_add(size, std::memory_order_relaxed);
    return memory;
  }
  throw std::bad_alloc();
}
void* operator new[](std::size_t size) { return ::operator new(size); }
void operator delete(void* memory) noexcept { std::free(memory); }
void operator delete(void* memory, std::size_t) noexcept { std::free(memory); }
void operator delete[](void* memory) noexcept { std::free(memory); }
void operator delete[](void* memory, std::size_t) noexcept { std::free(memory); }
#endif

namespace {
struct Spec { const char* name; std::size_t d; double lo, hi; };
const Spec specs[] = {{"mixed",2,-0.8,0.8},{"nested",3,-0.7,0.7},{"polynomial",3,-0.8,0.8},
{"transcendental",2,-0.8,0.8},{"logradical",2,0.1,1.8},{"feynman5",5,-0.8,0.8},
{"nonlinear_product",3,-0.7,0.7},{"fitted_compound",2,-0.8,0.8}};
double target(std::size_t w, const std::vector<double>& x) {
  switch(w) {
    case 0: return .4*x[0] + std::sin(x[0]*x[1]) - .2*x[1];
    case 1: return std::sin(x[0]*x[1] + .3*x[2]) + .25*std::cos(x[0]+x[2]);
    case 2: return .7*x[0]*x[0] - .35*x[0]*x[1] + .2*x[2] + .1;
    case 3: return std::sin(1.3*x[0]) + .25*std::cos(x[0]*x[1]);
    case 4: return std::log(x[0]+1.0) + std::sqrt(x[1]+1.0);
    case 5: return x[0]*x[1] / std::sqrt(1.0 + x[2]*x[2] + x[3]*x[3] + x[4]*x[4]);
    case 6: return 0.6*std::exp(x[0]*x[1]) + 0.4*std::sin(x[2]);
    default: return 0.6*std::exp(0.7*x[0]*x[1]) + 0.4*std::sin(1.2*x[1]);
  }
}
std::vector<RegressionRow> rows(std::size_t w, std::size_t n, std::uint64_t seed) {
  std::mt19937_64 g(seed); std::uniform_real_distribution<double> u(specs[w].lo,specs[w].hi);
  std::vector<RegressionRow> r; r.reserve(n);
  for(std::size_t i=0;i<n;++i){std::vector<double>x(specs[w].d);for(auto&v:x)v=u(g);r.push_back({x,target(w,x)});}return r;
}
std::size_t rss(){rusage r{};getrusage(RUSAGE_SELF,&r);return (std::size_t)r.ru_maxrss*1024;}
std::uint64_t textHash(const std::vector<std::string>& values){std::uint64_t h=1469598103934665603ULL;for(const auto&s:values){for(unsigned char c:s){h^=c;h*=1099511628211ULL;}h^=0xff;h*=1099511628211ULL;}return h;}
}
int main(int argc,char**argv){
#ifndef OLD_CONSTRUCTIVE_HEADER
  if(argc>1 && std::string(argv[1])=="construct") {
    std::cout<<"workload\tseed\tdims\trows\tstatus\twork\tcount\tpeak_rss_bytes\tdetail\n";
    const int first = argc > 2 ? std::stoi(argv[2]) : 0;
    const int last = argc > 2 ? first + 1 : 7;
    for(std::size_t w=first;w<static_cast<std::size_t>(last);++w){const std::size_t n=argc>9?std::stoull(argv[9]):(w==5?512:128);const std::vector<std::uint64_t> seeds=argc>8?std::vector<std::uint64_t>{std::stoull(argv[8])}:std::vector<std::uint64_t>{1701};for(std::uint64_t seed:seeds){
      auto p=RegressionProblem::create(rows(w,n,seed),{31,6,2}); ExpressionGrammar grammar;
      grammar.operators={ExpressionKind::Add,ExpressionKind::Subtract,ExpressionKind::Multiply,
        ExpressionKind::Divide,ExpressionKind::Sin,ExpressionKind::Cos,ExpressionKind::Exp,
        ExpressionKind::Log,ExpressionKind::Sqrt}; grammar.initialMaxDepth=5;
      if (argc > 10) {
        const int mode = std::stoi(argv[10]);
        if (mode == 1) { grammar.operators={ExpressionKind::Add,ExpressionKind::Subtract,ExpressionKind::Multiply}; grammar.constants={-1.0,0.0,1.0}; }
        if (mode == 2) { grammar.operators={ExpressionKind::Add,ExpressionKind::Multiply,ExpressionKind::Sin,ExpressionKind::Cos}; grammar.constants={0.0,1.0}; }
      }
      ConstructiveInitializerConfig c;c.seed=seed;c.maximumFeatureNodes=6;c.maximumFeaturePool=320;c.retainedProducts=96;c.beamWidth=4;c.maximumWorkUnits=100'000'000;c.maximumFeatureBytes=64*1024*1024;c.maximumPairCandidates=2'000'000;c.maximumEnumeratedFeatures=100'000;
      if (argc > 3) c.maximumFeatureNodes = std::stoull(argv[3]);
      if (argc > 4) c.maximumFeatureBytes = std::stoull(argv[4]);
      if (argc > 5) c.maximumWorkUnits = std::stoull(argv[5]);
      if (argc > 6) c.maximumPairCandidates = std::stoull(argv[6]);
      if (argc > 7) c.maximumEnumeratedFeatures = std::stoull(argv[7]);
      const auto allocationCountBefore =
#ifdef GENETIK_ALLOCATION_PROBE
          allocation_probe::count.load(std::memory_order_relaxed);
#else
          0;
#endif
      const auto allocatedBytesBefore =
#ifdef GENETIK_ALLOCATION_PROBE
          allocation_probe::bytes.load(std::memory_order_relaxed);
#else
          0;
#endif
      const auto t=std::clock();auto built=genetik_constructive_detail::buildJointCandidates(*p,grammar,seed,2,c);double cpu=(double)(std::clock()-t)/CLOCKS_PER_SEC;
      const auto allocationCountAfter =
#ifdef GENETIK_ALLOCATION_PROBE
          allocation_probe::count.load(std::memory_order_relaxed);
#else
          0;
#endif
      const auto allocatedBytesAfter =
#ifdef GENETIK_ALLOCATION_PROBE
          allocation_probe::bytes.load(std::memory_order_relaxed);
#else
          0;
#endif
      const auto& b=built.batch;const auto& s=built.stats;
      std::cout<<specs[w].name<<'\t'<<seed<<'\t'<<specs[w].d<<'\t'<<n<<'\t'<<b.status<<'\t'<<b.workUnits<<'\t'<<b.expressions.size()<<'\t'<<rss()<<'\t'<<b.detail<<"\tcpu="<<std::setprecision(6)<<cpu<<" generated="<<s.generated<<" evaluated="<<s.evaluated<<" valid="<<s.valid<<" rows="<<s.featureRows<<" pairAttempts="<<s.compositionAttempts<<" pairUnique="<<s.uniquePairScores<<" screen="<<s.screeningOperations<<" modeled="<<s.constructionCandidates<<" retainedBytes="<<s.peakFeatureBytes<<" estimateBytes="<<s.estimatedWorkspaceBytes<<" generationCpu="<<s.generationCpu<<" featureCpu="<<s.featureCpu<<" pairCpu="<<s.compositionCpu<<" screeningCpu="<<s.screeningCpu<<" allocationCount="<<(allocationCountAfter-allocationCountBefore)<<" allocatedBytes="<<(allocatedBytesAfter-allocatedBytesBefore)<<" equations=";
      for (const auto& text : s.selectedEquations) std::cout<<'['<<text<<']';
      std::cout<<" featureCount="<<s.selectedFeatureExpressions.size()<<" featureHash="<<textHash(s.selectedFeatureExpressions)
               <<" productCount="<<s.selectedProductExpressions.size()<<" productHash="<<textHash(s.selectedProductExpressions);
      std::cout<<'\n';
    }}return 0;
  }
#endif
  if(argc>1 && (std::string(argv[1])=="run" || std::string(argv[1])=="fixed")) {
    const bool fixedWork = std::string(argv[1]) == "fixed";
    if(argc<8 || argc>10){std::cerr<<"run|fixed <workload 0..7> <arm A|B|C> <cpu seconds> <dataset seed> <feature nodes> <baseline CPU per 12000 attempts> [search seed] [initializer seed]\n";return 2;}
    const std::size_t w=std::stoull(argv[2]); const std::string arm=argv[3];
    const double cpuTarget=std::stod(argv[4]); const std::uint64_t dataset=std::stoull(argv[5]);
    const std::size_t featureNodes=std::stoull(argv[6]); const double calibrationCpu=std::stod(argv[7]); const std::uint64_t searchSeed=argc>8?std::stoull(argv[8]):dataset+910000; const std::uint64_t initializerSeed=argc>9?std::stoull(argv[9]):(searchSeed^0x9e3779b9ULL); const std::size_t n=w==5?512:128;
    auto train=RegressionProblem::create(rows(w,n,dataset),{31,6,2});
    auto test=RegressionProblem::create(rows(w,512,dataset+100000),{31,6,2});
    ExpressionGrammar grammar; grammar.operators={ExpressionKind::Add,ExpressionKind::Subtract,
      ExpressionKind::Multiply,ExpressionKind::Divide,ExpressionKind::Sin,ExpressionKind::Cos,
      ExpressionKind::Exp,ExpressionKind::Log,ExpressionKind::Sqrt}; grammar.initialMaxDepth=5;
    SymbolicRegressionConfig cfg; cfg.population=48;cfg.elites=2;cfg.grammar=grammar;
    cfg.fitting.emplace();cfg.fitting->lower=-2;cfg.fitting->upper=2;cfg.fitting->initialStep=.5;
    cfg.fitting->minimumStep=1e-8;cfg.fitting->maxSweeps=4;cfg.fitting->maxProposals=64;
    cfg.fitting->maxLossAttempts=64;
    const auto lossCap=fixedWork?std::uint64_t{12000}:
      static_cast<std::uint64_t>(12000.0*cpuTarget/calibrationCpu);
    const std::uint64_t reserve=std::min<std::uint64_t>(1200,lossCap/4);
    cfg.maxTrainingLossAttempts=std::max<std::uint64_t>(lossCap,static_cast<std::uint64_t>(cfg.population)+reserve);
    cfg.maxEvaluations=fixedWork?lossCap:
      std::max<std::uint64_t>(cfg.population,lossCap/12);
    cfg.maxGenerationAttempts=static_cast<std::uint32_t>(cfg.maxEvaluations/cfg.population+2);
    cfg.fitEveryGenerations=1; cfg.initialExpressionSlots=arm=="B"||arm=="C"?2:0;
    InitialExpressionProvider provider;
    std::string initStatus="disabled";std::uint64_t initWork=0;std::size_t initCount=0;
    double initCpu=0;std::size_t initPeak=0;
    if(cfg.initialExpressionSlots){ConstructiveInitializerConfig cc;cc.seed=initializerSeed;cc.maximumFeatureNodes=featureNodes;
      cc.maximumFeatureBytes=64*1024*1024;cc.maximumWorkUnits=100'000'000;cc.maximumFeaturePool=320;
      cc.retainedProducts=96;cc.maximumPairCandidates=2'000'000;cc.maximumEnumeratedFeatures=100'000;
      provider=constructiveInitialExpressionProvider(grammar,cc);cfg.maximumInitializerWorkUnits=cc.maximumWorkUnits;
      provider=[provider,&initStatus,&initWork,&initCount,&initCpu,&initPeak](const RegressionProblem&p,std::size_t m,std::uint64_t allowance){
        const auto start=std::clock();auto batch=provider(p,m,allowance);initCpu=(double)(std::clock()-start)/CLOCKS_PER_SEC;
        initStatus=batch.status;initWork=batch.workUnits;initCount=batch.expressions.size();rusage ru{};getrusage(RUSAGE_SELF,&ru);initPeak=(std::size_t)ru.ru_maxrss*1024;return batch;};
    }
    {SymbolicFinalRefinementConfig rf;rf.maxLossAttempts=reserve;rf.fitting.emplace();rf.fitting->lower=-2;
      rf.fitting->upper=2;rf.fitting->initialStep=.5;rf.fitting->minimumStep=1e-10;rf.fitting->maxSweeps=128;
      rf.fitting->maxProposals=8192;rf.fitting->maxLossAttempts=400;cfg.finalRefinement=rf;}
    auto objective=std::make_shared<TrainingObjective>(train,cfg.maxTrainingLossAttempts);
    const auto cpu0=std::clock();const auto wall0=std::chrono::steady_clock::now();std::set<std::string> unique;
    double firstTrainRecovery=-1,initialTrain=std::numeric_limits<double>::infinity();std::string initialExpr;
    cfg.generationSnapshot=[&](const SymbolicRegressionSnapshot&s){for(const auto&c:s.committedCandidates)
      unique.insert(genetik_detail::expressionStructureKey(c.expression()));
      if(s.generation==0){
        if(s.best.fitnessState()==FitnessState::Valid) initialTrain=s.best.fitness();
        initialExpr=s.best.expression().toString();
      }
      if(firstTrainRecovery<0&&s.best.fitnessState()==FitnessState::Valid&&s.best.fitness()<=1e-4)
        firstTrainRecovery=(double)(std::clock()-cpu0)/CLOCKS_PER_SEC;
      const double used=(double)(std::clock()-cpu0)/CLOCKS_PER_SEC;
      const double stopAt=std::max(0.25,cpuTarget-0.8);
      if(!fixedWork&&used>=stopAt&&objective->work().lossAttempts<cfg.maxTrainingLossAttempts-reserve)
        objective->setPhaseMaximum(objective->work().lossAttempts);
      return false;};
    RandomContext rng(static_cast<std::uint32_t>(searchSeed));auto result=symbolicRegression(train,cfg,rng,objective,provider);
    const double totalCpu=(double)(std::clock()-cpu0)/CLOCKS_PER_SEC;
    const double wall=std::chrono::duration<double>(std::chrono::steady_clock::now()-wall0).count();
    std::ostringstream rngState; rngState << rng.engine();
    const auto rngStateHash = textHash(std::vector<std::string>{rngState.str()});
    double trainMse=std::numeric_limits<double>::infinity(),testMse=trainMse;
    std::size_t nodes=0,depth=0;std::string expr="";double initialTest=std::numeric_limits<double>::infinity();
    bool invalidBest=false;
    if(result.best){expr=result.best->expression().toString();nodes=result.best->expression().nodeCount();depth=result.best->expression().depth();
      if(result.best->fitnessState()==FitnessState::Valid && std::isfinite(result.best->fitness())){
        trainMse=result.best->fitness();
        const auto heldout=test->measure(result.best->expression()).loss;
        testMse=heldout.state()==FitnessState::Valid?heldout.score():std::numeric_limits<double>::infinity();
      } else invalidBest=true;
      if(!initialExpr.empty()){
        auto initial=parseExpression(initialExpr,specs[w].d,{},train->limits());
        const auto heldout=test->measure(initial).loss;
        initialTest=heldout.state()==FitnessState::Valid?heldout.score():std::numeric_limits<double>::infinity();
      }}
    rusage ru{};getrusage(RUSAGE_SELF,&ru);const auto peak=(std::size_t)ru.ru_maxrss*1024;
    std::cout<<std::setprecision(17)<<specs[w].name<<'\t'<<arm<<'\t'<<cpuTarget<<'\t'<<dataset<<'\t'<<searchSeed<<'\t'
      <<totalCpu<<'\t'<<wall<<'\t'<<initCpu<<'\t'<<peak<<'\t'<<initPeak<<'\t'<<result.trainingWork.lossAttempts<<'\t'
      <<result.trainingWork.fittingInvocations<<'\t'<<result.trainingWork.fittingLossAttempts<<'\t'
      <<result.finalRefinementWork.lossAttempts<<'\t'<<result.candidateEvaluations<<'\t'<<result.publishedGenerations<<'\t'
      <<result.attemptedGenerations<<'\t'<<result.unpublishedLossAttempts<<'\t'<<unique.size()<<'\t'
      <<(initStatus=="disabled"?"disabled":initStatus)<<'\t'<<initWork<<'\t'<<initCount<<'\t'
      <<trainMse<<'\t'<<testMse<<'\t'<<(trainMse<=1e-4)<<'\t'<<(testMse<=1e-4)<<'\t'<<nodes<<'\t'<<depth<<'\t'
      <<firstTrainRecovery<<'\t'<<initialTrain<<'\t'<<initialTest<<'\t'
      <<(invalidBest?"invalid_best_":"")<<searchStopName(result.stoppingReason)<<'\t'<<rngStateHash<<'\t'<<expr<<'\n';
    return 0;
  }
  std::cerr<<"usage: budget_scaling_20261220 construct|run|fixed\n";return 2;
}
