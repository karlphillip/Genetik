#include <ConstantFitting.hpp>
#include <ExpressionFormatting.hpp>
#include <ExpressionParsing.hpp>
#include <iomanip>
#include <fstream>
#include <sstream>
#include <array>
#include <iostream>
#include <memory>
#include <string>
#include <vector>

static std::vector<RegressionRow> readRows(const char* path) {
    std::ifstream in(path); if (!in) throw std::runtime_error("cannot open training CSV");
    std::string line; if (!std::getline(in, line) || line != "x,y") throw std::runtime_error("bad CSV header");
    std::vector<RegressionRow> rows;
    while (std::getline(in, line)) { std::istringstream ss(line); std::string a,b,extra;
        if (!std::getline(ss,a,',') || !std::getline(ss,b,',') || std::getline(ss,extra,',')) throw std::runtime_error("bad CSV row");
        rows.push_back({{std::stod(a)}, std::stod(b)});
    }
    if (rows.empty()) throw std::runtime_error("empty training CSV"); return rows;
}
static const char* nativeStop(LMStop s) {
    switch (s) {
    case LMStop::GradientTolerance: return "gradient_tolerance";
    case LMStop::StepTolerance: return "step_tolerance";
    case LMStop::LossTolerance: return "loss_tolerance";
    case LMStop::IterationLimit: return "iteration_limit";
    case LMStop::EvaluationLimit: return "evaluation_limit";
    case LMStop::DerivativeLimit: return "derivative_limit";
    case LMStop::WorkspaceLimit: return "workspace_limit";
    case LMStop::SingularSystem: return "singular_system";
    case LMStop::InvalidStart: return "invalid_start";
    case LMStop::DampingLimit: return "damping_limit";
    case LMStop::Cancelled: return "cancelled";
    }
    return "unknown";
}
static std::string quote(std::string_view x) {
    std::string out="\""; for (char c : x) { if (c=='\\' || c=='\"') out.push_back('\\'); if (c=='\n') out += "\\n"; else if (c=='\r') out += "\\r"; else out.push_back(c); } out.push_back('\"'); return out;
}

int main(int argc, char** argv) {
    try {
        if (argc != 4) throw std::runtime_error("usage: fixed_topology_fit MODE TRAIN.csv EXPRESSION");
        const std::string mode = argv[1];
        if (mode != "ordinary_lm" && mode != "always_rank_aware_lm")
            throw std::runtime_error("unknown fit mode");
        const auto rows = readRows(argv[2]);
        const auto input = parseExpression(argv[3], 1, {}, ExpressionLimits{25, 8, 8.0});
        const auto problem = RegressionProblem::create(rows, ExpressionLimits{25, 8, 8.0});
        TrainingObjective objective(problem, 170);
        ConstantFitConfig cfg;
        cfg.method = ConstantFitMethod::LevenbergMarquardt;
        cfg.lower = -8.0;
        cfg.upper = 8.0;
        cfg.initialStep = 1.0;
        cfg.minimumStep = 1e-6;
        cfg.maxLossAttempts = 170;
        cfg.maxSweeps = 32;
        cfg.maxProposals = 2048;
        cfg.rankTolerance = 1e-10;
        cfg.rankAware = mode == "always_rank_aware_lm";
        cfg.rankAwareFallback = false;
        cfg.levenbergMarquardt.maxIterations = 64;
        cfg.levenbergMarquardt.maxObjectiveEvaluations = 64;
        cfg.levenbergMarquardt.maxJacobianEvaluations = 64;
        cfg.levenbergMarquardt.maxMathematicalOperations = 1000000;
        cfg.levenbergMarquardt.lossTolerance = 1e-24;

        std::vector<std::size_t> literalIndices;
        std::vector<double> startingLiterals;
        const auto nodes = input.nodes();
        for (std::size_t i = 0; i < nodes.size(); ++i) {
            if (nodes[i].kind() == ExpressionKind::Constant) {
                literalIndices.push_back(i);
                startingLiterals.push_back(nodes[i].constantValue());
            }
        }
        const auto fit = fitConstants(input, objective, cfg);
        const auto finalEquation = formatExpression(fit.expression, ExpressionTextFormat::Canonical);
        const auto work = objective.work();
        const auto supplemental = objective.supplementalWork();
        std::cout << std::setprecision(17)
                  << "{\"status\":\"completed\",\"mode\":" << quote(mode)
                  << ",\"input_equation\":" << quote(formatExpression(input, ExpressionTextFormat::Canonical))
                  << ",\"equation\":" << quote(finalEquation)
                  << "\",\"literal_indices\":[";
        for (std::size_t i = 0; i < literalIndices.size(); ++i) {
            if (i) std::cout << ',';
            std::cout << literalIndices[i];
        }
        std::cout << "],\"starting_literals\":[";
        for (std::size_t i = 0; i < startingLiterals.size(); ++i) {
            if (i) std::cout << ',';
            std::cout << startingLiterals[i];
        }
        std::cout << "],\"returned_literal_values\":[";
        bool first = true;
        for (auto index : literalIndices) {
            if (!first) std::cout << ',';
            first = false;
            std::cout << fit.expression.nodes()[index].constantValue();
        }
        std::cout << "],\"selected_literal_indices\":[";
        for (std::size_t i = 0; i < fit.selectedDirections.size(); ++i) {
            if (i) std::cout << ',';
            std::cout << fit.selectedDirections[i];
        }
        std::cout << "],\"starting_training_mse\":" << fit.startingLoss.score()
                  << ",\"final_training_mse\":" << fit.loss.score()
                  << ",\"improved\":" << (fit.improved ? "true" : "false")
                  << ",\"public_fit_stop\":\"" << constantFitStopName(fit.stop)
                  << "\",\"native_lm_stop\":\""
                  << (fit.optimizerStop ? nativeStop(*fit.optimizerStop) : "not_run")
                  << "\",\"rank_selection_stop\":\"" << fit.rankSelectionStop
                  << "\",\"fallback_enabled\":false,\"loss_attempts\":" << fit.lossAttempts
                  << ",\"rank_selection_evaluations\":" << fit.rankSelectionWork.derivativeEvaluations
                  << ",\"total_shared_work_units\":" << fit.totalBudgetUnits
                  << ",\"objective_evaluations\":" << fit.optimizerWork.objectiveEvaluations
                  << ",\"jacobian_evaluations\":" << fit.optimizerWork.jacobianEvaluations
                  << ",\"iterations\":" << fit.optimizerIterations
                  << ",\"mathematical_operations\":" << fit.optimizerWork.mathematicalOperations
                  << ",\"rank_selection_operations\":"
                  << (fit.rankSelectionWork.derivativeOperations + fit.rankSelectionWork.primalOperations +
                      fit.rankSelectionWork.linearAlgebraOperations)
                  << ",\"training_objective_loss_attempts\":" << work.lossAttempts
                  << ",\"training_objective_fitting_attempts\":" << work.fittingLossAttempts
                  << ",\"supplemental_operations\":" << supplemental.mathematicalOperations
                  << ",\"supplemental_field_evaluations\":" << supplemental.fieldEvaluations << "}\n";
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "adapter_error=" << e.what() << '\n';
        return 2;
    }
}
