#include "SymbolicRegression.hpp"
#include "profile_config.hpp"
#include <algorithm>
#include <array>
#include <bit>
#include <chrono>
#include <ctime>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <iterator>
#include <limits>
#include <iostream>
#include <map>
#include <random>
#include <cstring>
#include <set>
#include <sstream>
#include <string>
#include <unordered_set>
#include <time.h>

namespace {
double processClockResolution() {
    timespec ts{};
    if(clock_getres(CLOCK_PROCESS_CPUTIME_ID,&ts)!=0)throw std::runtime_error("CLOCK_PROCESS_CPUTIME_ID resolution unavailable");
    return static_cast<double>(ts.tv_sec)+static_cast<double>(ts.tv_nsec)/1e9;
}
std::string exactKey(const Expression& e) {
    std::ostringstream o; o<<"v"<<e.variableCount()<<';';
    for(const auto& n:e.nodes()) {
        o<<static_cast<unsigned>(n.kind())<<':';
        if(n.kind()==ExpressionKind::Variable)o<<'x'<<n.variableIndex();
        else if(n.kind()==ExpressionKind::Constant)o<<'c'<<std::hex<<std::bit_cast<std::uint64_t>(n.constantValue())<<std::dec;
        else if(expressionPowerMetadata(n.kind()))o<<'p'<<n.exponent();
        else if(isCustomScalarOperator(n.kind()))o<<'o'<<n.customOperator().id.size()<<':'<<n.customOperator().id;
        o<<';';
    }
    return o.str();
}
std::string structureKey(const Expression& e) {
    // Each Constant node is a separate tunable parameter in this expression
    // representation; there are no shared-parameter references. The study
    // fits every constant, so ordinal placeholders preserve parameter ties.
    std::ostringstream o; o<<"v"<<e.variableCount()<<';'; std::size_t p=0;
    for(const auto& n:e.nodes()) {
        o<<static_cast<unsigned>(n.kind())<<':';
        if(n.kind()==ExpressionKind::Variable)o<<'x'<<n.variableIndex();
        else if(n.kind()==ExpressionKind::Constant)o<<'p'<<p++;
        else if(expressionPowerMetadata(n.kind()))o<<'p'<<n.exponent();
        else if(isCustomScalarOperator(n.kind()))o<<'o'<<n.customOperator().id.size()<<':'<<n.customOperator().id;
        o<<';';
    }
    return o.str();
}
struct Observer {
    bool detailed=false;
    bool trackCounts=false;
    std::set<std::string> seenA,seenB, generationB;
    std::map<std::string,std::size_t> committedB;
    std::string activeClass="unclassified";
    std::uint64_t currentGeneration=UINT64_MAX;
    double admissionInstrumentation=0,currentInstrumentationAtAdmission=0;
    double activeInstrumentationCPU=0;
    bool activeCompleted=false;
    std::map<std::string,double> candidateCPU, lossCPU, fitCPU, jacobianCPU, prepCPU;
    std::map<std::string,double> candidateInclusiveCPU;
    std::map<std::string,std::uint64_t> counts;
    std::map<std::string,std::uint64_t> lossCallsByStage,lossRowsByStage;
    std::map<std::uint64_t,double> candidateCpuByGeneration,admissionCpuByGeneration;
    std::map<std::uint64_t,double> postInstrumentationByGeneration;
    std::map<std::uint64_t,double> candidateInclusiveByGeneration;
    std::map<std::uint64_t,std::set<std::string>> committedByGeneration;
    std::vector<std::array<std::string,3>> committedSequence;
    double instrumentationCPU=0;
    double activeLossCPU=0,activeFitCPU=0,activeJacobianCPU=0;
    std::vector<std::string> admissionA,admissionB,postA,postB;
    std::vector<std::string> classes;
    std::vector<std::array<std::uint64_t,2>> candidateFingerprints;
    std::vector<std::string> fitnessBits;
    std::string activeA,activeB;
    std::uint64_t digestA1=1469598103934665603ULL,digestA2=1099511628211ULL;
    std::uint64_t digestB1=1469598103934665603ULL,digestB2=1099511628211ULL;
    std::uint64_t digestCandidate1=1469598103934665603ULL,digestCandidate2=1099511628211ULL;
    std::uint64_t digestCommit1=1469598103934665603ULL,digestCommit2=1099511628211ULL;
    std::size_t trainingRows=128;
    static void update(std::uint64_t& a,std::uint64_t& b,const std::string& value){for(unsigned char c:value){a=(a^c)*1099511628211ULL;b=(b^(c+0x9d))*0x100000001b3ULL;}a=(a^0xff)*1099511628211ULL;b=(b^0x7f)*0x100000001b3ULL;}
    void admit(const Expression& e,std::uint64_t generation) {
        const auto start=trackCounts?genetik_detail::processCpuSeconds():0.0;
        if(currentGeneration!=generation){generationB.clear();currentGeneration=generation;}
        const auto a=exactKey(e), b=structureKey(e);
        activeA=a;activeB=b;
        activeClass=!seenB.count(b)?"first_seen_B":(!seenA.count(a)?"known_B_new_A":"exact_A_duplicate");
        seenA.insert(a);seenB.insert(b);
        if(generationB.insert(b).second)counts["generation_unique_B"]++;
        counts["admitted"]++; ++counts[activeClass];
        counts[std::string(generation==0?"initialization/":"evolution/")+activeClass]++;
        update(digestA1,digestA2,a);update(digestB1,digestB2,b);
        if(trackCounts){admissionA.push_back(a);admissionB.push_back(b);classes.push_back(activeClass);}
        activeLossCPU=activeFitCPU=activeJacobianCPU=0;
        activeCompleted=false;
        activeInstrumentationCPU=0;
        if(trackCounts){const double seconds=genetik_detail::processCpuSeconds()-start;instrumentationCPU+=seconds;activeInstrumentationCPU+=seconds;admissionInstrumentation+=seconds;admissionCpuByGeneration[generation]+=seconds;}
        currentInstrumentationAtAdmission=instrumentationCPU;
    }
    void loss(TrainingLossKind kind,double cpu) {
        const auto start=trackCounts?genetik_detail::processCpuSeconds():0.0;
        const char* stage=kind==TrainingLossKind::Ordinary?"ordinary":kind==TrainingLossKind::FittingBaseline?"fit_baseline":"fit_probe";
        lossCPU[activeClass+"/"+stage]+=cpu; counts[std::string("loss_")+stage]++;
        lossCallsByStage[stage]++;
        activeLossCPU+=cpu;
        if(trackCounts){const double seconds=genetik_detail::processCpuSeconds()-start;instrumentationCPU+=seconds;activeInstrumentationCPU+=seconds;}
    }
    void lossRows(TrainingLossKind kind,std::uint64_t rows){const auto start=trackCounts?genetik_detail::processCpuSeconds():0.0;const char* stage=kind==TrainingLossKind::Ordinary?"ordinary":kind==TrainingLossKind::FittingBaseline?"fit_baseline":"fit_probe";lossRowsByStage[stage]+=rows;if(trackCounts){const double seconds=genetik_detail::processCpuSeconds()-start;instrumentationCPU+=seconds;activeInstrumentationCPU+=seconds;}}
    void fitting(double cpu){const auto start=trackCounts?genetik_detail::processCpuSeconds():0.0;fitCPU[activeClass]+=cpu;activeFitCPU+=cpu;if(trackCounts){const double seconds=genetik_detail::processCpuSeconds()-start;instrumentationCPU+=seconds;activeInstrumentationCPU+=seconds;}}
    void jacobian(double cpu){const auto start=trackCounts?genetik_detail::processCpuSeconds():0.0;jacobianCPU[activeClass]+=cpu;activeJacobianCPU+=cpu;if(trackCounts){const double seconds=genetik_detail::processCpuSeconds()-start;instrumentationCPU+=seconds;activeInstrumentationCPU+=seconds;}}
    void fitted(const Expression& before,const Expression& after,Fitness fitness,std::uint64_t) {
        const auto start=trackCounts?genetik_detail::processCpuSeconds():0.0;const auto a=exactKey(after),b=structureKey(after);
        activeCompleted=true;
        if(trackCounts){postA.push_back(a);postB.push_back(b);}
        std::string fingerprint=activeA+"|"+activeB+"|"+a+"|"+b+"|"+std::to_string(static_cast<unsigned>(fitness.state()));
        if(fitness.state()==FitnessState::Valid){fingerprint.push_back('|');std::ostringstream scoreBits;scoreBits<<std::hex<<std::bit_cast<std::uint64_t>(fitness.score());fingerprint+=scoreBits.str();}
        std::uint64_t h1=1469598103934665603ULL,h2=1099511628211ULL;update(h1,h2,fingerprint);
        std::ostringstream fingerprintHash;fingerprintHash<<std::hex<<h1<<':'<<h2;
        update(digestCandidate1,digestCandidate2,fingerprintHash.str());
        if(trackCounts)candidateFingerprints.push_back({h1,h2});
        if(trackCounts){std::ostringstream bits;if(fitness.state()==FitnessState::Valid)bits<<std::hex<<std::bit_cast<std::uint64_t>(fitness.score());else bits<<"invalid";fitnessBits.push_back(bits.str());}
        if(fitness.state()==FitnessState::Valid)counts["valid"]++; else counts["invalid"]++;
        if(exactKey(before)!=a)counts["fit_identity_changed"]++;
        if(trackCounts){const double seconds=genetik_detail::processCpuSeconds()-start;instrumentationCPU+=seconds;activeInstrumentationCPU+=seconds;}
    }
    void candidate(double cpu) {
        const auto observerStart=trackCounts?genetik_detail::processCpuSeconds():0.0;
        const double attributable=std::max(0.0,cpu-activeInstrumentationCPU);
        candidateInclusiveCPU[activeClass]+=cpu;
        candidateInclusiveByGeneration[currentGeneration]+=cpu;
        candidateCPU[activeClass]+=attributable;
        candidateCpuByGeneration[currentGeneration]+=attributable;
        prepCPU[activeClass]+=std::max(0.0,attributable-activeLossCPU-activeFitCPU-activeJacobianCPU);
        if(trackCounts&&!activeCompleted){
            counts["aborted"]++;postA.emplace_back();postB.emplace_back();fitnessBits.emplace_back("aborted");
            const std::string fingerprint=activeA+"|"+activeB+"|aborted";
            std::uint64_t h1=1469598103934665603ULL,h2=1099511628211ULL;update(h1,h2,fingerprint);
            std::ostringstream hs;hs<<std::hex<<h1<<':'<<h2;update(digestCandidate1,digestCandidate2,hs.str());
            candidateFingerprints.push_back({h1,h2});
        }
        if(trackCounts){const double seconds=genetik_detail::processCpuSeconds()-observerStart;instrumentationCPU+=seconds;}
        activeLossCPU=activeFitCPU=activeJacobianCPU=0;
    }
    void snapshot(const SymbolicRegressionSnapshot& s){std::string prefix=std::to_string(s.generation)+":";for(const auto& c:s.committedCandidates){const auto a=exactKey(c.expression()),b=structureKey(c.expression());committedB[b]++;committedByGeneration[s.generation].insert(b);update(digestCommit1,digestCommit2,prefix+b);if(trackCounts)committedSequence.push_back({std::to_string(s.generation),a,b});}}
};
void printMap(const auto& m) { std::cout<<'{'; bool first=true; for(const auto& [k,v]:m){if(!first)std::cout<<',';first=false;std::cout<<'"'<<k<<"\":"<<std::setprecision(12)<<v;}std::cout<<'}'; }
}
int main(int argc,char** argv) {
    if(argc!=4){std::cerr<<"usage: profile SEED MODE GENERATIONS\n";return 2;}
    const auto processCpuReadStart=genetik_detail::processCpuClockReadCount();const double processCpuStart=genetik_detail::processCpuSeconds();const auto processWallStart=std::chrono::steady_clock::now();
    const double processClockTick=processClockResolution();
    const auto seed=static_cast<std::uint64_t>(std::stoull(argv[1]));
    const std::string mode=argv[2]; const auto generations=static_cast<std::uint32_t>(std::stoul(argv[3]));
    if(mode!="full"&&mode!="count"&&mode!="off")return 2;
    constexpr std::size_t rows=128, dimensions=3;
    char magic[8]{};std::uint32_t nr=0,nd=0;
    std::cin.read(magic,8);std::cin.read(reinterpret_cast<char*>(&nr),sizeof nr);std::cin.read(reinterpret_cast<char*>(&nd),sizeof nd);
    if(!std::cin||std::memcmp(magic,"GTHRUP1",7)!=0||nr!=rows||nd!=dimensions){std::cerr<<"invalid pinned synthetic input\n";return 3;}
    std::vector<RegressionRow> training;training.reserve(rows);
    for(std::size_t i=0;i<rows;++i){std::vector<double>x(dimensions);for(auto&v:x)std::cin.read(reinterpret_cast<char*>(&v),sizeof v);double y=0;std::cin.read(reinterpret_cast<char*>(&y),sizeof y);if(!std::cin)return 3;training.push_back({std::move(x),y});}
    Observer observer;observer.detailed=mode=="full";observer.trackCounts=mode!="off";
    std::shared_ptr<RefinementDiagnostics> diagnostics;
    if(mode!="off") {
        diagnostics=std::make_shared<RefinementDiagnostics>(4096);
        diagnostics->timingEnabled=mode=="full";
        diagnostics->expressionTrackingEnabled=false;
        diagnostics->candidateAdmission=[&](const Expression&e,std::uint64_t g){const auto before=observer.admissionInstrumentation;observer.admit(e,g);diagnostics->admissionInstrumentationCpuSeconds+=observer.admissionInstrumentation-before;};
        diagnostics->candidateFitted=[&](const Expression&a,const Expression&b,Fitness f,std::uint64_t g){observer.fitted(a,b,f,g);};
        if(mode=="full") {
            diagnostics->lossCpu=[&](TrainingLossKind k,double t){observer.loss(k,t);};
            diagnostics->lossRows=[&](TrainingLossKind k,std::uint64_t rows){observer.lossRows(k,rows);};
            diagnostics->candidateCpu=[&](double t){const auto start=genetik_detail::processCpuSeconds();observer.candidate(t);const double seconds=genetik_detail::processCpuSeconds()-start;diagnostics->candidatePostInstrumentationCpuSeconds+=seconds;observer.postInstrumentationByGeneration[observer.currentGeneration]+=seconds;};
            diagnostics->fittingArithmeticCpu=[&](double t){observer.fitting(t);};
            diagnostics->jacobianCpu=[&](double t){observer.jacobian(t);};
        }
    }
    throughput_profile::ConfigurationOverrides overrides;
    overrides.generations=generations;
    auto configured=throughput_profile::makeConfiguration(training,overrides,diagnostics);
    if(mode!="off")configured.search.generationSnapshot=[&](const SymbolicRegressionSnapshot& s){observer.snapshot(s);return false;};
    if(configured.objective->work()!=TrainingWork{})throw std::logic_error("configuration validation consumed training work");
    RandomContext random(seed,ExecutionConfig{1});const auto result=symbolicRegression(configured.problem,configured.search,random,configured.objective);const double cpu=genetik_detail::processCpuSeconds()-processCpuStart;const std::uint64_t timerReadCount=genetik_detail::processCpuClockReadCount()-processCpuReadStart;const double elapsed=std::chrono::duration<double>(std::chrono::steady_clock::now()-processWallStart).count();
    std::map<std::string,std::set<std::string>> convergence;for(std::size_t i=0;i<std::min(observer.admissionA.size(),observer.postA.size());++i)if(!observer.postA[i].empty())convergence[observer.postA[i]].insert(observer.admissionA[i]);std::uint64_t converged=0;for(const auto& [post,pre]:convergence)if(pre.size()>1)++converged;
    std::uint64_t survive=0,turnover=0;for(auto it=observer.committedByGeneration.begin();it!=observer.committedByGeneration.end();++it){auto next=std::next(it);if(next==observer.committedByGeneration.end())break;for(const auto&b:it->second)if(next->second.count(b))++survive;for(const auto&b:next->second)if(!it->second.count(b))++turnover;}
    std::ostringstream rngState;rngState<<random.engine();
    const double timerResolution=processClockTick;
    const double timerResolutionScale=static_cast<double>(timerReadCount)*timerResolution;
    auto printStrings=[](const char* name,const std::vector<std::string>& values){std::cout<<",\""<<name<<"\":[";for(std::size_t i=0;i<values.size();++i){if(i)std::cout<<',';std::cout<<'\"'<<values[i]<<'\"';}std::cout<<']';};
    auto printFingerprints=[&]{std::cout<<",\"candidate_fingerprints\":[";for(std::size_t i=0;i<observer.candidateFingerprints.size();++i){if(i)std::cout<<',';std::cout<<'\"'<<std::hex<<observer.candidateFingerprints[i][0]<<':'<<observer.candidateFingerprints[i][1]<<std::dec<<'\"';}std::cout<<']';};
    auto printCommitted=[&]{std::cout<<",\"committed_sequence\":[";for(std::size_t i=0;i<observer.committedSequence.size();++i){if(i)std::cout<<',';const auto& x=observer.committedSequence[i];std::cout<<'['<<x[0]<<",\""<<x[1]<<"\",\""<<x[2]<<"\"]";}std::cout<<']';};
    std::cout<<"{\"seed\":"<<seed<<",\"mode\":\""<<mode<<"\",\"process_cpu_seconds_pre_serialization\":"<<std::setprecision(12)<<cpu<<",\"process_cpu_clock_id\":\"CLOCK_PROCESS_CPUTIME_ID\",\"process_clock_resolution_seconds\":"<<processClockTick<<",\"timer_read_count\":"<<timerReadCount<<",\"timer_resolution_seconds\":"<<timerResolution<<",\"timer_resolution_scale_seconds\":"<<timerResolutionScale<<",\"process_elapsed_seconds_pre_serialization\":"<<elapsed<<",\"candidates\":"<<result.candidateEvaluations<<",\"populations\":"<<result.publishedGenerations+1<<",\"loss_calls\":"<<result.trainingWork.lossAttempts<<",\"ordinary_loss_calls\":"<<result.trainingWork.ordinaryLossAttempts<<",\"fit_baseline_calls\":"<<result.trainingWork.fittingBaselineAttempts<<",\"fit_probe_calls\":"<<result.trainingWork.fittingProbeAttempts<<",\"loss_rows\":"<<result.trainingWork.rowAttempts<<",\"generation_outcomes\":"<<result.publishedGenerations<<",\"rng\":\""<<rngState.str()<<"\",\"stop\":\""<<searchStopName(result.stoppingReason)<<"\",\"best_A\":\""<<(result.best?exactKey(result.best->expression()):std::string{})<<"\",\"best_B\":\""<<(result.best?structureKey(result.best->expression()):std::string{})<<"\",\"best_fitness_state\":"<<(result.best?static_cast<unsigned>(result.best->fitnessState()):99)<<",\"best_fitness_bits\":\"";if(result.best&&result.best->fitnessState()==FitnessState::Valid)std::cout<<std::hex<<std::bit_cast<std::uint64_t>(result.best->fitness())<<std::dec;std::cout<<"\",\"variation\":{\"mutation_proposals\":"<<result.variation.mutationProposals<<",\"crossover_proposals\":"<<result.variation.crossoverProposals<<",\"mutation_changed\":"<<result.variation.mutationChanges<<",\"crossover_changed\":"<<result.variation.crossoverChanges<<",\"unchanged_proposals\":"<<(result.variation.mutationProposals-result.variation.mutationChanges+result.variation.crossoverProposals-result.variation.crossoverChanges)<<"},\"lm\":{\"objective_evaluations\":"<<result.optimizerWork.objectiveEvaluations<<",\"jacobian_evaluations\":"<<result.optimizerWork.jacobianEvaluations<<",\"rows_processed\":"<<result.optimizerWork.rowsProcessed<<",\"accepted_steps\":"<<result.optimizerWork.acceptedSteps<<",\"rejected_steps\":"<<result.optimizerWork.rejectedSteps<<"},\"classes\":";printMap(observer.counts);std::cout<<",\"candidate_cpu\":";printMap(observer.candidateCPU);std::cout<<",\"candidate_inclusive_cpu\":";printMap(observer.candidateInclusiveCPU);std::cout<<",\"loss_cpu\":";printMap(observer.lossCPU);std::cout<<",\"fit_arithmetic_cpu\":";printMap(observer.fitCPU);std::cout<<",\"jacobian_cpu\":";printMap(observer.jacobianCPU);std::cout<<",\"loss_calls_by_stage\":";printMap(observer.lossCallsByStage);std::cout<<",\"loss_rows_by_stage\":";printMap(observer.lossRowsByStage);std::cout<<",\"prep_residual_cpu\":";printMap(observer.prepCPU);std::cout<<",\"candidate_cpu_by_generation\":";printMap(observer.candidateCpuByGeneration);std::cout<<",\"candidate_inclusive_cpu_by_generation\":";printMap(observer.candidateInclusiveByGeneration);std::cout<<",\"admission_cpu_by_generation\":";printMap(observer.admissionCpuByGeneration);std::cout<<",\"post_instrumentation_by_generation\":";printMap(observer.postInstrumentationByGeneration);std::cout<<",\"instrumentation_cpu_seconds\":"<<observer.instrumentationCPU<<",\"candidate_post_instrumentation_cpu_seconds\":"<<(diagnostics?diagnostics->candidatePostInstrumentationCpuSeconds:0.0)<<",\"first_seen_identity_cpu_seconds\":"<<observer.admissionInstrumentation<<",\"identity_sequence_digest\":\""<<std::hex<<observer.digestA1<<':'<<observer.digestA2<<':'<<observer.digestB1<<':'<<observer.digestB2<<std::dec<<"\",\"candidate_outcome_digest\":\""<<std::hex<<observer.digestCandidate1<<':'<<observer.digestCandidate2<<std::dec<<"\",\"committed_identity_digest\":\""<<std::hex<<observer.digestCommit1<<':'<<observer.digestCommit2<<std::dec<<"\",\"unique_evaluated_A\":"<<observer.seenA.size()<<",\"unique_evaluated_B\":"<<observer.seenB.size()<<",\"unique_committed_B\":"<<observer.committedB.size()<<",\"unique_committed_B_records\":";std::uint64_t committed=0;for(auto [k,v]:observer.committedB)committed+=v;std::cout<<committed<<",\"fit_converged_distinct_starts\":"<<converged<<",\"structural_survival_transitions\":"<<survive<<",\"structural_turnover_transitions\":"<<turnover<<",\"attempted_generations\":"<<result.attemptedGenerations<<",\"cpu_breakdown\":{";
    if(diagnostics)std::cout<<"\"evolution\":"<<diagnostics->evolutionCpuSeconds<<",\"variation_selection\":"<<diagnostics->variationSelectionCpuSeconds<<",\"publication\":"<<diagnostics->publicationCpuSeconds<<",\"initial_publication\":"<<diagnostics->initialPublicationCpuSeconds<<",\"snapshot_and_observer\":"<<diagnostics->snapshotCpuSeconds<<",\"candidate_including_post_identity_instrumentation\":"<<diagnostics->candidateCpuSeconds;
    std::cout<<"}";printFingerprints();if(observer.trackCounts)printStrings("fitness_bits",observer.fitnessBits);if(observer.trackCounts){printCommitted();printStrings("admission_A",observer.admissionA);printStrings("admission_B",observer.admissionB);printStrings("classes_ordered",observer.classes);printStrings("post_A",observer.postA);printStrings("post_B",observer.postB);}std::cout<<"}\n";
}
