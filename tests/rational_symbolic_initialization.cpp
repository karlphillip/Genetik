#include <RationalSymbolicRegression.hpp>
#include <cmath>
#include <iostream>
#include <stdexcept>

static void check(bool ok, const char* message) {
    if (!ok)
        throw std::runtime_error(message);
}
int main() {
    std::vector<RegressionRow> rows;
    for (int i = -12; i <= 12; ++i) {
        const double x = i / 6.0;
        rows.push_back({{x}, (1.0 + .4 * x) / (1.0 + .2 * x)});
    }
    auto problem = RegressionProblem::create(rows, {127, 16, 100, 1024});
    ExpressionGrammar powerGrammar;
    powerGrammar.operators = {ExpressionKind::Powi, ExpressionKind::NegativePowi};
    powerGrammar.exponents = {2};
    powerGrammar.negativeExponents = {3};
    ExpressionVariation powerVariation(problem, powerGrammar);
    const auto variable = Expression::variable(0, 1, problem->limits());
    const auto positivePower = Expression::integerPower(variable, 2, problem->limits());
    const auto negativePower = Expression::integerPower(variable, -3, problem->limits());
    const auto wrongPositivePower = Expression::integerPower(variable, 3, problem->limits());
    const auto wrongNegativePower = Expression::integerPower(variable, -2, problem->limits());
    check(powerVariation.grammarAccepts(positivePower), "configured positive power rejected");
    check(powerVariation.grammarAccepts(negativePower), "configured negative power rejected");
    check(!powerVariation.grammarAccepts(wrongPositivePower),
          "unconfigured positive power accepted");
    check(!powerVariation.grammarAccepts(wrongNegativePower),
          "unconfigured negative power accepted");
    check(
        powerVariation.initializeFrom(positivePower).expression().sameRepresentation(positivePower),
        "positive power failed seeded initialization");
    check(
        powerVariation.initializeFrom(negativePower).expression().sameRepresentation(negativePower),
        "negative power failed seeded initialization");
    ExpressionGrammar generalPowerGrammar;
    generalPowerGrammar.operators = {ExpressionKind::Pow};
    ExpressionVariation generalPowerVariation(problem, generalPowerGrammar);
    const auto constantExponentPower =
        Expression::binary(ExpressionKind::Pow, variable,
                           Expression::constant(2, 1, problem->limits()), problem->limits());
    const auto variableExponentPower =
        Expression::binary(ExpressionKind::Pow, variable, variable, problem->limits());
    check(generalPowerVariation.grammarAccepts(constantExponentPower),
          "allowed constant general-power exponent rejected");
    check(!generalPowerVariation.grammarAccepts(variableExponentPower),
          "variable general-power exponent accepted");
    const auto rejectsSeed = [](ExpressionVariation& variation, const Expression& expression) {
        try {
            (void)variation.initializeFrom(expression);
            return false;
        } catch (const std::invalid_argument&) {
            return true;
        } catch (const std::length_error&) {
            return true;
        }
    };
    check(rejectsSeed(powerVariation, Expression::variable(1, 2, problem->limits())),
          "seed with a mismatched input schema was accepted");
    check(rejectsSeed(powerVariation,
                      Expression::unary(ExpressionKind::Log, variable, problem->limits())),
          "seed with a disallowed operator was accepted");
    check(rejectsSeed(powerVariation, Expression::constant(101, 1, {127, 16, 200, 1024})),
          "seed outside the constant bound was accepted");
    check(rejectsSeed(powerVariation, wrongPositivePower) &&
              rejectsSeed(powerVariation, wrongNegativePower),
          "seed with an unconfigured integer exponent was accepted");
    auto smallLimitProblem = RegressionProblem::create(rows, {2, 16, 100, 1024});
    ExpressionVariation smallLimitVariation(smallLimitProblem, powerGrammar);
    check(rejectsSeed(smallLimitVariation, Expression::binary(ExpressionKind::Add, variable,
                                                              variable, problem->limits())),
          "seed outside the node limit was accepted");
    SymbolicRegressionConfig cfg;
    cfg.population = 8;
    cfg.elites = 1;
    cfg.maxGenerationAttempts = 3;
    cfg.maxEvaluations = 32;
    cfg.grammar.operators = {ExpressionKind::Add, ExpressionKind::Subtract,
                             ExpressionKind::Multiply, ExpressionKind::Divide,
                             ExpressionKind::Powi};
    cfg.grammar.constants = {-1, 0, 1};
    cfg.grammar.exponents = {0, 1, 2, 3};
    RationalConfig rational;
    rational.maximumNumeratorDegree = 1;
    rational.maximumDenominatorDegree = 1;
    rational.maximumParameters = 3;
    rational.maximumAbsoluteCoefficient = 10;
    rational.complexityWeight = 0;
    cfg.initialExpressionSlots = 2;
    cfg.maximumInitializerWorkUnits = 50'000'000;
    RandomContext hybridRandom(19);
    const auto hybrid = symbolicRegression(problem, cfg, hybridRandom, {},
                                           rationalInitialExpressionProvider(rational));
    check(hybrid.best.has_value(), "hybrid returned no model");
    check(hybrid.rawInitialExpressions.size() == cfg.population, "wrong initial population size");
    check(hybrid.variation.initializations == cfg.population,
          "seeded slots were omitted from initialization accounting");
    check(hybrid.initializerWorkUnits > 0 &&
              hybrid.initializerWorkUnits <= cfg.maximumInitializerWorkUnits,
          "initializer work not bounded/reported");
    check(hybrid.candidateEvaluations >= cfg.population,
          "prepared candidates not charged to candidate budget");
    check(hybrid.rawInitialExpressions.front().find('/') != std::string::npos,
          "rational expression missing from reserved slot");

    // A selected, fully scored rational model survives later family exhaustion
    // and is offered to the ordinary public search as one reserved candidate.
    std::vector<RegressionRow> linearRows;
    for (int i = 0; i < 11; ++i) {
        const double x = -1.0 + 0.2 * static_cast<double>(i);
        linearRows.push_back({{x}, 1.0 + 2.0 * x});
    }
    auto linearProblem = RegressionProblem::create(linearRows, {127, 16, 100, 1024});
    RationalConfig limitedRational;
    limitedRational.maximumNumeratorDegree = 3;
    limitedRational.maximumDenominatorDegree = 0;
    limitedRational.maximumParameters = 4;
    limitedRational.maximumAbsoluteCoefficient = 10;
    const auto limitedProvider = rationalInitialExpressionProvider(limitedRational);
    std::vector<RationalObservation> limitedObservations;
    for (const auto& row : linearRows)
        limitedObservations.push_back({row.inputs[0], row.target});
    auto limitedFitConfig = limitedRational;
    limitedFitConfig.expressionLimits = linearProblem->limits();
    limitedFitConfig.maximumLinearAlgebraOperations =
        std::min<std::size_t>(limitedFitConfig.maximumLinearAlgebraOperations, 300);
    limitedFitConfig.maximumArithmeticOperations =
        std::min<std::size_t>(limitedFitConfig.maximumArithmeticOperations, 300);
    const auto limitedFit = fitRationalFunction(limitedObservations, limitedFitConfig);
    check(limitedFit.status == RationalStatus::ResourceLimit && limitedFit.selected.has_value(),
          "direct-helper fixture has a completed model before resource exhaustion");
    for (const auto cap : {std::size_t{0}, std::size_t{1}, std::size_t{2}}) {
        const auto batch = rationalInitialExpressions(limitedFit, cap);
        const auto expectedCount = cap == 0 ? 0u : 1u;
        check(batch.expressions.size() == expectedCount && batch.status == "resource_limit" &&
                  batch.detail == "design operation allowance" && batch.workUnits == 253,
              "resource-limited direct helper respects expression cap and preserves accounting");
        if (cap > 0)
            check(batch.expressions.front().sameRepresentation(
                      limitedFit.models[*limitedFit.selected].expression),
                  "positive cap returns the fitter-selected model");
    }
    const auto offered = limitedProvider(*linearProblem, 2, 300);
    check(offered.status == "resource_limit" && offered.detail == "design operation allowance" &&
              offered.expressions.size() == 1 &&
              offered.expressions.front().toString() == "((1.0 + (2.0 * x0)) / 1.0)" &&
              offered.workUnits == 253,
          "best completed model is offered with original resource stop and charge");

    auto ordinaryArithmetic = cfg;
    ordinaryArithmetic.population = 4;
    ordinaryArithmetic.elites = 1;
    ordinaryArithmetic.maxGenerationAttempts = 1;
    ordinaryArithmetic.maxEvaluations = 4;
    ordinaryArithmetic.maxTrainingLossAttempts = 4;
    ordinaryArithmetic.initialExpressionSlots = 1;
    ordinaryArithmetic.maximumInitializerWorkUnits = 300;
    ordinaryArithmetic.grammar.operators = {ExpressionKind::Add, ExpressionKind::Multiply,
                                            ExpressionKind::Divide};
    ordinaryArithmetic.grammar.constants = {1, 2};
    ordinaryArithmetic.grammar.initialMaxDepth = 1;
    RandomContext limitedSearchRandom(41);
    const auto limitedSearch =
        symbolicRegression(linearProblem, ordinaryArithmetic, limitedSearchRandom, {},
                           rationalInitialExpressionProvider(limitedRational));
    const auto seededPosition = std::find(limitedSearch.preparedInitialExpressions.begin(),
                                          limitedSearch.preparedInitialExpressions.end(),
                                          offered.expressions.front().toString());
    const auto seededIndex =
        static_cast<std::size_t>(seededPosition - limitedSearch.preparedInitialExpressions.begin());
    check(limitedSearch.initializerStatus == "resource_limit" &&
              limitedSearch.initializerDetail == "design operation allowance" &&
              limitedSearch.initializerWorkUnits == 253 &&
              limitedSearch.rawInitialExpressions.size() == ordinaryArithmetic.population &&
              limitedSearch.rawInitialExpressions.front() ==
                  offered.expressions.front().toString() &&
              limitedSearch.preparedInitialExpressions.size() == ordinaryArithmetic.population &&
              seededPosition != limitedSearch.preparedInitialExpressions.end() &&
              limitedSearch.preparedInitialFitness[seededIndex].state() == FitnessState::Valid &&
              limitedSearch.preparedInitialFitness[seededIndex].score() <= 1e-28 &&
              limitedSearch.best &&
              limitedSearch.best->expression().sameRepresentation(offered.expressions.front()) &&
              limitedSearch.candidateEvaluations == ordinaryArithmetic.population,
          "ordinary public search admits and scores the ResourceLimit initializer model");

    const auto noCompleted = rationalInitialExpressionProvider([&] {
        auto c = limitedRational;
        c.maximumArithmeticOperations = 1;
        return c;
    }())(*linearProblem, 2, 1);
    check(noCompleted.status == "resource_limit" && noCompleted.expressions.empty() &&
              noCompleted.workUnits == 0,
          "exhaustion before a valid model offers no initializer candidate");

    std::vector<RegressionRow> overflowRows{{{-1e160}, 1}, {{0}, 1}, {{1e160}, 1}};
    auto overflowProblem = RegressionProblem::create(overflowRows, {127, 16, 100, 1024});
    RationalConfig invalidAfterModel;
    invalidAfterModel.maximumNumeratorDegree = 2;
    invalidAfterModel.maximumDenominatorDegree = 0;
    invalidAfterModel.maximumAbsoluteCoefficient = 10;
    const auto invalidBatch =
        rationalInitialExpressionProvider(invalidAfterModel)(*overflowProblem, 2, 50'000'000);
    check(invalidBatch.status == "invalid_input" && invalidBatch.detail == "power basis overflow" &&
              invalidBatch.expressions.empty() && invalidBatch.workUnits > 0,
          "InvalidInput with inspectable models does not offer a selected initializer");

    auto noDivision = ordinaryArithmetic;
    noDivision.grammar.operators = {ExpressionKind::Add, ExpressionKind::Multiply};
    RandomContext rejectedInitializerRandom(41);
    bool resourceModelRejectedByGrammar = false;
    try {
        (void)symbolicRegression(linearProblem, noDivision, rejectedInitializerRandom, {},
                                 rationalInitialExpressionProvider(limitedRational));
    } catch (const std::invalid_argument&) {
        resourceModelRejectedByGrammar = true;
    }
    check(resourceModelRejectedByGrammar,
          "ResourceLimit initializer is rejected when it violates the search grammar");

    auto bad = cfg;
    bad.grammar.operators = {ExpressionKind::Add, ExpressionKind::Multiply};
    RandomContext invalidRandom(19);
    bool rejected = false;
    try {
        (void)symbolicRegression(problem, bad, invalidRandom, {},
                                 rationalInitialExpressionProvider(rational));
    } catch (const std::invalid_argument&) {
        rejected = true;
    }
    check(rejected, "out-of-grammar initializer was accepted");
    auto oversized = cfg;
    oversized.initialExpressionSlots = 3;
    RandomContext oversizedRandom(21);
    rejected = false;
    try {
        (void)symbolicRegression(problem, oversized, oversizedRandom, {},
                                 rationalInitialExpressionProvider(rational));
    } catch (const std::invalid_argument&) {
        rejected = true;
    }
    check(rejected, "initializer reserved more than the bounded population fraction");
    auto zeroWork = [](const RegressionProblem&, std::size_t, std::uint64_t) {
        InitialExpressionBatch batch;
        batch.expressions.push_back(Expression::variable(0, 1));
        return batch;
    };
    RandomContext noWorkRandom(20);
    rejected = false;
    try {
        (void)symbolicRegression(problem, cfg, noWorkRandom, {}, zeroWork);
    } catch (const std::invalid_argument&) {
        rejected = true;
    }
    check(rejected, "unaccounted initializer work was accepted");
    RandomContext repeatRandom(19);
    const auto repeat = symbolicRegression(problem, cfg, repeatRandom, {},
                                           rationalInitialExpressionProvider(rational));
    check(repeat.best && repeat.best->text() == hybrid.best->text() &&
              repeat.candidateEvaluations == hybrid.candidateEvaluations &&
              repeat.initializerWorkUnits == hybrid.initializerWorkUnits &&
              repeatRandom.engine() == hybridRandom.engine(),
          "enabled initializer path is not reproducible");
    auto reusedProvider = rationalInitialExpressionProvider(rational);
    const auto lowAllowance = reusedProvider(*problem, 2, 50'000);
    const auto highAllowance = reusedProvider(*problem, 2, 50'000'000);
    const auto freshHighAllowance =
        rationalInitialExpressionProvider(rational)(*problem, 2, 50'000'000);
    check(!lowAllowance.expressions.empty(), "low-budget provider call returned no fit");
    check(highAllowance.status == freshHighAllowance.status &&
              highAllowance.detail == freshHighAllowance.detail &&
              highAllowance.workUnits == freshHighAllowance.workUnits &&
              highAllowance.expressions.size() == freshHighAllowance.expressions.size(),
          "provider budget leaked across invocations");
    for (std::size_t i = 0; i < highAllowance.expressions.size(); ++i)
        check(highAllowance.expressions[i].toString() ==
                  freshHighAllowance.expressions[i].toString(),
              "provider result changed after low-budget invocation");
    auto cannotInitialize = cfg;
    cannotInitialize.maxEvaluations = cannotInitialize.population - 1;
    bool providerCalled = false;
    auto observeProvider = [&](const RegressionProblem&, std::size_t, std::uint64_t) {
        providerCalled = true;
        return InitialExpressionBatch{};
    };
    RandomContext noAdmissionRandom(19);
    const auto noAdmission =
        symbolicRegression(problem, cannotInitialize, noAdmissionRandom, {}, observeProvider);
    check(noAdmission.stoppingReason == SearchStop::EvaluationBudget && !providerCalled,
          "provider ran without budget to admit initialization");
    auto throwsProvider = [](const RegressionProblem&, std::size_t,
                             std::uint64_t) -> InitialExpressionBatch {
        throw std::runtime_error("provider failure");
    };
    RandomContext providerFailureRandom(19);
    bool providerFailurePropagated = false;
    try {
        (void)symbolicRegression(problem, cfg, providerFailureRandom, {}, throwsProvider);
    } catch (const std::runtime_error& error) {
        providerFailurePropagated = std::string(error.what()) == "provider failure";
    }
    check(providerFailurePropagated, "initializer failure was not propagated to the caller");
    auto ordinary = cfg;
    ordinary.initialExpressionSlots = 0;
    ordinary.maximumInitializerWorkUnits = 0;
    RandomContext a(33), b(33);
    const auto x = symbolicRegression(problem, ordinary, a),
               y = symbolicRegression(problem, ordinary, b, {}, {});
    check(x.best && y.best && x.best->text() == y.best->text() &&
              x.candidateEvaluations == y.candidateEvaluations,
          "disabled initializer changed ordinary outputs");
    check(a.engine() == b.engine(), "disabled initializer changed RNG draw order");
    std::cout << "rational symbolic initializer contracts passed\n";
}
