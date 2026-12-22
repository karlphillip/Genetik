#include <ConstructiveInitializer.hpp>

#include <cmath>
#include <future>
#include <iostream>


namespace {
std::vector<RegressionRow> logRadicalRows(std::uint64_t datasetSeed) {
    std::mt19937_64 parameterGen(datasetSeed ^ 0x9e3779b97f4a7c15ULL);
    std::uniform_real_distribution<double> coefficient(0.3, 0.9);
    const double a = coefficient(parameterGen), b = coefficient(parameterGen),
                 c = coefficient(parameterGen);
    std::mt19937_64 g(datasetSeed + 0x10000);
    const unsigned mode = static_cast<unsigned>((datasetSeed + 0x10000) % 3);
    std::vector<RegressionRow> result;
    result.reserve(128);
    for (std::size_t i = 0; i < 128; ++i) {
        std::vector<double> x(2);
        for (auto& value : x) {
            std::uniform_real_distribution<double> uniform(0.15, 1.6);
            value = uniform(g);
            if (mode == 1) {
                value = 0.5 * (uniform(g) + uniform(g));
            } else if (mode == 2) {
                std::normal_distribution<double> normal((0.15 + 1.6) / 2, (1.6 - 0.15) / 5);
                value = std::clamp(normal(g), 0.15, 1.6);
            }
        }
        result.push_back({x, a * std::log(x[0] + 1.1) + b * std::sqrt(x[1] + 1.2) + c});
    }
    return result;
}

bool qualifiesLogRadicalFixture(std::uint64_t seed, std::size_t* workspaceBytes = nullptr,
                                bool verifyProvider = true) {
    const auto observations = logRadicalRows(seed);
    const auto regression = RegressionProblem::create(observations, {31, 8, 2});
    ExpressionGrammar configured;
    configured.operators = {ExpressionKind::Add, ExpressionKind::Subtract, ExpressionKind::Multiply,
                            ExpressionKind::Divide, ExpressionKind::Sin, ExpressionKind::Cos,
                            ExpressionKind::Exp, ExpressionKind::Log, ExpressionKind::Sqrt};
    configured.initialMaxDepth = 5;
    ConstructiveInitializerConfig options;
    options.seed = seed ^ 0x719f4c27ULL;
    const auto built = genetik_constructive_detail::buildJointCandidates(
        *regression, configured, options.seed, 2, options);
    if (workspaceBytes)
        *workspaceBytes = built.stats.estimatedWorkspaceBytes;
    if (built.batch.status != "bounded_pair_sampling" || built.batch.expressions.size() != 2 ||
        built.batch.workUnits > options.maximumWorkUnits ||
        built.stats.estimatedWorkspaceBytes >= options.maximumFeatureBytes)
        return false;
    if (!verifyProvider)
        return true;
    const auto provider = constructiveInitialExpressionProvider(configured, options);
    const auto batch = provider(*regression, 2, options.maximumWorkUnits);
    return batch.status == "bounded_pair_sampling" && batch.expressions.size() == 2 &&
           batch.workUnits <= options.maximumWorkUnits &&
           built.batch.expressions[0].toString() == batch.expressions[0].toString() &&
           built.batch.expressions[1].toString() == batch.expressions[1].toString();
}
} // namespace

