#include <SymbolicRegression.hpp>
#include <ExpressionFormatting.hpp>

#include <sched.h>
#include <unistd.h>
#include <sys/resource.h>
#include <chrono>
#include <cmath>
#include <condition_variable>
#include <ctime>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <mutex>
#include <sstream>
#include <stdexcept>
#include <string>
#include <thread>

using Clock = std::chrono::steady_clock;

static std::string quote(const std::string& value) {
    std::ostringstream out; out << '"';
    for (unsigned char c : value) {
        if (c == '"' || c == '\\') out << '\\' << static_cast<char>(c);
        else if (c < 0x20) out << "\\u00" << std::hex << std::setw(2) << std::setfill('0') << int(c);
        else out << static_cast<char>(c);
    }
    out << '"'; return out.str();
}
static std::vector<RegressionRow> rowsFromCsv(const char* path) {
    std::ifstream in(path); if (!in) throw std::runtime_error("cannot open training data");
    std::string line; if (!std::getline(in,line)) throw std::runtime_error("bad CSV header");
    if (!line.empty() && line.back() == '\r') line.pop_back();
    if (line != "x0,y") throw std::runtime_error("bad CSV header");
    std::vector<RegressionRow> rows;
    while (std::getline(in,line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        std::istringstream s(line); std::string x,y,extra;
        if (!std::getline(s,x,',') || !std::getline(s,y,',') || std::getline(s,extra,',')) throw std::runtime_error("bad CSV row");
        rows.push_back({{std::stod(x)},std::stod(y)});
    }
    if (rows.empty()) throw std::runtime_error("empty training data"); return rows;
}
static std::string stopName(SearchStop s) { return searchStopName(s); }
static std::string candidateJson(const ExpressionCandidate& candidate) {
    std::ostringstream out; out << std::setprecision(17)
        << "{\"equation\":" << quote(formatExpression(candidate.expression(),ExpressionTextFormat::Canonical))
        << ",\"training_mse\":" << candidate.fitness()
        << ",\"nodes\":" << candidate.expression().nodeCount() << '}';
    return out.str();
}

int main(int argc,char** argv) {
    try {
        if (argc != 4) throw std::runtime_error("usage: search_adapter SEED TRAIN.csv STOP_SECONDS");
        cpu_set_t avail; CPU_ZERO(&avail);
        if (sched_getaffinity(0,sizeof(avail),&avail)!=0) throw std::runtime_error("cannot read affinity");
        int cpu=-1; for(int i=0;i<CPU_SETSIZE;++i) if(CPU_ISSET(i,&avail)){cpu=i;break;}
        if(cpu<0) throw std::runtime_error("empty affinity");
        cpu_set_t one; CPU_ZERO(&one); CPU_SET(cpu,&one);
        if(sched_setaffinity(0,sizeof(one),&one)!=0) throw std::runtime_error("cannot set one-core affinity");
        const auto launch=Clock::now(); const auto cpuStart=std::clock();
        ExecutionContext execution(ExecutionConfig{1});
        const auto stopSeconds=std::stoi(argv[3]);
        std::mutex mutex; std::condition_variable cv; bool finished=false;
        std::jthread timer([&]{std::unique_lock lock(mutex);if(!cv.wait_until(lock,launch+std::chrono::seconds(stopSeconds),[&]{return finished;})) execution.requestStop();});
        const auto seed=static_cast<std::uint32_t>(std::stoul(argv[1]));
        auto rows=rowsFromCsv(argv[2]);
        auto problem=RegressionProblem::create(rows,{31,8,8.0,1024});
        SymbolicRegressionConfig cfg;
        cfg.population=48; cfg.elites=2; cfg.maxGenerationAttempts=1000000;
        cfg.maxEvaluations=10000000; cfg.maxTrainingLossAttempts=1000000000;
        cfg.grammar.operators={ExpressionKind::Add,ExpressionKind::Subtract,ExpressionKind::Multiply,
                               ExpressionKind::Divide,ExpressionKind::Sin,ExpressionKind::Powi};
        cfg.grammar.exponents={2}; cfg.grammar.continuousProbability=1.0;
        cfg.grammar.continuousLower=-8; cfg.grammar.continuousUpper=8;
        cfg.grammar.initialMaxDepth=5; cfg.grammar.mutationMaxDepth=8;
        ConstantFitConfig fit; fit.method=ConstantFitMethod::LevenbergMarquardt;
        fit.lower=-8; fit.upper=8; fit.initialStep=1; fit.minimumStep=1e-6;
        fit.maxLossAttempts=64; fit.maxSweeps=16; fit.maxProposals=1024;
        fit.levenbergMarquardt.maxIterations=64; fit.levenbergMarquardt.maxObjectiveEvaluations=64;
        fit.levenbergMarquardt.maxJacobianEvaluations=64;
        fit.levenbergMarquardt.maxMathematicalOperations=1000000;
        fit.levenbergMarquardt.lossTolerance=1e-24; cfg.fitting=fit;
        cfg.selectionStrategy=SymbolicRegressionConfig::SelectionStrategy::Pareto;
        cfg.maximumParetoFrontier=cfg.population; cfg.maximumParetoObjectives=1;
        cfg.maximumParetoComparisons=1'000'000'000;
        cfg.maximumParetoEstimatedMemoryBytes=512*1024*1024;
        RandomContext random(seed,execution);
        const auto searchStart=Clock::now();
        auto result=symbolicRegression(problem,cfg,random);
        {std::lock_guard lock(mutex);finished=true;} cv.notify_one(); timer.join();
        const double elapsed=std::chrono::duration<double>(Clock::now()-launch).count();
        const double cpuUsed=double(std::clock()-cpuStart)/CLOCKS_PER_SEC;
        double targetRms=0; for(const auto& row:rows) targetRms += row.target*row.target;
        targetRms=std::sqrt(targetRms/rows.size());
        std::vector<ExpressionCandidate> set;
        if(result.best) set.push_back(*result.best);
        for(const auto& point:result.paretoFrontier)
            if(std::none_of(set.begin(),set.end(),[&](const auto& c){return c.text()==point.candidate.text();})) set.push_back(point.candidate);
        const auto complexity=[](const ExpressionCandidate& c){return c.expression().nodeCount();};
        const auto lossLess=[](const ExpressionCandidate& a,const ExpressionCandidate& b){
            if(a.fitness()!=b.fitness()) return a.fitness()<b.fitness(); return a.text()<b.text();};
        auto low=result.best;
        if(!low) for(const auto& c:set) if(!low||lossLess(c,*low)) low=c;
        std::cout<<std::setprecision(17)<<"{\"status\":\"completed\",\"seed\":"<<seed
          <<",\"stop\":"<<quote(stopName(result.stoppingReason))
          <<",\"candidate_evaluations\":"<<result.candidateEvaluations
          <<",\"training_loss_attempts\":"<<result.trainingWork.lossAttempts
          <<",\"fitting_loss_attempts\":"<<result.trainingWork.fittingLossAttempts
          <<",\"lm_objective_evaluations\":"<<result.optimizerWork.objectiveEvaluations
          <<",\"lm_jacobian_evaluations\":"<<result.optimizerWork.jacobianEvaluations
          <<",\"lm_math_operations\":"<<result.optimizerWork.mathematicalOperations
          <<",\"attempted_generations\":"<<result.attemptedGenerations
          <<",\"published_generations\":"<<result.publishedGenerations
          <<",\"process_cpu_seconds\":"<<cpuUsed
          <<",\"elapsed_seconds\":"<<elapsed
          <<",\"target_rms\":"<<targetRms
          <<",\"selector_candidate_count\":"<<set.size()
          <<",\"lowest_training_loss\":"<<(low?candidateJson(*low):"null")
          <<",\"simple_selection_rule\":"<<quote("training-only selection is performed from the same frozen candidate set by the assessor")
          <<",\"selector_candidates\":[";
        for(std::size_t i=0;i<set.size();++i){if(i)std::cout<<',';std::cout<<candidateJson(set[i]);}
        std::cout<<"],\"pareto_comparisons\":"<<result.paretoWork.dominanceComparisons
          <<",\"pareto_selection_comparisons\":"<<result.paretoWork.selectionComparisons
          <<",\"public_training_predictions\":[";
        if(low){for(std::size_t i=0;i<rows.size();++i){if(i)std::cout<<',';const auto p=low->expression().evaluate(rows[i].inputs);if(!p.valid())throw std::runtime_error("invalid winner training prediction");std::cout<<p.value();}}
        std::cout<<"]}\n";
        return low?0:4;
    } catch(const std::exception& e){std::cerr<<"adapter_error="<<e.what()<<'\n';return 2;}
}
