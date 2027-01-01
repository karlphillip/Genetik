#include "AutomaticSeparableRegression.hpp"
#include "ExpressionParsing.hpp"
#include "MultivariateRationalFunctionRegression.hpp"
#include "NonlinearCompositionRegression.hpp"
#include "NonlinearPairRegression.hpp"
#include "QuadraticPolynomialRegression.hpp"
#include "RationalFunctionRegression.hpp"
#include "SymbolicRegression.hpp"

#include <algorithm>
#include <charconv>
#include <chrono>
#include <cmath>
#include <ctime>
#include <iomanip>
#include <iostream>
#include <limits>
#include <memory>
#include <optional>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <thread>
#include <vector>
#if defined(__linux__)
#include <sched.h>
#endif

namespace {
using Clock = std::chrono::steady_clock;
using Rows = std::vector<RegressionRow>;

std::string quote(std::string_view value) {
    std::ostringstream out;
    out << '"';
    for (const unsigned char ch : value) {
        switch (ch) {
        case '"': out << "\\\""; break;
        case '\\': out << "\\\\"; break;
        case '\n': out << "\\n"; break;
        case '\r': out << "\\r"; break;
        case '\t': out << "\\t"; break;
        default:
            if (ch < 0x20) out << "\\u00" << std::hex << std::setw(2) << std::setfill('0') << unsigned(ch) << std::dec;
            else out << char(ch);
        }
    }
    out << '"';
    return out.str();
}

double processCpuSeconds() {
    return static_cast<double>(std::clock()) / static_cast<double>(CLOCKS_PER_SEC);
}

ExpressionGrammar sharedGrammar() {
    ExpressionGrammar grammar;
    grammar.operators = {ExpressionKind::Add, ExpressionKind::Subtract,
                         ExpressionKind::Multiply, ExpressionKind::Divide,
                         ExpressionKind::Sin, ExpressionKind::Cos, ExpressionKind::Exp};
    grammar.constants = {-2.0, -1.0, 0.0, 1.0, 2.0};
    grammar.initialMaxDepth = 4;
    grammar.mutationMaxDepth = 3;
    return grammar;
}

struct Input {
    std::size_t dimensions = 0;
    Rows rows;
};

Input readInput() {
    Input input;
    std::size_t count = 0;
    if (!(std::cin >> input.dimensions >> count) || input.dimensions == 0 || count == 0)
        throw std::invalid_argument("input must start with positive dimension and row counts");
    input.rows.reserve(count);
    for (std::size_t i = 0; i < count; ++i) {
        RegressionRow row;
        row.inputs.resize(input.dimensions);
        for (auto& x : row.inputs)
            if (!(std::cin >> x)) throw std::invalid_argument("missing input coordinate");
        if (!(std::cin >> row.target)) throw std::invalid_argument("missing target value");
        input.rows.push_back(std::move(row));
    }
    std::string extra;
    if (std::cin >> extra) throw std::invalid_argument("unexpected trailing input token");
    return input;
}

bool completeRectangularGrid(const Rows& rows) {
    if (rows.empty() || rows.front().inputs.size() != 2) return false;
    std::set<double> xs, ys;
    std::set<std::pair<double, double>> cells;
    for (const auto& row : rows) {
        if (row.inputs.size() != 2 || !std::isfinite(row.inputs[0]) || !std::isfinite(row.inputs[1]))
            return false;
        xs.insert(row.inputs[0]);
        ys.insert(row.inputs[1]);
        cells.emplace(row.inputs[0], row.inputs[1]);
    }
    return !xs.empty() && !ys.empty() && xs.size() <= rows.size() / ys.size() &&
           xs.size() * ys.size() == rows.size() && cells.size() == rows.size();
}

struct Outcome {
    bool eligible = false;
    bool attempted = false;
    bool executionCompleted = false;
    bool nativeSuccess = false;
    bool rescoreValid = false;
    bool exportConsistent = false;
    bool grammarValid = false;
    std::string cancellationContract;
    std::string eligibilityReason;
    std::string nativeStatus;
    std::string nativeDetail;
    std::string failureClass = "none";
    std::optional<Expression> expression;
    std::optional<bool> nativeAdmitted;
    std::optional<double> nativeTrainingMse;
    std::optional<double> commonTrainingMse;
    std::size_t nodes = 0;
    std::size_t depth = 0;
    std::vector<std::pair<std::string, std::uint64_t>> counters;
};

std::uint32_t parseSeed(std::string_view text) {
    if (text.empty()) throw std::invalid_argument("seed must be a uint32 decimal integer");
    std::uint32_t seed = 0;
    const auto [end, error] = std::from_chars(text.data(), text.data() + text.size(), seed, 10);
    if (error != std::errc{} || end != text.data() + text.size())
        throw std::invalid_argument("seed must be a whole uint32 decimal integer");
    return seed;
}

bool validMode(std::string_view solver, std::string_view mode) {
    if (mode == "normal") return true;
    if (mode == "low-work" && (solver == "quadratic" || solver == "pair" ||
                                solver == "composition" || solver == "rational1" || solver == "rational2"))
        return true;
    if (solver == "quadratic" && mode == "no-multiply") return true;
    // A pre-requested stop is reset by the search's serial scope; do not
    // expose a misleading evolution/cancelled qualification mode.
    if (solver == "evolution" && mode == "fit-calibration") return true;
    if ((solver == "pair" || solver == "composition") && mode == "cancelled") return true;
    return false;
}

bool validSha256Claim(std::string_view value) {
    return value.size() == 64 && std::all_of(value.begin(), value.end(), [](unsigned char ch) {
        return (ch >= '0' && ch <= '9') || (ch >= 'a' && ch <= 'f');
    });
}

std::string effectiveConfiguration(std::string_view solver, std::string_view mode,
                                   std::size_t dimensions, std::size_t rows) {
    std::ostringstream out;
    out << "{\"schema\":2,\"solver\":" << quote(solver)
        << ",\"mode\":" << quote(mode)
        << ",\"objective\":\"unweighted_mse\",\"dimensions\":" << dimensions
        << ",\"training_rows\":" << rows
        << ",\"expression_limits\":{\"nodes\":" << (solver == "rational2" ? 255 : 31)
        << ",\"depth\":" << (solver == "rational2" ? 16 : 8)
        << ",\"max_abs_constant\":2,\"max_arithmetic_operations\":" << (solver == "rational2" ? 4096 : 2048) << "}"
        << ",\"grammar\":{\"operators\":[\"add\",\"subtract\",\"multiply\",\"divide\",\"sin\",\"cos\",\"exp\"],\"constants\":[-2,-1,0,1,2],\"initial_depth\":4,\"mutation_depth\":3}";
    if (mode == "no-multiply") {
        const auto marker = std::string("\"multiply\",");
        const auto position = out.str().find(marker);
        if (position != std::string::npos) {
            auto value = out.str();
            value.erase(position, marker.size());
            out.str({});
            out.clear();
            out << value;
        }
    }
    if (solver == "quadratic") {
        out << ",\"fit\":{\"max_work_units\":" << (mode == "low-work" ? 1 : 100000000)
            << ",\"max_workspace_bytes\":67108864,\"max_rows\":10000,\"max_dimensions\":8,\"minimum_pivot_ratio\":1e-10,\"max_normalized_training_sse\":1e-12}";
    } else if (solver == "pair") {
        out << ",\"fit\":{\"max_pair_visits\":" << (mode == "low-work" ? 1 : 599352)
            << ",\"max_fit_loss_attempts\":1536,\"max_relative_residual\":1e-12}";
    } else if (solver == "composition") {
        out << ",\"fit\":{\"policy\":\"residual_ranked_profiled_retry\",\"max_screen_visits\":"
            << (mode == "low-work" ? 1 : 52992)
            << ",\"max_fit_loss_attempts\":1152,\"max_estimated_screen_bytes\":2097152,\"max_reconstruction_units\":40000000,\"max_reconstruction_evaluations\":1000000}";
    } else if (solver == "rational1") {
        out << ",\"fit\":{\"max_numerator_degree\":3,\"max_denominator_degree\":3,\"max_rows\":10000,\"max_parameters\":8,\"max_workspace_bytes\":33554432,\"max_arithmetic_operations\":"
            << (mode == "low-work" ? 1 : 1000000) << ",\"max_linear_algebra_operations\":50000000,\"max_abs_coefficient\":2,\"minimum_abs_denominator\":1e-10,\"complexity_weight\":1,\"operators\":[\"add\",\"multiply\",\"divide\",\"powi\"],\"refine_with_lm\":false,\"expression_limits\":[31,8,2,2048]}";
    } else if (solver == "rational2") {
        out << ",\"fit\":{\"max_numerator_degree\":2,\"max_denominator_degree\":2,\"max_rows\":10000,\"max_parameters\":11,\"max_workspace_bytes\":33554432,\"max_arithmetic_operations\":"
            << (mode == "low-work" ? 1 : 10000000) << ",\"max_linear_algebra_operations\":100000000,\"max_abs_coefficient\":2,\"minimum_abs_denominator\":1e-10,\"minimum_pivot_ratio\":1e-12,\"complexity_weight\":1,\"refine_with_lm\":false,\"operators\":[\"add\",\"multiply\",\"divide\",\"powi\"],\"expression_limits\":[255,16,2,4096]}";
    } else if (solver == "evolution") {
        const bool fit = mode == "fit-calibration";
        out << ",\"search\":{\"population\":" << (fit ? 32 : 20)
            << ",\"generation_attempts\":" << (fit ? 80 : 2)
            << ",\"candidate_ceiling\":" << (fit ? 2048 : 60)
            << ",\"training_loss_ceiling\":" << (fit ? 2000 : 1000)
            << ",\"seed\":\"argv:uint32\",\"elites\":2,\"crossover_rate\":0.9,\"mutation_rate\":0.35,\"selection\":\"prediction_loss\",\"initial_expression_slots\":0,\"max_initializer_work_units\":0,\"training_loss_threshold\":0,\"final_refinement\":false,\"fit_every_generations\":" << (fit ? 4 : 1)
            << ",\"constant_fit\":";
        if (fit) out << "{\"method\":\"coordinate\",\"lower\":-2,\"upper\":2,\"initial_step\":0.25,\"minimum_step\":0.0001,\"max_loss_attempts_per_fit\":24,\"max_sweeps\":4,\"max_proposals\":256,\"rank_aware\":false,\"rank_aware_fallback\":false}";
        else out << "null";
        out << "}";
    } else if (solver == "separable") {
        out << ",\"detector\":{\"shape\":\"complete_two_variable_rectangular_grid\",\"max_observations\":4096,\"max_operations\":1000000,\"max_estimated_memory_bytes\":1048576,\"absolute_tolerance\":1e-10,\"relative_tolerance\":1e-8,\"minimum_pivot_magnitude\":1e-12},\"model_limits\":[31,8,2,2048],\"component_limits\":[[15,5,2,128],[15,5,2,128]],\"component_grammar_depth\":[2,2],\"search_population\":20,\"generation_attempts\":2,\"candidate_ceiling\":60,\"training_loss_ceiling\":1000,\"search_elites\":2,\"crossover_rate\":0.9,\"mutation_rate\":0.35,\"search_initial_expression_slots\":0,\"search_final_refinement\":false";
    }
    out << "}";
    return out.str();
}

std::string effectiveAffinityJson() {
#if defined(__linux__)
    cpu_set_t set;
    CPU_ZERO(&set);
    if (sched_getaffinity(0, sizeof(set), &set) != 0) return "[]";
    std::ostringstream out;
    out << '[';
    bool first = true;
    for (int cpu = 0; cpu < CPU_SETSIZE; ++cpu) {
        if (!CPU_ISSET(cpu, &set)) continue;
        if (!first) out << ',';
        first = false;
        out << cpu;
    }
    out << ']';
    return out.str();
#else
    return "[]";
#endif
}

void counter(Outcome& out, std::string name, std::uint64_t value) {
    out.counters.emplace_back(std::move(name), value);
}

Outcome invoke(std::string_view solver, std::string_view mode, const Input& input,
               std::uint32_t seed, const std::shared_ptr<const RegressionProblem>& problem,
               const ExpressionGrammar& grammar) {
    Outcome out;
    if (solver == "pair" || solver == "composition")
        out.cancellationContract = mode == "cancelled"
            ? "native API accepts a caller-owned ExecutionContext and polls it cooperatively; this fixture requests cancellation before fitting starts"
            : "native API accepts a caller-owned ExecutionContext and polls it cooperatively; this fixture does not request stop";
    else if (solver == "evolution")
        out.cancellationContract = "native search borrows the RandomContext execution coordinator; adapter qualification runs serially without stop";
    else if (solver == "separable")
        out.cancellationContract = "grid detection is bounded synchronous work; nested search uses the run execution coordinator; no stop requested";
    else
        out.cancellationContract = "native standalone fitting API exposes no cancellation parameter; call is synchronous and bounded by native limits";
    const auto dimensions = input.dimensions;
    const auto rows = input.rows.size();
    const bool mse = problem->objective().loss == RegressionLoss::MeanSquaredError;
    auto reject = [&](std::string reason) {
        out.eligible = false;
        out.eligibilityReason = std::move(reason);
        out.nativeStatus = "not_invoked";
        out.failureClass = "ineligibility_refusal";
    };
    out.eligible = true;
    if (solver == "defaults") {
        const SymbolicRegressionConfig config;
        out.eligible = true;
        out.attempted = false;
        out.nativeStatus = "ordinary_symbolic_defaults_inspected";
        out.failureClass = "none";
        counter(out, "default_population", config.population);
        counter(out, "default_generation_attempts", config.maxGenerationAttempts);
        counter(out, "default_evaluations", config.maxEvaluations);
        counter(out, "default_elites", config.elites);
        counter(out, "default_initial_expression_slots", config.initialExpressionSlots);
        counter(out, "default_fitting_enabled", config.fitting.has_value());
        counter(out, "default_final_refinement_enabled", config.finalRefinement.has_value());
    } else if (solver == "rescore-probe") {
        out.eligible = true;
        out.attempted = true;
        out.nativeStatus = "synthetic_invalid_domain_candidate";
        out.nativeSuccess = true;
        out.expression = Expression::unary(ExpressionKind::Log,
            Expression::variable(0, dimensions, problem->limits()), problem->limits());
    } else if (solver == "evolution") {
        out.attempted = true;
        auto config = SymbolicRegressionConfig{};
        const bool fitCalibration = mode == "fit-calibration";
        config.population = fitCalibration ? 32 : 20;
        config.maxGenerationAttempts = fitCalibration ? 80 : 2;
        config.maxEvaluations = fitCalibration ? 2'048 : 60;
        config.maxTrainingLossAttempts = fitCalibration ? 2'000 : 1'000;
        config.grammar = grammar;
        if (fitCalibration) {
            ConstantFitConfig fitting;
            fitting.lower = -2.0;
            fitting.upper = 2.0;
            fitting.initialStep = 0.25;
            fitting.minimumStep = 1e-4;
            fitting.maxLossAttempts = 24;
            fitting.maxSweeps = 4;
            fitting.maxProposals = 256;
            config.fitting = fitting;
            config.fitEveryGenerations = 4;
        }
        RandomContext random(seed);
        const auto result = symbolicRegression(problem, config, random);
        out.executionCompleted = true;
        out.nativeStatus = searchStopName(result.stoppingReason);
        out.nativeSuccess = result.best.has_value();
        if (result.best) {
            out.expression = result.best->expression();
            out.nativeTrainingMse = result.best->fitness();
        }
        counter(out, "candidate_evaluations", result.candidateEvaluations);
        counter(out, "published_generations", result.publishedGenerations);
        counter(out, "training_loss_attempts", result.trainingWork.lossAttempts);
        counter(out, "training_rows_attempted", result.trainingWork.rowAttempts);
        counter(out, "fitting_invocations", result.trainingWork.fittingInvocations);
        counter(out, "fitting_loss_attempts", result.trainingWork.fittingLossAttempts);
        counter(out, "fitting_improved", result.trainingWork.fittingImproved);
        counter(out, "rng_evaluation_attempts", random.evaluationAttempts());
    } else if (solver == "quadratic") {
        if (!mse || dimensions == 0 || dimensions > 8 || rows > 10'000) {
            reject("quadratic_requires_mse_1_to_8_variables_and_at_most_10000_rows");
            return out;
        }
        out.attempted = true;
        auto config = QuadraticPolynomialFitConfig{};
        if (mode == "low-work") config.maximumWorkUnits = 1;
        const auto result = fitQuadraticPolynomial(*problem, grammar, config);
        out.executionCompleted = true;
        out.nativeStatus = quadraticPolynomialFitReasonName(result.reason);
        out.nativeSuccess = result.succeeded();
        out.nativeAdmitted = result.succeeded();
        out.expression = result.expression;
        counter(out, "estimated_work_units", result.estimatedWorkUnits);
        counter(out, "work_units", result.workUnits);
        counter(out, "estimated_workspace_bytes", result.estimatedWorkspaceBytes);
        counter(out, "first_solve_work_units", result.firstSolveWorkUnits);
        counter(out, "refit_work_units", result.refitWorkUnits);
        counter(out, "scoring_rows", result.scoringRows);
    } else if (solver == "rational1") {
        if (!mse || dimensions != 1) {
            reject("univariate_rational_requires_one_variable_and_mse");
            return out;
        }
        out.attempted = true;
        std::vector<RationalObservation> observations;
        observations.reserve(rows);
        for (const auto& row : input.rows) observations.push_back({row.inputs[0], row.target});
        RationalConfig config;
        config.expressionLimits = problem->limits();
        config.maximumAbsoluteCoefficient = problem->limits().maxAbsConstant;
        if (mode == "low-work") config.maximumArithmeticOperations = 1;
        const auto result = fitRationalFunction(observations, config);
        out.executionCompleted = true;
        out.nativeStatus = rationalStatusName(result.status);
        out.nativeDetail = result.detail;
        out.nativeSuccess = result.status == RationalStatus::Success && result.selected.has_value();
        out.nativeAdmitted = out.nativeSuccess;
        if (out.nativeSuccess) {
            const auto& model = result.models.at(*result.selected);
            out.expression = model.expression;
            out.nativeTrainingMse = model.trainingSSE / static_cast<double>(rows);
        }
        counter(out, "attempted_families", result.attemptedFamilies);
        counter(out, "training_loss_evaluations", result.trainingLossEvaluations);
        counter(out, "arithmetic_operations", result.arithmeticOperations);
        counter(out, "linear_algebra_operations", result.linearAlgebraOperations);
        counter(out, "lm_objective_evaluations", result.lmWork.objectiveEvaluations);
        counter(out, "estimated_peak_workspace_bytes", result.peakWorkspaceEstimateBytes);
    } else if (solver == "rational2") {
        if (!mse || dimensions != 2) {
            reject("multivariate_rational_requires_two_variables_and_mse");
            return out;
        }
        out.attempted = true;
        namespace mr = genetik::multivariate_rational;
        std::vector<mr::Observation> observations;
        observations.reserve(rows);
        for (const auto& row : input.rows) observations.push_back({row.inputs[0], row.inputs[1], row.target});
        mr::Config config;
        config.expressionLimits = problem->limits();
        config.maximumAbsoluteCoefficient = problem->limits().maxAbsConstant;
        if (mode == "low-work") config.maximumArithmeticOperations = 1;
        const auto result = mr::fit(observations, config);
        out.executionCompleted = true;
        out.nativeStatus = mr::statusName(result.status);
        out.nativeDetail = result.detail;
        out.nativeSuccess = result.status == mr::Status::Success && result.selected.has_value();
        out.nativeAdmitted = out.nativeSuccess;
        if (out.nativeSuccess) {
            const auto& model = result.models.at(*result.selected);
            // Model::expression is already the faithful complete quotient.
            // denominatorExpression is a separate diagnostic/domain artifact.
            out.expression = model.expression;
            out.nativeTrainingMse = model.trainingSSE / static_cast<double>(rows);
        }
        counter(out, "attempted_families", result.attemptedFamilies);
        counter(out, "rank_failures", result.rankFailures);
        counter(out, "underdetermined_families", result.underdeterminedFamilies);
        counter(out, "training_loss_evaluations", result.trainingLossEvaluations);
        counter(out, "arithmetic_operations", result.arithmeticOperations);
        counter(out, "linear_algebra_operations", result.linearAlgebraOperations);
        counter(out, "estimated_peak_workspace_bytes", result.peakWorkspaceEstimateBytes);
    } else if (solver == "pair") {
        if (!mse || (dimensions != 2 && dimensions != 3) || rows != 128) {
            reject("nonlinear_pair_requires_mse_two_or_three_variables_and_exactly_128_rows");
            return out;
        }
        out.attempted = true;
        NonlinearPairFitConfig config;
        if (mode == "low-work") config.maxPairVisits = 1;
        ExecutionContext cancellation;
        if (mode == "cancelled") {
            cancellation.requestStop();
            config.cancellation = &cancellation;
        }
        const auto result = fitNonlinearPair(problem, grammar, config);
        out.executionCompleted = true;
        out.nativeStatus = nonlinearPairFitReasonName(result.reason);
        out.nativeSuccess = result.succeeded();
        out.nativeAdmitted = result.succeeded();
        out.expression = result.expression;
        out.nativeTrainingMse = result.trainingMse;
        counter(out, "pair_visits", result.work.pairVisits);
        counter(out, "starts", result.work.starts);
        counter(out, "fit_loss_attempts", result.work.fitLossAttempts);
        counter(out, "projection_checks", result.work.projectionChecks);
        counter(out, "rejected_projections", result.work.rejectedProjections);
        counter(out, "maximum_features", result.work.maxFeatures);
    } else if (solver == "composition") {
        if (!mse || dimensions != 3 || rows != 128) {
            reject("nonlinear_composition_requires_mse_three_variables_and_exactly_128_rows");
            return out;
        }
        out.attempted = true;
        NonlinearCompositionFitConfig config;
        if (mode == "low-work") config.maxScreenVisits = 1;
        ExecutionContext cancellation;
        if (mode == "cancelled") {
            cancellation.requestStop();
            config.cancellation = &cancellation;
        }
        const auto result = fitNonlinearComposition(problem, grammar, config);
        out.executionCompleted = true;
        out.nativeStatus = nonlinearCompositionFitReasonName(result.reason);
        out.nativeSuccess = result.succeeded();
        out.nativeAdmitted = result.succeeded();
        out.expression = result.expression;
        out.nativeTrainingMse = result.trainingMse;
        counter(out, "screen_visits", result.work.screenVisits);
        counter(out, "starts", result.work.starts);
        counter(out, "fit_loss_attempts", result.work.fitLossAttempts);
        counter(out, "reconstruction_evaluations", result.work.reconstructionEvaluations);
        counter(out, "reconstruction_units", result.work.reconstructionUnits);
        counter(out, "estimated_screening_workspace_bytes", result.work.estimatedScreeningWorkspaceBytes);
    } else if (solver == "separable") {
        if (!mse || dimensions != 2 || !completeRectangularGrid(input.rows)) {
            reject("automatic_separable_requires_mse_two_variable_complete_rectangular_grid");
            return out;
        }
        out.attempted = true;
        AutomaticSeparableConfig config;
        config.modelLimits = problem->limits();
        config.componentLimits = {ExpressionLimits{15, 5, problem->limits().maxAbsConstant, 128},
                                  ExpressionLimits{15, 5, problem->limits().maxAbsConstant, 128}};
        config.grammars = {grammar, grammar};
        config.grammars[0].initialMaxDepth = config.grammars[1].initialMaxDepth = 2;
        config.grammars[0].mutationMaxDepth = config.grammars[1].mutationMaxDepth = 2;
        config.search.population = 20;
        config.search.maxGenerationAttempts = 2;
        config.search.maxEvaluations = 60;
        config.search.maxTrainingLossAttempts = 1'000;
        RandomContext random(seed);
        const auto result = automaticSeparableRegression(input.rows, config, random);
        out.executionCompleted = true;
        out.nativeStatus = result.search ? searchStopName(result.search->stoppingReason) : "detector_no_unique_hypothesis";
        if (result.detection.selectedForm)
            out.nativeDetail = *result.detection.selectedForm == SeparableForm::Additive
                                   ? "detected_additive_separability"
                                   : "detected_multiplicative_separability";
        else
            out.nativeDetail = result.detection.diagnostic;
        if (!result.search) {
            out.failureClass = "detector_refusal";
        } else {
            out.nativeSuccess = result.search->best.has_value();
            if (result.search->best) {
                out.expression = result.search->best->expression();
                out.nativeTrainingMse = result.search->best->fitness();
            }
            counter(out, "candidate_evaluations", result.search->candidateEvaluations);
            counter(out, "training_loss_attempts", result.search->trainingWork.lossAttempts);
            counter(out, "detection_grid_entries", result.detection.work.checkedGridEntries);
            counter(out, "detection_operations", result.detection.work.mathematicalOperations);
            counter(out, "estimated_detection_memory_bytes", result.detection.work.estimatedMemoryBytes);
        }
        counter(out, "rng_evaluation_attempts", random.evaluationAttempts());
    } else {
        reject("unknown_solver_id");
    }

    // Inspection-only controls can be eligible without invoking a solver.
    // Eligibility refusal is reserved for an actually ineligible request.
    if (!out.eligible && out.failureClass == "none") out.failureClass = "ineligibility_refusal";
    if (out.expression) {
        out.nodes = out.expression->nodeCount();
        out.depth = out.expression->depth();
        try {
            const auto imported = parseExpression(out.expression->toString(), dimensions, {}, problem->limits());
            out.exportConsistent = imported.sameRepresentation(*out.expression);
        } catch (const std::exception&) {
            out.exportConsistent = false;
        }
        try {
            ExpressionVariation variation(problem, grammar);
            out.grammarValid = variation.grammarAccepts(*out.expression);
        } catch (const std::exception&) {
            out.grammarValid = false;
        }
        if (!out.exportConsistent) out.failureClass = "inconsistent_expression_export";
        double sumSquares = 0.0;
        bool valid = out.expression->variableCount() == dimensions;
        for (const auto& row : input.rows) {
            if (!valid) break;
            const auto evaluated = out.expression->evaluate(row.inputs);
            if (!evaluated.valid() || !std::isfinite(evaluated.value())) {
                valid = false;
                break;
            }
            const double error = evaluated.value() - row.target;
            const double term = error * error;
            if (!std::isfinite(term) || !std::isfinite(sumSquares + term)) {
                valid = false;
                break;
            }
            sumSquares += term;
        }
        out.rescoreValid = valid;
        if (valid) out.commonTrainingMse = sumSquares / static_cast<double>(rows);
        else out.failureClass = "invalid_or_nonfinite_common_rescore";
    }
    if (out.attempted && out.executionCompleted && !out.nativeSuccess &&
        out.failureClass == "none") {
        if (out.nativeStatus == "cancelled") out.failureClass = "native_cancelled";
        else if (out.nativeStatus == "budget" || out.nativeStatus == "resource_limit")
            out.failureClass = "native_resource_refusal";
        else out.failureClass = "native_refusal_or_no_candidate";
    }
    return out;
}

} // namespace

