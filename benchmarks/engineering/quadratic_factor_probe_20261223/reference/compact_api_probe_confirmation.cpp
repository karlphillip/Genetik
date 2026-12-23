#include <ConstructiveInitializer.hpp>
#include <ExpressionParsing.hpp>
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <ctime>
#include <iomanip>
#include <iostream>
#include <numeric>
#include <random>
#include <set>
#include <sstream>
#include <string>
#include <tuple>
#include <vector>
#ifdef COMPACT_ALLOC_PROBE
#include <cstdlib>
#include <new>
namespace alloc_probe {
struct alignas(std::max_align_t) Header { std::size_t n; };
std::atomic<std::size_t> live{0}, peak{0}, count{0}, total{0};
void* allocate(std::size_t n) {
  const auto bytes = n + sizeof(Header);
  auto* h = static_cast<Header*>(std::malloc(bytes ? bytes : sizeof(Header)));
  if (!h) throw std::bad_alloc();
  h->n = n;
  const auto now = live.fetch_add(n, std::memory_order_relaxed) + n;
  auto prior = peak.load(std::memory_order_relaxed);
  while (prior < now && !peak.compare_exchange_weak(prior, now, std::memory_order_relaxed)) {}
  count.fetch_add(1, std::memory_order_relaxed); total.fetch_add(n, std::memory_order_relaxed);
  return h + 1;
}
void release(void* p) noexcept {
  if (!p) return;
  auto* h = static_cast<Header*>(p) - 1;
  live.fetch_sub(h->n, std::memory_order_relaxed); std::free(h);
}
std::size_t begin(){const auto b=live.load(std::memory_order_relaxed);peak.store(b,std::memory_order_relaxed);count=0;total=0;return b;}
std::size_t end(std::size_t b){const auto p=peak.load(std::memory_order_relaxed);return p>=b?p-b:0;}
}
void* operator new(std::size_t n) { return alloc_probe::allocate(n); }
void* operator new[](std::size_t n) { return alloc_probe::allocate(n); }
void operator delete(void* p) noexcept { alloc_probe::release(p); }
void operator delete[](void* p) noexcept { alloc_probe::release(p); }
void operator delete(void* p, std::size_t) noexcept { alloc_probe::release(p); }
void operator delete[](void* p, std::size_t) noexcept { alloc_probe::release(p); }
#endif