int main() {
    const ExpressionLimits limits{31, 6, 2};
    std::vector<RegressionRow> rows;
    rows.reserve(64);
    for (std::size_t i = 0; i < 64; ++i) {
        const double x = -1.5 + 3.0 * i / 63.0;
        const double z = -1.0 + 2.0 * ((i * 37) % 64) / 63.0;
        rows.push_back({{x, z}, std::sin(x * z) + 0.4 * x - 0.2 * z});
    }
    auto problem = RegressionProblem::create(rows, limits);
    ExpressionGrammar grammar;
    grammar.operators = {ExpressionKind::Add, ExpressionKind::Subtract, ExpressionKind::Multiply,
                         ExpressionKind::Sin, ExpressionKind::Cos};
    grammar.initialMaxDepth = 5;

    ConstructiveInitializerConfig initializerConfig;
    initializerConfig.seed = 12345;
    auto provider = constructiveInitialExpressionProvider(grammar, initializerConfig);
    const auto first = provider(*problem, 2, initializerConfig.maximumWorkUnits);
    const auto repeat = provider(*problem, 2, initializerConfig.maximumWorkUnits);
    if (first.status != "success" || first.expressions.empty() || first.expressions.size() > 2 ||
        first.workUnits == 0 || first.workUnits > initializerConfig.maximumWorkUnits)
        return 1;
    if (first.workUnits != repeat.workUnits || first.status != repeat.status ||
        first.expressions.size() != repeat.expressions.size())
        return 2;
    auto concurrentA = std::async(std::launch::async, [&] {
        return provider(*problem, 2, initializerConfig.maximumWorkUnits);
    });
    auto concurrentB = std::async(std::launch::async, [&] {
        return provider(*problem, 2, initializerConfig.maximumWorkUnits);
    });
    const auto parallelA = concurrentA.get();
    const auto parallelB = concurrentB.get();
    if (parallelA.workUnits != parallelB.workUnits ||
        parallelA.expressions.size() != parallelB.expressions.size())
        return 8;
    for (std::size_t i = 0; i < parallelA.expressions.size(); ++i)
        if (parallelA.expressions[i].toString() != parallelB.expressions[i].toString())
            return 9;
    for (std::size_t i = 0; i < first.expressions.size(); ++i) {
        const auto& expression = first.expressions[i];
        if (expression.toString() != repeat.expressions[i].toString() ||
            expression.nodeCount() > limits.maxNodes || expression.depth() > limits.maxDepth)
            return 3;
        for (const auto& row : rows) {
            const auto value = expression.evaluate(row.inputs);
            if (!value.valid() || !std::isfinite(value.value()))
                return 4;
        }
    }

    const auto exhausted = provider(*problem, 2, 1);
    if (!exhausted.expressions.empty() || exhausted.workUnits > 1 ||
        exhausted.status != "resource_limit")
        return 5;

    bool invalidRejected = false;
    try {
        auto invalid = initializerConfig;
        invalid.maximumFeatureNodes = 7;
        (void)constructiveInitialExpressionProvider(grammar, invalid);
    } catch (const std::invalid_argument&) {
        invalidRejected = true;
    }
    if (!invalidRejected)
        return 6;

    auto unsupportedGrammar = grammar;
    unsupportedGrammar.operators.erase(std::remove(unsupportedGrammar.operators.begin(),
                                                   unsupportedGrammar.operators.end(),
                                                   ExpressionKind::Multiply),
                                       unsupportedGrammar.operators.end());
    const auto unsupportedProvider =
        constructiveInitialExpressionProvider(unsupportedGrammar, initializerConfig);
    const auto unsupported = unsupportedProvider(*problem, 2, initializerConfig.maximumWorkUnits);
    if (!unsupported.expressions.empty() || unsupported.status != "unsupported_grammar")
        return 10;

    SymbolicRegressionConfig search;
    search.population = 8;
    search.elites = 1;
    search.maxGenerationAttempts = 2;
    search.maxEvaluations = 24;
    search.maxTrainingLossAttempts = 256;
    search.grammar = grammar;
    search.initialExpressionSlots = 2;
    search.maximumInitializerWorkUnits = initializerConfig.maximumWorkUnits;
    RandomContext random(9876);
    const auto result = symbolicRegression(problem, search, random, {}, provider);
    if (!result.best || result.best->fitnessState() != FitnessState::Valid ||
        !std::isfinite(result.best->fitness()))
        return 7;

    // The feature enumerator includes every configured negative integer
    // exponent in its pre-allocation count (3 terminals + 8 * 3 powered terms).
    auto negativeGrammar = grammar;
    negativeGrammar.operators = {ExpressionKind::Add, ExpressionKind::Multiply,
                                 ExpressionKind::NegativePowi};
    negativeGrammar.constants = {1.0};
    negativeGrammar.negativeExponents = {1, 2, 3, 4, 5, 6, 7, 8};
    const auto negativeCounts = genetik_constructive_detail::nodesBySize(
        negativeGrammar, 2, 2, genetik_constructive_detail::kFeatureDepth);
    if (negativeCounts.size() != 2 || negativeCounts[0] != 3 || negativeCounts[1] != 24)
        return 11;
    auto boundedEnumeration = initializerConfig;
    boundedEnumeration.maximumFeatureNodes = 2;
    boundedEnumeration.maximumEnumeratedFeatures = 6;
    const auto boundedProvider =
        constructiveInitialExpressionProvider(negativeGrammar, boundedEnumeration);
    const auto bounded = boundedProvider(*problem, 2, boundedEnumeration.maximumWorkUnits);
    if (bounded.status != "resource_limit" || !bounded.expressions.empty())
        return 12;

    // Exercise the previously under-accounted default-grammar path. Its
    // constructor must stop at preflight and return the documented fallback.
    auto twoVariableRows = rows;
    auto twoVariableProblem = RegressionProblem::create(twoVariableRows, limits);
    ConstructiveInitializerConfig capped;
    capped.maximumWorkUnits = 3'100'000;
    const auto cappedProvider = constructiveInitialExpressionProvider(ExpressionGrammar{}, capped);
    InitialExpressionBatch cappedBatch;
    try {
        cappedBatch = cappedProvider(*twoVariableProblem, 2, capped.maximumWorkUnits);
    } catch (...) {
        return 13;
    }
    if (cappedBatch.status != "resource_limit" || !cappedBatch.expressions.empty() ||
        cappedBatch.workUnits > capped.maximumWorkUnits)
        return 14;

    // A wide beam still obeys the bounded workspace preflight. The narrowed
    // fit estimate may now allow this smaller fixture to complete, but the
    // reported work must stay within the configured allowance either way.
    ExpressionGrammar beamGrammar;
    beamGrammar.operators = {ExpressionKind::Add, ExpressionKind::Multiply};
    beamGrammar.constants = {1.0};
    ConstructiveInitializerConfig beamCapped;
    beamCapped.maximumFeatureNodes = 3;
    beamCapped.maximumFeaturePool = 32;
    beamCapped.retainedProducts = 8;
    beamCapped.beamWidth = 64;
    beamCapped.maximumEnumeratedFeatures = 1'000;
    beamCapped.maximumPairCandidates = 1'000;
    beamCapped.maximumFeatureBytes = 1 * 1024 * 1024;
    const auto beamProvider = constructiveInitialExpressionProvider(beamGrammar, beamCapped);
    const auto beamLimited = beamProvider(*problem, 2, beamCapped.maximumWorkUnits);
    if (beamLimited.status != "resource_limit" || !beamLimited.expressions.empty())
        return 22;
    auto workCappedBeam = beamCapped;
    workCappedBeam.maximumFeatureBytes = 64 * 1024 * 1024;
    workCappedBeam.maximumWorkUnits = 50'000'000;
    const auto workCappedProvider =
        constructiveInitialExpressionProvider(beamGrammar, workCappedBeam);
    const auto workLimited = workCappedProvider(*problem, 2, workCappedBeam.maximumWorkUnits);
    if (workLimited.workUnits > workCappedBeam.maximumWorkUnits ||
        (workLimited.status != "success" && workLimited.status != "resource_limit"))
        return 23;

    // Product insertion must not grow the live Feature array past the
    // configured workspace ceiling while base predictions remain live.
    std::vector<RegressionRow> fourVariableRows;
    fourVariableRows.reserve(195);
    for (std::size_t i = 0; i < 195; ++i) {
        const auto unit = [i](std::size_t multiplier) {
            return -0.75 + 1.5 * static_cast<double>((i * multiplier) % 197) / 196.0;
        };
        const double x0 = unit(31), x1 = unit(47), x2 = unit(71), x3 = unit(89);
        fourVariableRows.push_back({{x0, x1, x2, x3}, std::sin(x0 * x1) + std::cos(x2 - x3)});
    }
    const auto fourVariableProblem = RegressionProblem::create(fourVariableRows, limits);
    ConstructiveInitializerConfig fourVariableConfig;
    fourVariableConfig.maximumFeatureBytes = 64 * 1024 * 1024;
    const auto fourVariableProvider =
        constructiveInitialExpressionProvider(ExpressionGrammar{}, fourVariableConfig);
    const auto fourVariableBatch =
        fourVariableProvider(*fourVariableProblem, 2, fourVariableConfig.maximumWorkUnits);
    const auto fourVariableBuilt = genetik_constructive_detail::buildJointCandidates(
        *fourVariableProblem, ExpressionGrammar{}, fourVariableConfig.seed, 2, fourVariableConfig);
    if (fourVariableBatch.workUnits > fourVariableConfig.maximumWorkUnits ||
        (fourVariableBatch.status != "success" &&
         fourVariableBatch.status != "bounded_pair_sampling" &&
         fourVariableBatch.status != "resource_limit") ||
        (fourVariableBuilt.batch.status != "resource_limit" &&
         fourVariableBuilt.stats.estimatedWorkspaceBytes > fourVariableConfig.maximumFeatureBytes))
        return 24;

    // Product features are part of the beam expansion scan, and a product
    // term may generate six scale placements times three intercept forms.
    // This boundary used to pass preflight (1,626,536) and later report
    // 1,699,110 work units, which made symbolicRegression throw.
    auto productBeamConfig = ConstructiveInitializerConfig{};
    productBeamConfig.maximumFeaturePool = 32;
    productBeamConfig.retainedProducts = 96;
    productBeamConfig.beamWidth = 1;
    productBeamConfig.maximumWorkUnits = 1'650'000;
    std::vector<RegressionRow> twoVariable128Rows;
    twoVariable128Rows.reserve(128);
    for (std::size_t i = 0; i < 128; ++i) {
        const double x = -1.5 + 3.0 * i / 127.0;
        const double y = -1.0 + 2.0 * ((i * 37) % 128) / 127.0;
        twoVariable128Rows.push_back({{x, y}, std::sin(x * y) + 0.4 * x - 0.2 * y});
    }
    const auto twoVariable128Problem = RegressionProblem::create(twoVariable128Rows, limits);
    auto productBeamProvider =
        constructiveInitialExpressionProvider(ExpressionGrammar{}, productBeamConfig);
    const auto productBeamBatch =
        productBeamProvider(*twoVariable128Problem, 2, productBeamConfig.maximumWorkUnits);
    if (productBeamBatch.status != "resource_limit" || !productBeamBatch.expressions.empty() ||
        productBeamBatch.workUnits > productBeamConfig.maximumWorkUnits)
        return 25;

    SymbolicRegressionConfig boundedPublicSearch;
    boundedPublicSearch.population = 8;
    boundedPublicSearch.elites = 1;
    boundedPublicSearch.maxGenerationAttempts = 2;
    boundedPublicSearch.maxEvaluations = 24;
    boundedPublicSearch.maxTrainingLossAttempts = 512;
    boundedPublicSearch.grammar = ExpressionGrammar{};
    boundedPublicSearch.initialExpressionSlots = 2;
    boundedPublicSearch.maximumInitializerWorkUnits = productBeamConfig.maximumWorkUnits;
    RandomContext boundedPublicRng(314159);
    const auto boundedPublicResult = symbolicRegression(twoVariable128Problem, boundedPublicSearch,
                                                        boundedPublicRng, {}, productBeamProvider);
    if (!boundedPublicResult.best || boundedPublicResult.initializerStatus != "resource_limit" ||
        boundedPublicResult.initializerWorkUnits > productBeamConfig.maximumWorkUnits)
        return 26;

    // Fitted coefficients and feature terminals obey the problem's actual
    // constant limit; the provider does not require the benchmark's 1.0.
    std::vector<RegressionRow> smallConstantRows;
    for (double x : {-1.0, -0.5, 0.5, 1.0})
        smallConstantRows.push_back({{x}, 0.1 * x + 0.1});
    const auto smallLimits = ExpressionLimits{15, 5, 0.5};
    const auto smallProblem = RegressionProblem::create(smallConstantRows, smallLimits);
    ExpressionGrammar smallGrammar;
    smallGrammar.operators = {ExpressionKind::Add, ExpressionKind::Multiply};
    smallGrammar.constants = {0.0, 0.1};
    ConstructiveInitializerConfig smallConfig;
    smallConfig.maximumFeatureNodes = 2;
    smallConfig.maximumFeaturePool = 12;
    smallConfig.retainedProducts = 8;
    smallConfig.beamWidth = 2;
    const auto smallProvider = constructiveInitialExpressionProvider(smallGrammar, smallConfig);
    InitialExpressionBatch smallBatch;
    try {
        smallBatch = smallProvider(*smallProblem, 4, smallConfig.maximumWorkUnits);
    } catch (...) {
        return 15;
    }
    if (smallBatch.status == "unsupported_grammar" ||
        std::any_of(smallBatch.expressions.begin(), smallBatch.expressions.end(),
                    [&](const auto& expression) {
                        return !genetik_constructive_detail::expressionAllowedBy(
                            expression, smallGrammar, smallLimits);
                    }))
        return 16;

    // These are the two recent log/radical input fixtures that used to exceed
    // the 64 MiB estimate by 68,640 and 6,368 bytes. Releasing only the obsolete
    // enumeration shell allows both without changing work, grammar, or RNG.
    std::size_t firstWorkspace = 0, secondWorkspace = 0;
    if (!qualifiesLogRadicalFixture(2026127101, &firstWorkspace) ||
        !qualifiesLogRadicalFixture(2026127102, &secondWorkspace, false) ||
        firstWorkspace >= 64 * 1024 * 1024 || secondWorkspace >= 64 * 1024 * 1024)
        return 27;

    // The estimate remains an enforced bound at its exact one-byte boundary.
    const auto boundaryRows = logRadicalRows(2026127101);
    const auto boundaryProblem = RegressionProblem::create(boundaryRows, {31, 8, 2});
    ExpressionGrammar boundaryGrammar;
    boundaryGrammar.operators = {ExpressionKind::Add, ExpressionKind::Subtract,
                                 ExpressionKind::Multiply, ExpressionKind::Divide,
                                 ExpressionKind::Sin, ExpressionKind::Cos, ExpressionKind::Exp,
                                 ExpressionKind::Log, ExpressionKind::Sqrt};
    boundaryGrammar.initialMaxDepth = 5;
    ConstructiveInitializerConfig boundaryConfig;
    boundaryConfig.seed = 2026127101 ^ 0x719f4c27ULL;
    if (firstWorkspace == 0)
        return 28;
    boundaryConfig.maximumFeatureBytes = firstWorkspace - 1;
    const auto boundaryProvider = constructiveInitialExpressionProvider(boundaryGrammar, boundaryConfig);
    const auto belowBoundary = boundaryProvider(*boundaryProblem, 2, boundaryConfig.maximumWorkUnits);
    if (belowBoundary.status != "resource_limit" || !belowBoundary.expressions.empty() ||
        belowBoundary.workUnits > boundaryConfig.maximumWorkUnits)
        return 29;

    SymbolicRegressionConfig logRadicalSearch;
    logRadicalSearch.population = 8;
    logRadicalSearch.elites = 1;
    logRadicalSearch.maxGenerationAttempts = 2;
    logRadicalSearch.maxEvaluations = 24;
    logRadicalSearch.maxTrainingLossAttempts = 512;
    logRadicalSearch.grammar = boundaryGrammar;
    logRadicalSearch.initialExpressionSlots = 2;
    logRadicalSearch.maximumInitializerWorkUnits = boundaryConfig.maximumWorkUnits;
    const auto logRadicalProvider = constructiveInitialExpressionProvider(boundaryGrammar,
                                                                          ConstructiveInitializerConfig{});
    RandomContext logRadicalRng(2026127101);
    const auto logRadicalResult = symbolicRegression(boundaryProblem, logRadicalSearch,
                                                     logRadicalRng, {}, logRadicalProvider);
    if (!logRadicalResult.best || logRadicalResult.initializerStatus != "bounded_pair_sampling" ||
        logRadicalResult.rawInitialExpressions.size() < 2)
        return 30;

    auto grammarCompliance = [](ExpressionGrammar configured, ExpressionLimits configuredLimits,
                                std::vector<RegressionRow> observations, std::size_t nodes) {
        const auto regression = RegressionProblem::create(observations, configuredLimits);
        ConstructiveInitializerConfig options;
        options.maximumFeatureNodes = nodes;
        options.maximumFeaturePool = 24;
        options.retainedProducts = 12;
        options.beamWidth = 2;
        options.maximumWorkUnits = 20'000'000;
        options.maximumFeatureBytes = 16 * 1024 * 1024;
        options.maximumPairCandidates = 10'000;
        options.maximumEnumeratedFeatures = 10'000;
        const auto candidateProvider = constructiveInitialExpressionProvider(configured, options);
        const auto batch = candidateProvider(*regression, 4, options.maximumWorkUnits);
        ExpressionVariation variation(regression, configured);
        const ExpressionLimits featureLimits{nodes, genetik_constructive_detail::kFeatureDepth,
                                             configuredLimits.maxAbsConstant,
                                             configuredLimits.maxArithmeticOperations};
        genetik_constructive_detail::FeatureFactory factory(regression->dimensions(), featureLimits,
                                                            configured);
        const auto templates = factory.enumerate(nodes, genetik_constructive_detail::kFeatureDepth);
        bool configuredPowerSeen = false;
        for (const auto& expression : templates) {
            if (!variation.grammarAccepts(expression))
                return false;
            for (const auto& node : expression.nodes())
                configuredPowerSeen |= node.kind() == ExpressionKind::Pow ||
                                       node.kind() == ExpressionKind::Powi ||
                                       node.kind() == ExpressionKind::NegativePowi;
        }
        const bool powerConfigured =
            std::any_of(configured.operators.begin(), configured.operators.end(), [](auto kind) {
                return kind == ExpressionKind::Pow || kind == ExpressionKind::Powi ||
                       kind == ExpressionKind::NegativePowi;
            });
        if (powerConfigured && !configuredPowerSeen)
            return false;
        for (const auto& expression : batch.expressions)
            if (!variation.grammarAccepts(expression) ||
                expression.nodeCount() > configuredLimits.maxNodes ||
                expression.depth() > configuredLimits.maxDepth)
                return false;
        return batch.status != "unsupported_grammar";
    };
    std::vector<RegressionRow> positiveRows;
    for (double x : {0.2, 0.4, 0.7, 1.0, 1.3, 1.7})
        positiveRows.push_back({{x, x + 0.1}, std::sqrt(x) + 0.2 * (x + 0.1)});
    auto powerGrammar = ExpressionGrammar{};
    powerGrammar.operators = {ExpressionKind::Add, ExpressionKind::Multiply, ExpressionKind::Pow};
    powerGrammar.realExponents = {0.5};
    powerGrammar.constants = {0.0, 0.1};
    if (!grammarCompliance(powerGrammar, {15, 5, 0.5}, positiveRows, 3))
        return 17;
    powerGrammar.powerExponentsAreConstants = false;
    powerGrammar.realExponents = {0.5, 1.0, 2.0};
    powerGrammar.constants = {-2.0, -1.0, 0.0, 1.0, 2.0};
    if (!grammarCompliance(powerGrammar, limits, positiveRows, 3))
        return 18;
    auto integerGrammar = ExpressionGrammar{};
    integerGrammar.operators = {ExpressionKind::Add, ExpressionKind::Multiply,
                                ExpressionKind::Powi};
    integerGrammar.exponents = {2};
    if (!grammarCompliance(integerGrammar, limits, positiveRows, 2))
        return 19;
    auto negativePowerGrammar = ExpressionGrammar{};
    negativePowerGrammar.operators = {ExpressionKind::Add, ExpressionKind::Multiply,
                                      ExpressionKind::NegativePowi};
    negativePowerGrammar.negativeExponents = {1};
    if (!grammarCompliance(negativePowerGrammar, limits, positiveRows, 2))
        return 20;
    auto restrictedGrammar = ExpressionGrammar{};
    restrictedGrammar.operators = {ExpressionKind::Add, ExpressionKind::Multiply};
    if (!grammarCompliance(restrictedGrammar, limits, positiveRows, 2))
        return 21;
    return 0;
}