int main(int argc, char** argv) {
    const auto wallStart = Clock::now();
    const auto cpuStart = processCpuSeconds();
    std::string solver = "unknown", fixture = "unknown", mode = "normal", digest, runId;
    std::uint32_t seed = 0;
    std::string configuration;
    Outcome out;
    Input input;
    try {
        if (argc != 7) throw std::invalid_argument("usage: adapter SOLVER FIXTURE SEED TRAINING_SHA256 MODE RUN_ID");
        solver = argv[1]; fixture = argv[2]; seed = parseSeed(argv[3]); digest = argv[4]; mode = argv[5]; runId = argv[6];
        if (!validSha256Claim(digest)) throw std::invalid_argument("training identity must be lowercase SHA-256");
        if (runId.empty() || runId.size() > 160) throw std::invalid_argument("run identity is missing or malformed");
        if (!validMode(solver, mode)) throw std::invalid_argument("unknown solver mode for adapter invocation");
        input = readInput();
        const auto limits = solver == "rational2" ? ExpressionLimits{255, 16, 2.0, 4096}
                                                   : ExpressionLimits{31, 8, 2.0, 2048};
        auto problem = RegressionProblem::create(input.rows, limits, RegressionLoss::MeanSquaredError);
        auto grammar = sharedGrammar();
        if (mode == "no-multiply")
            grammar.operators.erase(std::remove(grammar.operators.begin(), grammar.operators.end(),
                                                ExpressionKind::Multiply), grammar.operators.end());
        configuration = effectiveConfiguration(solver, mode, input.dimensions, input.rows.size());
        out = invoke(solver, mode, input, seed, problem, grammar);
    } catch (const std::exception& error) {
        out.failureClass = "operational_exception";
        out.nativeStatus = error.what();
    } catch (...) {
        out.failureClass = "unknown_operational_exception";
        out.nativeStatus = "non_standard_exception";
    }
    const auto wallSeconds = std::chrono::duration<double>(Clock::now() - wallStart).count();
    const auto cpuSeconds = std::max(0.0, processCpuSeconds() - cpuStart);
    std::cout << std::setprecision(17)
              << "{\"schema\":2,\"run_id\":" << quote(runId)
              << ",\"solver\":" << quote(solver)
              << ",\"configuration_id\":" << quote(std::string("phase3a-engineering-v2:") + std::string(solver) + ":" + mode)
              << ",\"effective_configuration\":" << (configuration.empty() ? "null" : configuration)
              << ",\"fixture_id\":" << quote(fixture)
              << ",\"training_sha256\":" << quote(digest)
              << ",\"seed\":" << seed
              << ",\"dimensions\":" << input.dimensions
              << ",\"training_rows\":" << input.rows.size()
              << ",\"eligible\":" << (out.eligible ? "true" : "false")
              << ",\"attempted\":" << (out.attempted ? "true" : "false")
              << ",\"execution_completed\":" << (out.executionCompleted ? "true" : "false")
              << ",\"effective_cpu_affinity\":" << effectiveAffinityJson()
              << ",\"eligibility_reason\":" << quote(out.eligibilityReason)
              << ",\"native_status\":" << quote(out.nativeStatus)
              << ",\"native_detail\":" << quote(out.nativeDetail)
              << ",\"native_admitted\":";
    if (out.nativeAdmitted) std::cout << (*out.nativeAdmitted ? "true" : "false");
    else std::cout << "null";
    std::cout << ",\"candidate_returned\":" << (out.expression ? "true" : "false")
              << ",\"candidate_grammar_valid\":" << (out.expression && out.grammarValid ? "true" : "false")
              << ",\"resource_refusal\":" << ((out.nativeStatus == "resource_limit" || out.nativeStatus == "budget") ? "true" : "false")
              << ",\"failure_class\":" << quote(out.failureClass)
              << ",\"cancellation_contract\":" << quote(out.cancellationContract)
              << ",\"native_training_mse\":";
    if (out.nativeTrainingMse && std::isfinite(*out.nativeTrainingMse)) std::cout << *out.nativeTrainingMse;
    else std::cout << "null";
    std::cout << ",\"export_consistent\":" << (out.exportConsistent ? "true" : "false")
              << ",\"common_rescore_valid\":" << (out.rescoreValid ? "true" : "false")
              << ",\"common_training_mse\":";
    if (out.commonTrainingMse) std::cout << *out.commonTrainingMse;
    else std::cout << "null";
    std::cout << ",\"nodes\":" << out.nodes << ",\"depth\":" << out.depth
              << ",\"expression\":";
    if (out.expression) std::cout << quote(out.expression->toString()); else std::cout << "null";
    std::cout << ",\"native_work\":{";
    for (std::size_t i = 0; i < out.counters.size(); ++i) {
        if (i) std::cout << ',';
        std::cout << quote(out.counters[i].first) << ':' << out.counters[i].second;
    }
    std::cout << "},\"process_cpu_seconds\":" << cpuSeconds
              << ",\"elapsed_seconds\":" << wallSeconds << "}\n";
    return out.failureClass == "operational_exception" || out.failureClass == "unknown_operational_exception" ? 2 : 0;
}