namespace {
struct Spec { const char* name; std::size_t dimensions, rows; double lo, hi; };
const Spec specs[] = {
  {"poly2",2,128,-0.8,0.8}, {"lograd2",2,128,0.15,1.8},
  {"poly3_sparse",3,128,-0.9,0.9}, {"poly3_correlated",3,128,-0.8,0.8},
  {"nested3",3,128,-0.7,0.7}, {"exp_product3",3,128,-0.7,0.7},
  {"rational3",3,128,-0.8,0.8}, {"trig3",3,128,-0.8,0.8},
  {"feynman5",5,512,-0.7,0.7}, {"sparsepoly8",8,128,-0.7,0.7},
  {"outclass3",3,128,-0.7,0.7}, {"poly5_sparse",5,128,-0.7,0.7},
  {"poly3_cubic",3,128,-0.7,0.7}, {"poly5_interactions",5,128,-0.7,0.7}
};
struct Law {
  std::string name, targetText;
  std::vector<std::pair<std::vector<unsigned>,double>> polynomial;
  double operator()(const std::vector<double>& x) const {
    if(!polynomial.empty()){double y=0;for(const auto&[power,c]:polynomial){double m=1;for(std::size_t i=0;i<power.size();++i)for(unsigned k=0;k<power[i];++k)m*=x[i];y+=c*m;}return y;}
    if(name=="lograd2") return std::log(x[0]+1.0)+.4*std::sqrt(x[1]+1.0);
    if(name=="nested3") return std::sin(x[0]*x[1]+.3*x[2])+.25*std::cos(x[0]+x[2]);
    if(name=="exp_product3") return .55*std::exp(.5*x[0]*x[1])+.35*std::sin(x[2]);
    if(name=="rational3") return .6*x[0]/(1.0+.25*x[1])+.2*x[2];
    if(name=="trig3") return std::sin(1.1*x[0]*x[1])+.3*std::cos(x[2]);
    if(name=="feynman5") return x[0]*x[1]/std::sqrt(1.0+x[2]*x[2]+x[3]*x[3]+x[4]*x[4]);
    return .4*x[0]+std::sin(x[0]*x[1])-.2*x[2];
  }
};
Law makeLaw(std::size_t wi,std::uint64_t seed){
  Law law;law.name=specs[wi].name;const auto d=specs[wi].dimensions;
  if(law.name=="poly3_cubic"||law.name=="poly5_interactions") {
    std::vector<std::vector<unsigned>> powers;
    if(law.name=="poly3_cubic") powers={{3,0,0},{0,2,1},{1,0,0},{0,0,2}};
    else powers={{1,0,0,0,0},{0,1,0,0,0},{1,1,0,0,0},{0,0,1,1,0},{0,0,0,0,2},{0,0,0,1,1}};
    std::mt19937_64 rng(seed^0x5a5a5a5aa5a5a5a5ULL);std::uniform_real_distribution<double> c(-.9,.9);
    const ExpressionLimits targetLimits{1023,64,2};std::vector<Expression> terms;terms.reserve(powers.size());
    for(const auto& power:powers){const double coefficient=c(rng);law.polynomial.push_back({power,coefficient});
      Expression term=Expression::constant(coefficient,d,targetLimits);
      for(std::size_t i=0;i<d;++i)for(unsigned z=0;z<power[i];++z)
        term=Expression::binary(ExpressionKind::Multiply,term,Expression::variable(i,d,targetLimits),targetLimits);
      terms.push_back(std::move(term));}
    auto sum=[&](auto&& self,std::size_t first,std::size_t last)->Expression{
      if(last-first==1)return terms[first];const auto mid=first+(last-first)/2;
      return Expression::binary(ExpressionKind::Add,self(self,first,mid),self(self,mid,last),targetLimits);
    };
    law.targetText=sum(sum,0,terms.size()).toString();return law;
  }
  if(law.name=="poly2"||law.name=="poly3_sparse"||law.name=="poly3_correlated"||law.name=="sparsepoly8"||law.name=="poly5_sparse"){
    const auto d=specs[wi].dimensions;std::vector<std::vector<unsigned>> basis;
    for(std::size_t i=0;i<d;++i){std::vector<unsigned> p(d);p[i]=1;basis.push_back(p);}
    for(std::size_t i=0;i<d;++i)for(std::size_t j=i;j<d;++j){std::vector<unsigned> p(d);++p[i];++p[j];basis.push_back(p);}
    std::mt19937_64 rng(seed^0xa5a5a5a55a5a5a5aULL);std::shuffle(basis.begin(),basis.end(),rng);
    const auto n=std::min<std::size_t>(basis.size(),1+static_cast<std::size_t>(seed%6));std::uniform_real_distribution<double> c(-.9,.9);
    std::sort(basis.begin(),basis.begin()+static_cast<std::ptrdiff_t>(n));
    const ExpressionLimits targetLimits{1023,64,2};std::vector<Expression> terms;terms.reserve(n);
    for(std::size_t k=0;k<n;++k){const auto& powers=basis[k];const double coefficient=c(rng);law.polynomial.push_back({powers,coefficient});
      Expression term=Expression::constant(coefficient,d,targetLimits);
      for(std::size_t i=0;i<d;++i)for(unsigned z=0;z<powers[i];++z)
        term=Expression::binary(ExpressionKind::Multiply,term,Expression::variable(i,d,targetLimits),targetLimits);
      terms.push_back(std::move(term));}
    auto sum=[&](auto&& self,std::size_t first,std::size_t last)->Expression{
      if(last-first==1)return terms[first];const auto mid=first+(last-first)/2;
      return Expression::binary(ExpressionKind::Add,self(self,first,mid),self(self,mid,last),targetLimits);
    };
    law.targetText=sum(sum,0,terms.size()).toString();return law;
  }
  law.targetText=law.name=="lograd2"?"log(x0+1)+0.4*sqrt(x1+1)":law.name=="nested3"?"sin(x0*x1+0.3*x2)+0.25*cos(x0+x2)":law.name=="exp_product3"?"0.55*exp(0.5*x0*x1)+0.35*sin(x2)":law.name=="rational3"?"0.6*x0/(1+0.25*x1)+0.2*x2":law.name=="trig3"?"sin(1.1*x0*x1)+0.3*cos(x2)":law.name=="feynman5"?"x0*x1/sqrt(1+x2*x2+x3*x3+x4*x4)":"0.4*x0+sin(x0*x1)-0.2*x2";
  return law;
}
std::vector<RegressionRow> rowsFor(std::size_t wi,std::size_t n,std::uint64_t sampleSeed,std::uint64_t lawSeed,int mode) {
  const auto& s=specs[wi]; const auto law=makeLaw(wi,lawSeed); const auto target=parseExpression(law.targetText,s.dimensions,{},ExpressionLimits{1023,64,2}); std::mt19937_64 rng(sampleSeed);
  const double scale=0.7+double((lawSeed/7)%7)*0.1; const double extra=mode==2?1.25:1.0;
  std::uniform_real_distribution<double> ud(s.lo*scale*extra,s.hi*scale*extra);
  std::normal_distribution<double> unitNoise(0.0, 1.0); const double noiseScale = mode==3 ? .015 : 0.0;
  std::vector<RegressionRow> rows; rows.reserve(n);
  for(std::size_t r=0;r<n;++r){std::vector<double>x(s.dimensions);for(auto&v:x)v=ud(rng);
    if(s.name==std::string("poly3_correlated") && x.size()>=3) x[1]=0.96*x[0]+0.04*x[1];
    const auto value=target.evaluate(x);if(!value.valid())throw std::runtime_error("invalid generated target");const double y=value.value()+unitNoise(rng)*noiseScale; rows.push_back({std::move(x),y});}
  return rows;
}
ExpressionGrammar grammar() { ExpressionGrammar g; g.operators={ExpressionKind::Add,ExpressionKind::Subtract,ExpressionKind::Multiply,
 ExpressionKind::Divide,ExpressionKind::Sin,ExpressionKind::Cos,ExpressionKind::Exp,ExpressionKind::Log,ExpressionKind::Sqrt};
 g.initialMaxDepth=5; return g; }
std::uint64_t addSat(std::uint64_t a,std::uint64_t b){return b>UINT64_MAX-a?UINT64_MAX:a+b;}
std::uint64_t mulSat(std::uint64_t a,std::uint64_t b){return a&&b>UINT64_MAX/a?UINT64_MAX:a*b;}
std::size_t addSize(std::size_t a,std::size_t b){if(b>SIZE_MAX-a) throw std::length_error("size overflow");return a+b;}
std::size_t mulSize(std::size_t a,std::size_t b){if(a&&b>SIZE_MAX/a) throw std::length_error("size overflow");return a*b;}
std::vector<genetik_constructive_detail::Feature> quadraticFeatures(const RegressionProblem& p) {
  using namespace genetik_constructive_detail; const auto d=p.dimensions(); const auto n=p.sampleCount();
  std::vector<Feature> f; f.reserve(d+d*(d+1)/2);
  auto add=[&](Expression e){Feature x{std::move(e),{},true,{}};x.values.reserve(n);
    for(const auto&r:p.trainingRows()){auto v=x.expression.evaluate(r.inputs);if(!v.valid())throw std::runtime_error("invalid feature");x.values.push_back(v.value());}f.push_back(std::move(x));};
  for(std::size_t i=0;i<d;++i) add(Expression::variable(i,d,p.limits()));
  const auto variables=d;
  for(std::size_t i=0;i<variables;++i)for(std::size_t j=i;j<variables;++j)
    add(Expression::binary(ExpressionKind::Multiply,f[i].expression,f[j].expression,p.limits()));
  return f;
}
struct Built { InitialExpressionBatch batch; std::size_t features{}, estimatedBytes{}; std::uint64_t estimateWork{}; double featureCpu{},beamCpu{}; };
Built compactBuild(const RegressionProblem& p,const ExpressionGrammar& g,std::size_t slots,std::uint64_t allowance,std::uint64_t seed,bool randomize) {
  using namespace genetik_constructive_detail; Built out; const auto d=p.dimensions(), n=p.sampleCount();
  std::size_t m;
  try {m=addSize(d,mulSize(d,d+1)/2);} catch(...) {out.batch.status="resource_limit";out.batch.detail="feature count overflow";return out;}
  out.features=m;
  // Conservative bound covers Feature shells, expression nodes/metadata, all cached prediction rows,
  // pair records, feature means/norms, QR/beam scratch and retained model copies.
  try {
    const auto featureStorage=mulSize(mulSize(m,n*sizeof(double)),randomize?2:1);
    const auto featureDescriptors=mulSize(m,2048);
    const auto pairStorage=mulSize(mulSize(m,m),sizeof(std::size_t)*4);
    const auto beamStorage=mulSize(n,slots*256);
    // fitBeamState's worst legal three-term placement has <=6^3 coefficient
    // placements and three intercept orientations, plus one live model set.
    const auto nodeBytes=mulSize(p.limits().maxNodes,sizeof(ExpressionNode));
    const auto fitScratch=mulSize(mulSize(4,648),nodeBytes);
    const auto retainedModels=mulSize(m,nodeBytes);
    out.estimatedBytes=addSize(addSize(featureStorage,featureDescriptors),
       addSize(addSize(pairStorage,beamStorage),addSize(fitScratch,retainedModels)));
  }
  catch(...) {out.batch.status="resource_limit";out.batch.detail="workspace arithmetic overflow";return out;}
  const auto pairs=mulSat(m,m?m-1:0)/2;
  out.estimateWork=0;
  out.estimateWork=addSat(out.estimateWork,mulSat(m,n)); // feature prediction rows
  if(randomize)out.estimateWork=addSat(out.estimateWork,mulSat(m,n)); // random feature-copy work
  out.estimateWork=addSat(out.estimateWork,mulSat(pairs,n)); // pair scans
  out.estimateWork=addSat(out.estimateWork,mulSat(mulSat(2,m),n)); // means/norms
  out.estimateWork=addSat(out.estimateWork,mulSat(mulSat(mulSat(3,slots),m),n)); // bounded beam expansion
  out.estimateWork=addSat(out.estimateWork,mulSat(mulSat(m+2*slots,680),n)); // fit/materialize/evaluate upper bound
  const auto& limits=p.limits();
  if(m>100000 || m>320 || p.limits().maxNodes<3 || p.limits().maxDepth<2 || out.estimatedBytes>64*1024*1024 || out.estimateWork>100'000'000 || out.estimateWork>allowance) {
    out.batch.status="resource_limit";out.batch.workUnits=std::min<std::uint64_t>(out.estimateWork,allowance);
    out.batch.detail="compact global preflight: count/workspace/work cap";return out;
  }
  if(std::find(g.operators.begin(),g.operators.end(),ExpressionKind::Multiply)==g.operators.end()) {
    out.batch.status="unsupported_grammar";return out;
  }
  const auto featureStart=std::clock();auto features=quadraticFeatures(p);out.featureCpu=double(std::clock()-featureStart)/CLOCKS_PER_SEC; std::vector<std::size_t> pool(features.size());std::iota(pool.begin(),pool.end(),0);
  if(randomize){std::mt19937_64 rng(seed);std::vector<Feature> sampled;sampled.reserve(features.size());
    std::uniform_int_distribution<std::size_t> pick(0,features.size()-1);
    for(std::size_t i=0;i<features.size();++i) sampled.push_back(features[pick(rng)]);
    features=std::move(sampled);
  }
  std::uint64_t actual=mulSat(m,n);if(randomize)actual=addSat(actual,mulSat(m,n));const auto beamStart=std::clock();auto models=constructBeamModels(features,p,actual,4,pool);out.beamCpu=double(std::clock()-beamStart)/CLOCKS_PER_SEC;
  out.batch.workUnits=actual;
  if(actual>out.estimateWork || actual>100'000'000 || actual>allowance) {out.batch.status="resource_limit";out.batch.detail="work bound violated (internal estimate bug)";return out;}
  for(auto&m0:models)if(expressionAllowedBy(m0.expression,g,p.limits())){
    out.batch.expressions.push_back(std::move(m0.expression)); if(out.batch.expressions.size()>=slots)break;}
  out.batch.status=out.batch.expressions.empty()?"no_valid_candidate":"success";return out;
}
std::string hashText(const std::string&s){std::uint64_t h=1469598103934665603ULL;for(unsigned char c:s){h^=c;h*=1099511628211ULL;}std::ostringstream o;o<<std::hex<<h;return o.str();}
}

