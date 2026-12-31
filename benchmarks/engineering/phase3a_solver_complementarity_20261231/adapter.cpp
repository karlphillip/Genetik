#include "AutomaticSeparableRegression.hpp"
#include "ExpressionParsing.hpp"
#include "MultivariateRationalFunctionRegression.hpp"
#include "NonlinearCompositionRegression.hpp"
#include "NonlinearPairRegression.hpp"
#include "QuadraticPolynomialRegression.hpp"
#include "RationalFunctionRegression.hpp"
#include "SymbolicRegression.hpp"

#include <algorithm>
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
#include <vector>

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
                         ExpressionKind::Sin, ExpressionKind::Cos,
                         ExpressionKind::Log, ExpressionKind::Sqrt,
                         ExpressionKind::Exp};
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
    bool nativeSuccess = false;
    bool rescoreValid = false;
    bool exportConsistent = false;
    std::string cancellationContract;
    std::string eligibilityReason;
    std::string nativeStatus;
    std::string nativeDetail;
    std::string failureClass = "none";
    std::optional<Expression> expression;
    std::optional<double> nativeTrainingMse;
    std::optional<double> commonTrainingMse;
    std::size_t nodes = 0;
    std::size_t depth = 0;
    std::vector<std::pair<std::string, std::uint64_t>> counters;
};

void counter(Outcome& out, std::string name, std::uint64_t value) {
    out.counters.emplace_back(std::move(name), value);
}

Outcome invoke(std::string_view solver, std::string_view mode, const Input& input,
               std::uint32_t seed, const std::shared_ptr<const RegressionProblem>& problem,
               const ExpressionGrammar& grammar) {
    Outcome out;
    if (solver == "pair" || solver == "composition")
        out.cancellationContract = "cooperative per-call ExecutionContext polling is supported by the native API; this fixture run does not request stop";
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
        config.population = 20;
        config.maxGenerationAttempts = 2;
        config.maxEvaluations = 60;
        config.maxTrainingLossAttempts = 1'000;
        config.grammar = grammar;
        RandomContext random(seed);
        const auto result = symbolicRegression(problem, config, random);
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
        out.nativeStatus = quadraticPolynomialFitReasonName(result.reason);
        out.nativeSuccess = result.succeeded();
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
        out.nativeStatus = rationalStatusName(result.status);
        out.nativeDetail = result.detail;
        out.nativeSuccess = result.status == RationalStatus::Success && result.selected.has_value();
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
        out.nativeStatus = mr::statusName(result.status);
        out.nativeDetail = result.detail;
        out.nativeSuccess = result.status == mr::Status::Success && result.selected.has_value();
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
        const auto result = fitNonlinearPair(problem, grammar, config);
        out.nativeStatus = nonlinearPairFitReasonName(result.reason);
        out.nativeSuccess = result.succeeded();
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
        const auto result = fitNonlinearComposition(problem, grammar, config);
        out.nativeStatus = nonlinearCompositionFitReasonName(result.reason);
        out.nativeSuccess = result.succeeded();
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

    if (out.eligible && !out.attempted) out.failureClass = "eligibility_refusal";
    if (out.attempted && !out.nativeSuccess && out.failureClass == "none")
        out.failureClass = "native_refusal_or_no_candidate";
    if (out.expression) {
        out.nodes = out.expression->nodeCount();
        out.depth = out.expression->depth();
        try {
            const auto imported = parseExpression(out.expression->toString(), dimensions, {}, problem->limits());
            out.exportConsistent = imported.sameRepresentation(*out.expression);
        } catch (const std::exception&) {
            out.exportConsistent = false;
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
    return out;
}

} // namespace

int main(int argc, char** argv) {
    const auto wallStart = Clock::now();
    const auto cpuStart = processCpuSeconds();
    std::string solver = "unknown", fixture = "unknown", mode = "normal", digest;
    std::uint32_t seed = 0;
    Outcome out;
    Input input;
    try {
        if (argc != 6) throw std::invalid_argument("usage: adapter SOLVER FIXTURE SEED TRAINING_SHA256 MODE");
        solver = argv[1]; fixture = argv[2]; seed = static_cast<std::uint32_t>(std::stoul(argv[3])); digest = argv[4]; mode = argv[5];
        input = readInput();
        const auto limits = solver == "rational2" ? ExpressionLimits{255, 16, 2.0, 4096}
                                                   : ExpressionLimits{31, 8, 2.0, 2048};
        auto problem = RegressionProblem::create(input.rows, limits, RegressionLoss::MeanSquaredError);
        auto grammar = sharedGrammar();
        if (mode == "no-multiply")
            grammar.operators.erase(std::remove(grammar.operators.begin(), grammar.operators.end(),
                                                ExpressionKind::Multiply), grammar.operators.end());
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
              << "{\"schema\":1,\"solver\":" << quote(solver)
              << ",\"configuration_id\":" << quote(std::string("phase3a-engineering-v1:") + std::string(solver) + ":" + mode)
              << ",\"fixture_id\":" << quote(fixture)
              << ",\"training_sha256\":" << quote(digest)
              << ",\"seed\":" << seed
              << ",\"dimensions\":" << input.dimensions
              << ",\"training_rows\":" << input.rows.size()
              << ",\"eligible\":" << (out.eligible ? "true" : "false")
              << ",\"attempted\":" << (out.attempted ? "true" : "false")
              << ",\"eligibility_reason\":" << quote(out.eligibilityReason)
              << ",\"native_status\":" << quote(out.nativeStatus)
              << ",\"native_detail\":" << quote(out.nativeDetail)
              << ",\"native_success\":" << (out.nativeSuccess ? "true" : "false")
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
