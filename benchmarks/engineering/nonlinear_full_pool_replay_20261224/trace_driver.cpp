#ifndef GENETIK_ENABLE_BENCHMARK_TRACE
#error "compile this local diagnostic driver with GENETIK_ENABLE_BENCHMARK_TRACE"
#endif
#include <ConstructiveInitializer.hpp>
#include <ExpressionParsing.hpp>
#include <algorithm>
#include <chrono>
#include <cmath>
#include <ctime>
#include <iomanip>
#include <iostream>
#include <limits>
#include <map>
#include <random>
#include <sstream>
#include <string>
#include <vector>

namespace {
struct Spec { const char* name; std::size_t dims; };
const Spec specs[]={{"linear",2},{"polynomial3",3},{"rational",2},{"trig_interaction",2},
                    {"nested3",3},{"log_radical",2},{"exp_product3",3},{"feynman5",5}};
struct Law { double a,b,c,d,e; std::string text; };
Law makeLaw(std::size_t w,std::uint64_t seed){
  std::mt19937_64 g(seed^0x9e3779b97f4a7c15ULL);std::uniform_real_distribution<double> u(.3,.9);
  const double a=u(g),b=u(g),c=u(g),d=u(g),e=u(g);std::ostringstream s;s<<std::setprecision(17);
  switch(w){
    case 0:s<<a<<"*x0 + "<<b<<"*x1 + "<<c;break;
    case 1:s<<a<<"*x0*x0 + "<<b<<"*x0*x1 + "<<c<<"*x2 + "<<d;break;
    case 2:s<<a<<" + "<<b<<"*x0/(1 + "<<c<<"*x1*x1)";break;
    case 3:s<<a<<"*x0 + "<<b<<"*sin("<<c<<"*x0*x1) - "<<d<<"*x1";break;
    case 4:s<<a<<"*sin("<<b<<"*x0*x1 + "<<c<<"*x2) + "<<d<<"*cos(x0 + x2)";break;
    case 5:s<<a<<"*log(x0 + 1.1) + "<<b<<"*sqrt(x1 + 1.2) + "<<c;break;
    case 6:s<<a<<"*exp("<<b<<"*x0*x1) + "<<c<<"*sin("<<d<<"*x2)";break;
    default:s<<a<<"*x0*x1/sqrt("<<b<<" + x2*x2 + x3*x3 + x4*x4)";break;
  }
  return {a,b,c,d,e,s.str()};
}
double f(std::size_t w,const Law&p,const std::vector<double>&x){switch(w){
  case 0:return p.a*x[0]+p.b*x[1]+p.c;
  case 1:return p.a*x[0]*x[0]+p.b*x[0]*x[1]+p.c*x[2]+p.d;
  case 2:return p.a+p.b*x[0]/(1+p.c*x[1]*x[1]);
  case 3:return p.a*x[0]+p.b*std::sin(p.c*x[0]*x[1])-p.d*x[1];
  case 4:return p.a*std::sin(p.b*x[0]*x[1]+p.c*x[2])+p.d*std::cos(x[0]+x[2]);
  case 5:return p.a*std::log(x[0]+1.1)+p.b*std::sqrt(x[1]+1.2)+p.c;
  case 6:return p.a*std::exp(p.b*x[0]*x[1])+p.c*std::sin(p.d*x[2]);
  default:return p.a*x[0]*x[1]/std::sqrt(p.b+x[2]*x[2]+x[3]*x[3]+x[4]*x[4]);
}}
std::pair<double,double> bounds(std::size_t w,std::size_t j,bool extra){
  double lo=-.8,hi=.8;if(w==2&&j==1){lo=-.6;hi=.6;}if(w==5){lo=.15;hi=1.6;}if(w==7){lo=-.8;hi=.8;}
  if(extra){if(w==5){lo=.02;hi=2.5;}else {lo*=1.8;hi*=1.8;}}
  return {lo,hi};
}
std::vector<RegressionRow> rows(std::size_t w,const Law&p,std::size_t n,std::uint64_t seed,bool extra){
  std::mt19937_64 g(seed);std::vector<RegressionRow> out;out.reserve(n);const unsigned mode=seed%3;
  for(std::size_t i=0;i<n;++i){
    std::vector<double>x(specs[w].dims);bool outside=false;
    do {outside=false;for(std::size_t j=0;j<x.size();++j){auto[lo,hi]=bounds(w,j,extra);std::uniform_real_distribution<double>u(lo,hi);double z=u(g);if(mode==1)z=.5*(u(g)+u(g));else if(mode==2){std::normal_distribution<double>q((lo+hi)/2,(hi-lo)/5);z=std::clamp(q(g),lo,hi);}x[j]=z;if(extra){auto[trainLo,trainHi]=bounds(w,j,false);outside=outside||z<trainLo||z>trainHi;}}}while(extra&&!outside);
    out.push_back({x,f(w,p,x)});
  }return out;
}
double mse(const Expression&e,const std::vector<RegressionRow>&r){long double sum=0;for(auto&v:r){auto y=e.evaluate(v.inputs);if(!y.valid())return std::numeric_limits<double>::infinity();long double d=static_cast<long double>(y.value())-v.target;sum+=d*d;}return static_cast<double>(sum/r.size());}
double normRmse(double m,const std::vector<RegressionRow>&train){long double mean=0;for(auto&r:train)mean+=r.target;mean/=train.size();long double ss=0;for(auto&r:train){long double z=r.target-mean;ss+=z*z;}return ss>0?std::sqrt(m/(static_cast<double>(ss/train.size()))):std::numeric_limits<double>::infinity();}
std::string hashStr(const std::string&s){return s;}
struct Saved{std::string stage;std::size_t rank{},generation{};bool constructed{};Expression expression;double train{};};
void stageOut(const std::string&run,const Saved&s,const std::vector<RegressionRow>&interp,const std::vector<RegressionRow>&extra,const std::vector<RegressionRow>&identity,const std::vector<RegressionRow>&train){
  std::cout<<"STAGE\t"<<run<<'\t'<<s.stage<<'\t'<<s.rank<<'\t'<<s.generation<<'\t'<<s.constructed<<'\t'<<std::setprecision(17)<<s.train<<'\t'<<mse(s.expression,interp)<<'\t'<<mse(s.expression,extra)<<'\t'<<mse(s.expression,identity)<<'\t'<<normRmse(mse(s.expression,interp),train)<<'\t'<<s.expression.nodeCount()<<'\t'<<s.expression.depth()<<'\t'<<genetik_detail::expressionStructureKey(s.expression)<<'\t'<<s.expression.toString()<<'\n';
}
}
int main(int argc,char**argv){
 if(argc!=5&&argc!=6){std::cerr<<"usage: driver workload[0..7] arm[A..D] cpu_budget dataset_seed [trace]\n";return 2;}
 const std::size_t w=std::stoull(argv[1]);const std::string arm=argv[2];const double budget=std::stod(argv[3]);const std::uint64_t seed=std::stoull(argv[4]);if(w>=std::size(specs)||arm.size()!=1||arm[0]<'A'||arm[0]>'D')return 2;
 const bool tracing=argc==6&&std::string(argv[5])=="trace";const bool fixedWork=argc==6;const Law law=makeLaw(w,seed);const std::size_t n=w==7?256:128;
 // Keep assessment observations out of the search process until the search and
 // all training-only candidate selection have finished.
 auto trainRows=rows(w,law,n,seed+0x10000,false);
 ExpressionLimits limits{31,8,2};auto problem=RegressionProblem::create(trainRows,limits);
 const auto targetKey=genetik_detail::expressionStructureKey(parseExpression(law.text,specs[w].dims,{},limits));
 ExpressionGrammar grammar;grammar.operators={ExpressionKind::Add,ExpressionKind::Subtract,ExpressionKind::Multiply,ExpressionKind::Divide,ExpressionKind::Sin,ExpressionKind::Cos,ExpressionKind::Exp,ExpressionKind::Log,ExpressionKind::Sqrt};grammar.initialMaxDepth=5;
 ConstantFitConfig fit;fit.lower=-2;fit.upper=2;fit.initialStep=.5;fit.minimumStep=1e-8;fit.maxSweeps=4;fit.maxProposals=64;fit.maxLossAttempts=64;
 ConstructiveInitializerConfig cc;cc.seed=seed^0x719f4c27ULL;cc.maximumFeatureNodes=6;cc.maximumFeaturePool=320;cc.retainedProducts=96;cc.beamWidth=4;cc.maximumWorkUnits=100'000'000;cc.maximumFeatureBytes=64*1024*1024;cc.maximumPairCandidates=2'000'000;cc.maximumEnumeratedFeatures=100'000;
 std::vector<Saved> saved;std::string initStatus="disabled",initDetail;std::size_t initCount=0;std::uint64_t initWork=0;double initCpu=0;std::size_t constructedCount=0;
 if(arm=="D"){
   const auto start=std::clock();const auto wallStart=std::chrono::steady_clock::now();auto batch=constructiveInitialExpressionProvider(grammar,cc)(*problem,2,cc.maximumWorkUnits);initCpu=double(std::clock()-start)/CLOCKS_PER_SEC;initStatus=batch.status;initDetail=batch.detail;initCount=batch.expressions.size();initWork=batch.workUnits;constructedCount=initCount;
   auto objective=std::make_shared<TrainingObjective>(problem,10000);std::size_t k=0;
   for(auto&e:batch.expressions){saved.push_back({"raw_constructed",k,0,true,e,mse(e,trainRows)});auto fitResult=fitConstants(e,*objective,fit);saved.push_back({"constructed_initial_fit",k,0,true,fitResult.expression,fitResult.loss.score()});++k;}
   if(saved.empty()){const double cpu=double(std::clock()-start)/CLOCKS_PER_SEC;const double inf=std::numeric_limits<double>::infinity();std::cout<<"RUN\t"<<specs[w].name<<'\t'<<arm<<'\t'<<budget<<'\t'<<seed<<'\t'<<law.text<<'\t'<<targetKey<<'\t'<<initStatus<<'\t'<<initDetail<<"\t0\t"<<initWork<<'\t'<<initCpu<<'\t'<<cpu<<"\t0\t0\t0\t0\t0\t"<<inf<<'\t'<<inf<<'\t'<<inf<<'\t'<<inf<<'\t'<<inf<<"\t0\t0\tno_candidate\t\t\n";return 0;}
   auto best=saved.end();for(auto it=saved.begin();it!=saved.end();++it)if(it->stage=="constructed_initial_fit"&&(best==saved.end()||it->train<best->train||(it->train==best->train&&(it->expression.nodeCount()<best->expression.nodeCount()||(it->expression.nodeCount()==best->expression.nodeCount()&&it->expression.toString()<best->expression.toString())))))best=it;
   const Saved selected=*best;auto chosen=selected;chosen.stage="construction_selected";saved.push_back(std::move(chosen));
   const double cpu=double(std::clock()-start)/CLOCKS_PER_SEC,wall=std::chrono::duration<double>(std::chrono::steady_clock::now()-wallStart).count();
   auto interpRows=rows(w,law,256,seed+0x20000,false),extraRows=rows(w,law,256,seed+0x30000,true),identityRows=rows(w,law,256,seed+0x40000,true);
   if(w==3){std::ostringstream q;q<<std::setprecision(17)<<law.a<<"*x0 + "<<(law.b*law.c)<<"*x0*x1 - "<<law.d<<"*x1";auto e=parseExpression(q.str(),specs[w].dims,{},limits);saved.push_back({"negative_control_wrong_trig",0,0,false,e,mse(e,trainRows)});}
   for(auto&s:saved)stageOut(std::string(specs[w].name)+"-D-"+std::to_string(seed)+"-"+std::to_string(static_cast<int>(budget)),s,interpRows,extraRows,identityRows,trainRows);
   std::cout<<"RUN\t"<<specs[w].name<<'\t'<<arm<<'\t'<<budget<<'\t'<<seed<<'\t'<<law.text<<'\t'<<targetKey<<'\t'<<initStatus<<'\t'<<initDetail<<'\t'<<initCount<<'\t'<<initWork<<'\t'<<initCpu<<'\t'<<cpu<<'\t'<<wall<<"\t"<<objective->work().lossAttempts<<"\t0\t0\t0\t"<<std::setprecision(17)<<selected.train<<'\t'<<mse(selected.expression,interpRows)<<'\t'<<mse(selected.expression,extraRows)<<'\t'<<mse(selected.expression,identityRows)<<'\t'<<normRmse(mse(selected.expression,interpRows),trainRows)<<'\t'<<selected.expression.nodeCount()<<'\t'<<selected.expression.depth()<<"\tno_evolution\t"<<genetik_detail::expressionStructureKey(selected.expression)<<'\t'<<selected.expression.toString()<<'\n';return 0;
 }
 const bool construct=arm=="C";const bool refine=arm=="B"||arm=="C";SymbolicRegressionConfig cfg;cfg.population=48;cfg.elites=2;cfg.grammar=grammar;cfg.fitting=fit;cfg.maxTrainingLossAttempts=2'000'000;cfg.maxEvaluations=2'000'000;cfg.maxGenerationAttempts=fixedWork?20:100'000;cfg.fitEveryGenerations=1;cfg.initialExpressionSlots=construct?2:0;
 InitialExpressionProvider provider;if(construct){auto base=constructiveInitialExpressionProvider(grammar,cc);cfg.maximumInitializerWorkUnits=cc.maximumWorkUnits;provider=[base,&initCpu,&initStatus,&initDetail,&initCount,&initWork](const RegressionProblem&p,std::size_t slots,std::uint64_t allowance){const auto t=std::clock();auto batch=base(p,slots,allowance);initCpu=double(std::clock()-t)/CLOCKS_PER_SEC;initStatus=batch.status;initDetail=batch.detail;initCount=batch.expressions.size();initWork=batch.workUnits;return batch;};}
 if(refine){SymbolicFinalRefinementConfig rf;rf.maxLossAttempts=1200;rf.fitting=fit;rf.fitting->maxSweeps=128;rf.fitting->maxProposals=8192;rf.fitting->maxLossAttempts=400;cfg.finalRefinement=rf;}
 auto objective=std::make_shared<TrainingObjective>(problem,cfg.maxTrainingLossAttempts);std::vector<std::tuple<std::size_t,std::string,double>> snaps;std::map<std::uint64_t,std::vector<std::string>> committedMembers;std::vector<std::string> traceLines;std::size_t proposalSlot=0;
 const auto cpu0=std::clock();const auto wall0=std::chrono::steady_clock::now();cfg.generationSnapshot=[&](const SymbolicRegressionSnapshot&s){snaps.emplace_back(s.generation,s.best.expression().toString(),s.best.fitness());std::vector<std::string> members;for(std::size_t i=0;i<s.committedCandidates.size();++i){const auto&c=s.committedCandidates[i];members.push_back(c.text());if(tracing){std::ostringstream o;o<<"MEMBER\t"<<s.generation<<'\t'<<i<<'\t'<<static_cast<int>(c.fitnessState())<<'\t';if(c.fitnessState()==FitnessState::Valid)o<<std::setprecision(17)<<c.fitness();else o<<"invalid";o<<'\t'<<c.text();traceLines.push_back(o.str());}}committedMembers[s.generation]=std::move(members);const double used=double(std::clock()-cpu0)/CLOCKS_PER_SEC;if(!fixedWork&&used>=std::max(.25,budget-.8)&&objective->work().lossAttempts<cfg.maxTrainingLossAttempts-1200)objective->setPhaseMaximum(objective->work().lossAttempts);return false;};
 if(tracing){cfg.candidateTrace=[&](std::uint64_t generation,const ExpressionCandidate&child,const ExpressionCandidate&p1,const ExpressionCandidate&p2){const auto previous=generation?generation-1:0;const auto it=committedMembers.find(previous);std::vector<std::size_t>a,b;if(it!=committedMembers.end())for(std::size_t i=0;i<it->second.size();++i){if(it->second[i]==p1.text())a.push_back(i);if(it->second[i]==p2.text())b.push_back(i);}std::ostringstream o;o<<"PROPOSAL\t"<<generation<<'\t'<<proposalSlot++<<'\t'<<a.size()<<'\t';for(auto i:a)o<<i<<',';o<<'\t'<<b.size()<<'\t';for(auto i:b)o<<i<<',';o<<'\t'<<child.expression().nodeCount()<<'\t'<<child.expression().depth()<<'\t'<<child.text();traceLines.push_back(o.str());};cfg.generationTrace=[&](std::uint64_t generation,bool committed){traceLines.push_back(std::string("GENRESULT\t")+std::to_string(generation)+"\t"+(committed?"committed":"not_committed"));};}
 RandomContext rng(static_cast<std::uint32_t>(seed));auto result=symbolicRegression(problem,cfg,rng,objective,provider);const double cpu=double(std::clock()-cpu0)/CLOCKS_PER_SEC,wall=std::chrono::duration<double>(std::chrono::steady_clock::now()-wall0).count();initStatus=result.initializerStatus;initDetail=result.initializerDetail;initWork=result.initializerWorkUnits;constructedCount=initStatus!="disabled"&&initStatus!="resource_limit"?std::min<std::size_t>(cfg.initialExpressionSlots,result.rawInitialExpressions.size()):0;
 std::size_t rank=0;for(const auto&t:result.rawInitialExpressions){auto e=parseExpression(t,specs[w].dims,{},limits);const bool generated=construct&&rank<constructedCount;if(generated)saved.push_back({"raw_constructed",rank,0,true,e,mse(e,trainRows)});saved.push_back({"raw_initial",rank,0,generated,e,mse(e,trainRows)});if(tracing&&rank<48)traceLines.push_back("INITIAL\t"+std::to_string(rank)+"\t"+t);++rank;}
 rank=0;for(const auto&t:result.preparedInitialExpressions){auto e=parseExpression(t,specs[w].dims,{},limits);const auto fitScore=rank<result.preparedInitialFitness.size()&&result.preparedInitialFitness[rank].state()==FitnessState::Valid?result.preparedInitialFitness[rank].score():mse(e,trainRows);saved.push_back({"generation_zero_prepared",rank,0,construct&&rank<constructedCount,e,fitScore});++rank;}
 bool first=true;for(const auto&[generation,text,score]:snaps){auto e=parseExpression(text,specs[w].dims,{},limits);saved.push_back({generation==0?"generation_zero_best":"evolution_best",0,generation,false,e,score});first=false;}
 (void)first;if(result.best){const auto&e=result.best->expression();saved.push_back({"final_returned",0,static_cast<std::size_t>(result.bestGeneration.value_or(0)),false,e,result.best->fitness()});}
 if(w==3){std::ostringstream q;q<<std::setprecision(17)<<law.a<<"*x0 + "<<(law.b*law.c)<<"*x0*x1 - "<<law.d<<"*x1";auto e=parseExpression(q.str(),specs[w].dims,{},limits);saved.push_back({"negative_control_wrong_trig",0,0,false,e,mse(e,trainRows)});}
 auto interpRows=rows(w,law,256,seed+0x20000,false),extraRows=rows(w,law,256,seed+0x30000,true),identityRows=rows(w,law,256,seed+0x40000,true);
 const std::string run=std::string(specs[w].name)+"-"+arm+"-"+std::to_string(seed)+"-"+std::to_string(static_cast<int>(budget));for(auto&s:saved)stageOut(run,s,interpRows,extraRows,identityRows,trainRows);
 double train=result.best?result.best->fitness():std::numeric_limits<double>::infinity(),inter=result.best?mse(result.best->expression(),interpRows):train,ext=result.best?mse(result.best->expression(),extraRows):train,id=result.best?mse(result.best->expression(),identityRows):train;const std::size_t nodes=result.best?result.best->expression().nodeCount():0,depth=result.best?result.best->expression().depth():0;const std::string expr=result.best?result.best->expression().toString():"";
 std::cout<<"RUN\t"<<specs[w].name<<'\t'<<arm<<'\t'<<budget<<'\t'<<seed<<'\t'<<law.text<<'\t'<<targetKey<<'\t'<<initStatus<<'\t'<<initDetail<<'\t'<<initCount<<'\t'<<initWork<<'\t'<<initCpu<<'\t'<<cpu<<'\t'<<wall<<'\t'<<result.trainingWork.lossAttempts<<'\t'<<result.candidateEvaluations<<'\t'<<result.publishedGenerations<<'\t'<<result.finalRefinementWork.lossAttempts<<'\t'<<std::setprecision(17)<<train<<'\t'<<inter<<'\t'<<ext<<'\t'<<id<<'\t'<<normRmse(inter,trainRows)<<'\t'<<nodes<<'\t'<<depth<<'\t'<<searchStopName(result.stoppingReason)<<'\t'<<genetik_detail::expressionStructureKey(result.best->expression())<<'\t'<<expr<<'\n';
 if(fixedWork){std::ostringstream state;state<<rng.engine();std::cout<<"RNGSTATE\t"<<state.str()<<'\n';if(tracing)for(const auto&line:traceLines)std::cout<<line<<'\n';}
}