int main(int argc,char**argv){
  if(argc==4&&std::string(argv[1])=="negative"){
    const auto wi=std::stoull(argv[2]);const auto seed=std::stoull(argv[3]);if(wi>=std::size(specs))return 2;
    const auto& spec=specs[wi];const auto law=makeLaw(wi,seed);std::string wrong;
    if(law.name=="lograd2")wrong="log(x0+1)+0.4*x1";
    else if(law.name=="nested3")wrong="sin(x0*x1)+0.25*cos(x0+x2)";
    else if(law.name=="exp_product3")wrong="0.55*(1+x0*x1)+0.35*sin(x2)";
    else if(law.name=="rational3")wrong="0.6*x0+0.2*x2";
    else if(law.name=="trig3")wrong="1.1*x0*x1+0.3*cos(x2)";
    else if(law.name=="feynman5")wrong="x0*x1";
    else if(law.name=="outclass3")wrong="0.4*x0+x0*x1-0.2*x2";
    else wrong="x0";
    const auto target=parseExpression(law.targetText,spec.dimensions,{},ExpressionLimits{1023,64,2});
    const auto candidate=parseExpression(wrong,spec.dimensions,{},ExpressionLimits{1023,64,2});
    auto train=RegressionProblem::create(rowsFor(wi,spec.rows,seed,seed,0),{31,6,2});
    auto interp=RegressionProblem::create(rowsFor(wi,512,seed+100000,seed,1),{31,6,2});
    auto extra=RegressionProblem::create(rowsFor(wi,512,seed+200000,seed,2),{31,6,2});
    auto loss=[](const RegressionProblem&p,const Expression&e){auto v=p.measure(e).loss;return v.state()==FitnessState::Valid?v.score():INFINITY;};
    std::cout<<std::setprecision(17)<<"NEGATIVE\t"<<spec.name<<"\t"<<seed<<"\t"<<law.targetText<<"\t"<<wrong<<"\t"<<loss(*train,candidate)<<"\t"<<loss(*interp,candidate)<<"\t"<<loss(*extra,candidate)<<"\n";return 0;
  }
  if(argc==4&&std::string(argv[1])=="control"){
    const auto wi=std::stoull(argv[2]);const auto seed=std::stoull(argv[3]);if(wi>=std::size(specs))return 2;
    const auto& spec=specs[wi];const auto law=makeLaw(wi,seed);std::cout<<std::setprecision(17)<<"CONTROL\t"<<spec.name<<"\t"<<law.targetText;
    try{const auto reference=parseExpression(law.targetText,spec.dimensions,{},ExpressionLimits{31,6,2});auto p=RegressionProblem::create(rowsFor(wi,spec.rows,seed,seed,0),{31,6,2});
      auto initialLoss=p->measure(reference).loss;std::cout<<"\tvalid\t"<<(initialLoss.state()==FitnessState::Valid?initialLoss.score():INFINITY);
      for(double scale:{.45,.8,1.2}){auto start=reference;for(std::size_t i=0;i<start.nodes().size();++i)if(start.nodes()[i].kind()==ExpressionKind::Constant){const double v=start.nodes()[i].constantValue();start=start.withConstant(i,v*scale+(scale<1?.07:-.07));}
        auto objective=std::make_shared<TrainingObjective>(p,12000);ConstantFitConfig fc;fc.lower=-2;fc.upper=2;fc.initialStep=.2;fc.minimumStep=1e-10;fc.maxSweeps=128;fc.maxProposals=8192;fc.maxLossAttempts=12000;
        auto fit=fitConstants(start,*objective,fc);std::cout<<"\t"<<fit.startingLoss.score()<<"\t"<<fit.loss.score()<<"\t"<<fit.lossAttempts<<"\t"<<constantFitStopName(fit.stop);}
    }catch(const std::exception&e){std::cout<<"\tunrepresentable_or_invalid\t"<<e.what();}std::cout<<'\n';return 0;
  }
  if(argc<6){std::cerr<<"usage: compact_api_probe <workload-index> <arm A-E> <budget-sec> <dataset-seed> <search-seed> [train-mode 0..3] [trace 0|1]\n";return 2;}
  const std::size_t wi=std::stoull(argv[1]);const std::string arm=argv[2];const double budget=std::stod(argv[3]);const auto dataset=std::stoull(argv[4]), seed=std::stoull(argv[5]);const int mode=argc>6?std::stoi(argv[6]):0;const bool trace=argc>7&&std::stoi(argv[7])!=0;
  if(wi>=std::size(specs)||arm.size()!=1||arm[0]<'A'||arm[0]>'E')return 2;
#ifdef COMPACT_ALLOC_PROBE
  alloc_probe::live=alloc_probe::peak=alloc_probe::count=alloc_probe::total=0;
#endif
  const auto& spec=specs[wi];const auto law=makeLaw(wi,dataset);auto train=RegressionProblem::create(rowsFor(wi,spec.rows,dataset,dataset,mode),{31,6,2});auto test=RegressionProblem::create(rowsFor(wi,512,dataset+100000,dataset,1),{31,6,2});auto extra=RegressionProblem::create(rowsFor(wi,512,dataset+200000,dataset,2),{31,6,2});
  auto g=grammar();SymbolicRegressionConfig cfg;cfg.population=48;cfg.elites=2;cfg.grammar=g;cfg.fitting.emplace();cfg.fitting->lower=-2;cfg.fitting->upper=2;cfg.fitting->initialStep=.5;cfg.fitting->minimumStep=1e-8;cfg.fitting->maxSweeps=4;cfg.fitting->maxProposals=64;cfg.fitting->maxLossAttempts=64;
  cfg.initialExpressionSlots=(arm=="A"?0:2);cfg.maximumInitializerWorkUnits=100'000'000;
  InitialExpressionProvider provider;std::string initStatus="disabled";std::size_t initCount=0,initEstimatedBytes=0,initFeatures=0;std::uint64_t initWork=0,initEstimatedWork=0;std::string initDetail;double initCpu=0;std::size_t initAllocPeak=0;double initFeatureCpu=0,initBeamCpu=0;std::vector<std::string> raw;
  const auto initSeed=seed^0x9e3779b97f4a7c15ULL;
  if(arm=="B") {ConstructiveInitializerConfig cc;cc.seed=initSeed;auto released=constructiveInitialExpressionProvider(g,cc);
    provider=[&,released](const RegressionProblem&p,std::size_t slots,std::uint64_t allowance){const auto t=std::clock();
#ifdef COMPACT_ALLOC_PROBE
    const auto allocBase=alloc_probe::begin();
#endif
    auto b=released(p,slots,allowance);
#ifdef COMPACT_ALLOC_PROBE
    initAllocPeak=alloc_probe::end(allocBase);
#endif
    initCpu=double(std::clock()-t)/CLOCKS_PER_SEC;initStatus=b.status;initCount=b.expressions.size();initWork=b.workUnits;initDetail=b.detail;for(const auto&e:b.expressions)raw.push_back(e.toString());return b;};}
  if(arm=="C"||arm=="E") provider=[&](const RegressionProblem&p,std::size_t slots,std::uint64_t allowance){
    const auto t=std::clock();
#ifdef COMPACT_ALLOC_PROBE
    const auto allocBase=alloc_probe::begin();
#endif
    auto b=compactBuild(p,g,slots,allowance,initSeed,arm=="E");
#ifdef COMPACT_ALLOC_PROBE
    initAllocPeak=alloc_probe::end(allocBase);
#endif
    initCpu=double(std::clock()-t)/CLOCKS_PER_SEC;initStatus=b.batch.status;initCount=b.batch.expressions.size();initWork=b.batch.workUnits;initEstimatedWork=b.estimateWork;initDetail=b.batch.detail;initFeatures=b.features;initEstimatedBytes=b.estimatedBytes;initFeatureCpu=b.featureCpu;initBeamCpu=b.beamCpu;for(const auto&e:b.batch.expressions)raw.push_back(e.toString());return b.batch;};
  if(arm=="D") {ConstructiveInitializerConfig cc;cc.seed=initSeed;auto released=constructiveInitialExpressionProvider(g,cc);
    provider=[&,released](const RegressionProblem&p,std::size_t slots,std::uint64_t allowance){const auto t=std::clock();
#ifdef COMPACT_ALLOC_PROBE
    const auto allocBase=alloc_probe::begin();
#endif
    auto rb=released(p,1,allowance/2);auto cb=compactBuild(p,g,1,allowance-allowance/2,initSeed,false);
#ifdef COMPACT_ALLOC_PROBE
    initAllocPeak=alloc_probe::end(allocBase);
#endif
    InitialExpressionBatch b;
      b.workUnits=addSat(rb.workUnits,cb.batch.workUnits);b.status=(rb.expressions.empty()&&cb.batch.expressions.empty())?(rb.status=="success"?cb.batch.status:rb.status):"success";
      if(!rb.expressions.empty())b.expressions.push_back(rb.expressions.front());if(!cb.batch.expressions.empty())b.expressions.push_back(cb.batch.expressions.front());
      initStatus="released="+rb.status+";compact="+cb.batch.status;initDetail=rb.detail+";"+cb.batch.detail;initEstimatedWork=cb.estimateWork;initCount=b.expressions.size();initWork=b.workUnits;initEstimatedBytes=cb.estimatedBytes;initFeatures=cb.features;initFeatureCpu=cb.featureCpu;initBeamCpu=cb.beamCpu;initCpu=double(std::clock()-t)/CLOCKS_PER_SEC;for(const auto&e:b.expressions)raw.push_back(e.toString());return b;};}
  const auto lossCap=static_cast<std::uint64_t>(600000.0*budget/10.0);const auto reserve=std::min<std::uint64_t>(1200,lossCap/4);
  cfg.maxTrainingLossAttempts=std::max<std::uint64_t>(lossCap,cfg.population+reserve);cfg.maxEvaluations=std::max<std::uint64_t>(cfg.population,lossCap);cfg.maxGenerationAttempts=static_cast<std::uint32_t>(cfg.maxEvaluations/cfg.population+2);cfg.fitEveryGenerations=1;
  if(arm!="A"){SymbolicFinalRefinementConfig rf;rf.maxLossAttempts=reserve;rf.fitting.emplace();rf.fitting->lower=-2;rf.fitting->upper=2;rf.fitting->initialStep=.5;rf.fitting->minimumStep=1e-10;rf.fitting->maxSweeps=128;rf.fitting->maxProposals=8192;rf.fitting->maxLossAttempts=400;cfg.finalRefinement=rf;} else {SymbolicFinalRefinementConfig rf;rf.maxLossAttempts=reserve;rf.fitting.emplace();rf.fitting->lower=-2;rf.fitting->upper=2;rf.fitting->initialStep=.5;rf.fitting->minimumStep=1e-10;rf.fitting->maxSweeps=128;rf.fitting->maxProposals=8192;rf.fitting->maxLossAttempts=400;cfg.finalRefinement=rf;}
  auto objective=std::make_shared<TrainingObjective>(train,cfg.maxTrainingLossAttempts);std::set<std::string> all;std::vector<std::string> generation0;std::vector<std::tuple<std::uint32_t,double,std::string>> stageRows;double initialTrain=INFINITY,firstTrain=-1;std::string generationZeroBest;
  const auto cpu0=std::clock();const auto wall0=std::chrono::steady_clock::now();cfg.generationSnapshot=[&](const SymbolicRegressionSnapshot&s){if(trace)for(const auto&c:s.committedCandidates){all.insert(genetik_detail::expressionStructureKey(c.expression()));if(s.generation==0)generation0.push_back(c.expression().toString());stageRows.emplace_back(s.generation,c.fitnessState()==FitnessState::Valid?c.fitness():INFINITY,c.expression().toString());}
    if(s.generation==0){generationZeroBest=s.best.expression().toString();if(s.best.fitnessState()==FitnessState::Valid)initialTrain=s.best.fitness();}if(firstTrain<0&&s.best.fitnessState()==FitnessState::Valid&&s.best.fitness()<=1e-4)firstTrain=double(std::clock()-cpu0)/CLOCKS_PER_SEC;
    if(double(std::clock()-cpu0)/CLOCKS_PER_SEC>=std::max(.25,budget-.65)&&objective->work().lossAttempts<cfg.maxTrainingLossAttempts-reserve)objective->setPhaseMaximum(objective->work().lossAttempts);return false;};
  RandomContext rng(static_cast<std::uint32_t>(seed));auto result=symbolicRegression(train,cfg,rng,objective,provider);const double cpu=double(std::clock()-cpu0)/CLOCKS_PER_SEC;const double wall=std::chrono::duration<double>(std::chrono::steady_clock::now()-wall0).count();
  double held=INFINITY,extrap=INFINITY,finalTrain=INFINITY;std::string expr;std::size_t nodes=0,depth=0;if(result.best){expr=result.best->expression().toString();nodes=result.best->expression().nodeCount();depth=result.best->expression().depth();if(result.best->fitnessState()==FitnessState::Valid)finalTrain=result.best->fitness();auto a=test->measure(result.best->expression()).loss,b=extra->measure(result.best->expression()).loss;held=a.state()==FitnessState::Valid?a.score():INFINITY;extrap=b.state()==FitnessState::Valid?b.score():INFINITY;}
  std::ostringstream rstate;rstate<<rng.engine();std::ostringstream out;out<<std::setprecision(17)<<spec.name<<'\t'<<arm<<'\t'<<budget<<'\t'<<dataset<<'\t'<<seed<<'\t'<<cpu<<'\t'<<wall<<'\t'<<initCpu<<'\t'<<initStatus<<'\t'<<initFeatures<<'\t'<<initEstimatedBytes<<'\t'<<initWork<<'\t'<<initEstimatedWork<<'\t'<<initDetail<<'\t'<<initCount<<'\t'<<result.trainingWork.lossAttempts<<'\t'<<result.finalRefinementWork.lossAttempts<<'\t'<<result.candidateEvaluations<<'\t'<<result.publishedGenerations<<'\t'<<result.unpublishedLossAttempts<<'\t'<<all.size()<<'\t'<<initialTrain<<'\t'<<generationZeroBest<<'\t'<<finalTrain<<'\t'<<held<<'\t'<<extrap<<'\t'<<(finalTrain<=1e-4)<<'\t'<<(held<=1e-4)<<'\t'<<nodes<<'\t'<<depth<<'\t'<<firstTrain<<'\t'<<hashText(rstate.str())<<'\t'<<(result.bestGeneration?std::to_string(*result.bestGeneration):std::string("none"))<<'\t'<<searchStopName(result.stoppingReason)<<'\t'<<initFeatureCpu<<'\t'<<initBeamCpu<<'\t'<<initAllocPeak<<'\t'<<law.targetText<<'\t'<<expr;
#ifdef COMPACT_ALLOC_PROBE
  out<<"\talloc_live_peak="<<alloc_probe::peak.load()<<"\talloc_total="<<alloc_probe::total.load()<<"\talloc_count="<<alloc_probe::count.load();
#endif
  std::cout<<"RUN\t"<<out.str()<<'\n';for(std::size_t i=0;i<raw.size();++i)std::cout<<"RAW\t"<<spec.name<<'\t'<<arm<<'\t'<<dataset<<'\t'<<i<<'\t'<<raw[i]<<'\n';for(std::size_t i=0;i<generation0.size();++i)std::cout<<"GEN0\t"<<spec.name<<'\t'<<arm<<'\t'<<dataset<<'\t'<<i<<'\t'<<generation0[i]<<'\n';for(const auto&[gen,fit,text]:stageRows)std::cout<<"STAGE\t"<<spec.name<<'\t'<<arm<<'\t'<<dataset<<'\t'<<gen<<'\t'<<fit<<'\t'<<text<<'\n';
  return 0;
}
