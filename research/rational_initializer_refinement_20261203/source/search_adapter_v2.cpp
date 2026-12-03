#include <RationalSymbolicRegression.hpp>
#include <ExpressionFormatting.hpp>
#include <charconv>
#include <cctype>
#include <ctime>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <string>

namespace {
std::string readAll() { return {std::istreambuf_iterator<char>(std::cin), {}}; }
std::string field(const std::string& json, const std::string& key) {
    const auto marker = "\"" + key + "\"";
    auto p = json.find(marker); if (p == std::string::npos) throw std::runtime_error("missing string field: " + key);
    p = json.find(':', p + marker.size()); if (p == std::string::npos) throw std::runtime_error("missing colon for field: " + key);
    ++p; while (p < json.size() && std::isspace(static_cast<unsigned char>(json[p]))) ++p;
    if (p == json.size() || json[p] != '\"') throw std::runtime_error("expected string field: " + key);
    ++p; const auto e = json.find('\"', p); if (e == std::string::npos) throw std::runtime_error("unterminated field: " + key);
    return json.substr(p, e-p);
}
std::uint64_t integer(const std::string& json, const std::string& key) {
    const auto marker = "\"" + key + "\""; auto p = json.find(marker);
    if (p == std::string::npos) throw std::runtime_error("missing integer field: " + key);
    p = json.find(':', p + marker.size()); if (p == std::string::npos) throw std::runtime_error("missing colon for field: " + key);
    ++p; while (p < json.size() && std::isspace(static_cast<unsigned char>(json[p]))) ++p;
    std::uint64_t v = 0; auto r = std::from_chars(json.data()+p, json.data()+json.size(), v);
    if (r.ec != std::errc{}) throw std::runtime_error("invalid integer field: " + key); return v;
}
std::string quote(const std::string& value) {
    std::string out = "\"";
    for (char c : value) { if (c == '\\' || c == '"') out.push_back('\\'); if (c == '\n') out += "\\n"; else if (c != '\r') out.push_back(c); }
    out.push_back('"'); return out;
}
std::vector<RegressionRow> rowsFromCsv(const std::string& path) {
    std::ifstream in(path); if (!in) throw std::runtime_error("cannot open training rows: " + path);
    std::string line; if (!std::getline(in,line) || line != "x0,y") throw std::runtime_error("unexpected CSV header");
    std::vector<RegressionRow> rows;
    while (std::getline(in,line)) { std::istringstream s(line); std::string x,y,extra;
        if (!std::getline(s,x,',') || !std::getline(s,y,',') || std::getline(s,extra,',')) throw std::runtime_error("malformed row");
        rows.push_back({{std::stod(x)},std::stod(y)});
    }
    if(rows.empty()) throw std::runtime_error("empty training data"); return rows;
}
double mse(const Expression& e, const std::vector<RegressionRow>& rows) {
    long double sum=0; for(const auto& r:rows){const auto y=e.evaluate(r.inputs);if(!y.valid())return INFINITY;const long double d=y.value()-r.target;sum+=d*d;}return static_cast<double>(sum/rows.size());
}
}
int main() {
    const auto processStart = std::clock();
    try {
        const auto input=readAll(); const auto mode=field(input,"mode");
        if(mode!="refine_off" && mode!="refine_on") throw std::runtime_error("mode must be refine_off or refine_on");
        const auto task=field(input,"task"); const auto seed=integer(input,"seed");
        const auto trainPath=field(input,"training_csv"); const auto rows=rowsFromCsv(trainPath);
        const auto limits=ExpressionLimits{127,8,8.0,1024};
        const auto problem=RegressionProblem::create(rows,limits);
        RationalConfig rational;
        rational.maximumNumeratorDegree=2; rational.maximumDenominatorDegree=2;
        rational.maximumParameters=7; rational.maximumAbsoluteCoefficient=8.0;
        rational.complexityWeight=0.0; rational.maximumArithmeticOperations=3800;
        rational.maximumLinearAlgebraOperations=3800; rational.refineWithLM=(mode=="refine_on");
        InitialExpressionBatch batch; double initCpu=0;
        auto provider=rationalInitialExpressionProvider(rational);
        InitialExpressionProvider observed=[&](const RegressionProblem& p,std::size_t slots,std::uint64_t work){
            const auto t=std::clock(); batch=provider(p,slots,work); initCpu=double(std::clock()-t)/CLOCKS_PER_SEC; return batch;
        };
        SymbolicRegressionConfig cfg; cfg.population=24; cfg.elites=2;
        cfg.maxGenerationAttempts=20; cfg.maxEvaluations=120; cfg.maxTrainingLossAttempts=3000;
        cfg.initialExpressionSlots=1; cfg.maximumInitializerWorkUnits=3800;
        cfg.grammar.operators={ExpressionKind::Add,ExpressionKind::Subtract,ExpressionKind::Multiply,
            ExpressionKind::Divide,ExpressionKind::Sin,ExpressionKind::Powi};
        cfg.grammar.exponents={2}; cfg.grammar.continuousProbability=1.0;
        cfg.grammar.continuousLower=-8.0; cfg.grammar.continuousUpper=8.0;
        cfg.grammar.initialMaxDepth=5; cfg.grammar.mutationMaxDepth=8;
        ConstantFitConfig fit; fit.method=ConstantFitMethod::LevenbergMarquardt;
        fit.lower=-8;fit.upper=8;fit.initialStep=1;fit.minimumStep=1e-6;
        fit.maxLossAttempts=64;fit.maxSweeps=16;fit.maxProposals=1024;fit.lossThreshold=1e-24;
        fit.levenbergMarquardt.maxIterations=64;fit.levenbergMarquardt.maxObjectiveEvaluations=64;
        fit.levenbergMarquardt.maxJacobianEvaluations=64;fit.levenbergMarquardt.maxMathematicalOperations=1'000'000;
        fit.levenbergMarquardt.maxWorkspaceBytes=64*1024*1024;fit.levenbergMarquardt.lossTolerance=1e-24;
        cfg.fitting=fit;
        ExecutionContext execution(ExecutionConfig{1}); RandomContext random(static_cast<std::uint32_t>(seed),execution);
        const auto searchStart=std::clock(); const auto result=symbolicRegression(problem,cfg,random,{},observed);
        const double searchCpu=double(std::clock()-searchStart)/CLOCKS_PER_SEC;
        const bool offered=!batch.expressions.empty();
        const auto offeredText=offered?formatExpression(batch.expressions.front(),ExpressionTextFormat::Canonical):std::string{};
        std::size_t preparedIndex=result.preparedInitialExpressions.size();
        for(std::size_t i=0;i<result.preparedInitialExpressions.size();++i) if(result.preparedInitialExpressions[i]==offeredText){preparedIndex=i;break;}
        const bool admitted=preparedIndex<result.preparedInitialFitness.size() && result.preparedInitialFitness[preparedIndex].state()==FitnessState::Valid;
        const double totalCpu=double(std::clock()-processStart)/CLOCKS_PER_SEC;
        std::cout<<std::setprecision(17)<<"{\"task\":"<<quote(task)<<",\"mode\":"<<quote(mode)<<",\"seed\":"<<seed
          <<",\"process_status\":\"completed\",\"initializer_status\":"<<quote(batch.status)
          <<",\"initializer_detail\":"<<quote(batch.detail)<<",\"initializer_work_units\":"<<batch.workUnits
          <<",\"initializer_cpu_seconds\":"<<initCpu<<",\"initializer_offered\":"<<(offered?"true":"false")
          <<",\"offered_equation\":"<<(offered?quote(offeredText):"null")<<",\"admitted\":"<<(admitted?"true":"false")
          <<",\"initializer_training_mse\":"; if(admitted) std::cout<<result.preparedInitialFitness[preparedIndex].score(); else std::cout<<"null";
        std::cout
          <<",\"winner_equation\":"<<(result.best?quote(formatExpression(result.best->expression(),ExpressionTextFormat::Canonical)):"null")
          <<",\"winner_training_mse\":"; if(result.best) std::cout<<result.best->fitness(); else std::cout<<"null";
        std::cout
          <<",\"search_improved_initializer\":"<<(!admitted||!result.best?"null":(result.best->fitness()<result.preparedInitialFitness[preparedIndex].score()?"true":"false"))
          <<",\"candidate_evaluations\":"<<result.candidateEvaluations<<",\"training_loss_attempts\":"<<result.trainingWork.lossAttempts
          <<",\"training_row_attempts\":"<<result.trainingWork.rowAttempts<<",\"fitting_loss_attempts\":"<<result.trainingWork.fittingLossAttempts
          <<",\"lm_objective_evaluations\":"<<result.optimizerWork.objectiveEvaluations<<",\"lm_jacobian_evaluations\":"<<result.optimizerWork.jacobianEvaluations
          <<",\"lm_mathematical_operations\":"<<result.optimizerWork.mathematicalOperations
          <<",\"search_stop\":"<<quote(searchStopName(result.stoppingReason))<<",\"search_cpu_seconds\":"<<searchCpu
          <<",\"total_cpu_seconds\":"<<totalCpu<<",\"admitted_training_mse_recomputed\":"<<(admitted?mse(batch.expressions.front(),rows):NAN)<<"}\n";
        return result.best?0:4;
    } catch(const std::exception& e){std::cerr<<"adapter_error="<<e.what()<<'\n';return 2;}
}
