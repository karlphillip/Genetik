#include <SymbolicRegression.hpp>
#include "../examples/RegressionWorkflow.hpp"
#include <array>
#include <cfenv>
#include <set>

using K=ExpressionKind;
using N=ExpressionNode;
static void check(bool ok,const char* message){if(!ok)throw std::runtime_error(message);}
template<class E,class F>static void throws(F f){bool caught=false;try{f();}catch(const E&){caught=true;}check(caught,"expected exception");}
static Expression c(double x){return Expression::constant(x);}
static Expression div(const Expression&a,const Expression&b){return Expression::binary(K::Divide,a,b);}
static Expression log(const Expression&a){return Expression::unary(K::Log,a);}
static Expression mul(const Expression&a,const Expression&b){return Expression::binary(K::Multiply,a,b);}
static double value(const Expression&e){const auto result=e.evaluate({});check(result.valid(),"expected finite result");return result.value();}
static void arithmetic() {
    check(value(div(c(9),c(3)))==3 && value(div(c(3),c(9)))==1./3,"division operand order");
    const auto a=div(div(c(8),c(4)),c(2)),b=div(c(8),div(c(4),c(2)));
    check(value(a)==1 && value(b)==4 && a.toString()=="((8.0 / 4.0) / 2.0)" && b.toString()=="(8.0 / (4.0 / 2.0))","division grouping");
    for(double zero:{0.,-0.})for(double numerator:{0.,-0.,1.}) {
        std::feclearexcept(FE_ALL_EXCEPT);
        const auto result=div(c(numerator),c(zero)).evaluate({});
        check(!result.valid() && result.failedNode()==2,"either signed-zero denominator is invalid");
        check((std::fetestexcept(FE_DIVBYZERO|FE_INVALID))==0,"domain checked before division");
    }
    for(double numerator:{0.,-0.})for(double denominator:{2.,-2.}) {
        const double result=value(div(c(numerator),c(denominator)));
        check(result==0 && std::signbit(result)==(std::signbit(numerator)!=std::signbit(denominator)),"signed-zero numerator result signs");
    }
    const auto tiny=std::numeric_limits<double>::denorm_min();
    const auto normal=std::numeric_limits<double>::min();
    const auto huge=std::numeric_limits<double>::max();
    check(value(div(c(tiny),c(tiny)))==1,"native division permits a nonzero subnormal denominator");
    check(value(div(c(normal),c(2)))==std::ldexp(1.,-1023),"finite subnormal quotient");
    const auto positiveZero=div(c(tiny),c(2)),negativeZero=div(c(-tiny),c(2));
    check(value(positiveZero)==0 && !std::signbit(value(positiveZero)) && value(negativeZero)==0 && std::signbit(value(negativeZero)),"finite signed-zero underflow is valid");
    check(!div(c(huge),c(.5)).evaluate({}).valid(),"quotient overflow invalid");
    check(value(log(c(1)))==0,"log one");
    check(std::abs(value(log(c(2)))-.69314718055994530942)<2e-15,"log two independent decimal reference");
    check(std::abs(value(log(c(tiny)))+744.44007192138121809)<2e-12,"positive subnormal log argument");
    check(std::abs(value(log(c(.5)))+.69314718055994530942)<2e-15,"positive argument below one gives negative logarithm");
    for(double argument:{0.,-0.,-1.}) {
        std::feclearexcept(FE_ALL_EXCEPT);
        check(!log(c(argument)).evaluate({}).valid(),"nonpositive log argument invalid");
        check((std::fetestexcept(FE_DIVBYZERO|FE_INVALID))==0,"domain checked before calling log");
    }
    const auto masked=mul(c(0),log(c(-1)));
    check(!masked.evaluate({}).valid() && masked.evaluate({}).failedNode()==2,"zero cannot mask invalid log child");
    const auto overflow=mul(c(huge),c(2));
    check(!div(overflow,c(2)).evaluate({}).valid() && !div(c(1),overflow).evaluate({}).valid(),"division cannot mask overflowing child");
    check(!log(positiveZero).evaluate({}).valid() && !div(c(1),negativeZero).evaluate({}).valid(),"parent independently rejects valid underflowed zero");
    check(log(c(-0.)).toString()=="log((-0.0))","export preserves signed zero and log domain");
    const auto x=Expression::variable(0);
    check(div(x,x).toString()=="(x0 / x0)" && !div(x,x).evaluate(std::array{0.}).valid(),"no x/x algebraic rewrite");
}
static Expression target() {
    const auto x=Expression::variable(0,2),y=Expression::variable(1,2);
    return Expression::binary(K::Add,log(x),div(y,x));
}
static void structure() {
    const auto expression=target();
    check(expression.nodeCount()==6 && expression.depth()==3 && expression.toString()=="(log(x0) + (x1 / x0))","six-node mixed arity fixture");
    check(std::abs(expression.evaluate(std::array{2.,4.}).value()-2.6931471805599453094)<2e-15,"mixed expression arithmetic");
    for(double x:{0.,-0.,-1.})check(!expression.evaluate(std::array{x,2.}).valid(),"constructed target domain probes have no fabricated labels");
    check(div(Expression::variable(1,2),Expression::variable(0,2)).evaluate(std::array{-2.,4.}).value()==-2,"negative nonzero denominator permitted without log");
    const auto nodes=expression.nodes();
    check(Expression(nodes,2,{6,3,8}).nodeCount()==6,"inclusive mixed node/depth limits");
    throws<std::length_error>([&]{Expression(nodes,2,{5,3,8});});
    throws<std::length_error>([&]{Expression(nodes,2,{6,2,8});});
    const auto x=Expression::variable(0,2),y=Expression::variable(1,2);
    check(Expression::unary(K::Log,x,{2,2}).nodeCount()==2,"two-node unary expression");
    throws<std::length_error>([&]{Expression::unary(K::Log,x,{1,2});});
    throws<std::length_error>([&]{Expression::unary(K::Log,x,{2,1});});
    check(Expression::unary(K::Log,x,{SIZE_MAX,SIZE_MAX}).depth()==2,"unary limits avoid overflow");
    throws<std::invalid_argument>([]{N::unary(K::Divide);});
    throws<std::invalid_argument>([]{N::binary(K::Log);});
    for(const std::vector<N>& malformed:{std::vector<N>{N::unary(K::Log)},
        {N::variable(0),N::binary(K::Divide)}, {N::variable(0),N::variable(1),N::unary(K::Log)},
        {N::variable(0),N::unary(K::Log),N::binary(K::Add)}})
        throws<std::invalid_argument>([&]{Expression(malformed,2);});
    check(expressionSubtree(expression,1)==std::pair<std::size_t,std::size_t>{0,2} &&
          expressionSubtree(expression,4)==std::pair<std::size_t,std::size_t>{2,5} &&
          expressionSubtree(expression,5)==std::pair<std::size_t,std::size_t>{0,6},"mixed subtree boundaries");
    const auto unaryReplaced=replaceExpressionSubtree(expression,1,y,{6,3,8});
    const auto binaryReplaced=replaceExpressionSubtree(expression,4,log(y),{6,3,8});
    const auto terminalReplaced=replaceExpressionSubtree(expression,0,div(x,y),{8,4,8});
    check(unaryReplaced && unaryReplaced->toString()=="(x1 + (x1 / x0))","unary-rooted replacement");
    check(binaryReplaced && binaryReplaced->toString()=="(log(x0) + log(x1))","binary-rooted replacement by unary");
    check(terminalReplaced && terminalReplaced->toString()=="(log((x0 / x1)) + (x1 / x0))","terminal-rooted replacement");
    check(!replaceExpressionSubtree(expression,0,log(log(x)),{31,4,8}),"replacement depth checked at destination");
    check(expression.toString()=="(log(x0) + (x1 / x0))","replacement preserves source");
    Expression copy=expression;
    throws<std::length_error>([&]{copy=Expression::unary(K::Log,expression,{6,3});});
    check(copy.toString()==expression.toString(),"failed unary construction preserves existing value");
    constexpr std::size_t levels=4096;
    std::vector<N> chain{N::constant(1)};
    for(std::size_t i=0;i<levels;++i)chain.push_back(N::unary(K::Log));
    const Expression deep(chain,0,{levels+1,levels+1});
    check(deep.depth()==levels+1 && deep.toString().size()==5*levels+3 && deep.evaluate({}).failedNode()==2,"bounded iterative unary-chain validation/export/evaluation");
    const Expression detached=deep;chain[0]=N::constant(-1);
    check(detached.nodes()[0].constantValue()==1,"unary values detach storage and copies");
}
static void variationAndLoss() {
    auto problem=RegressionProblem::create({{{1,2},2},{{2,1},1}},{31,6,8});
    ExpressionGrammar grammar;grammar.operators={K::Add,K::Subtract,K::Multiply,K::Divide,K::Log};
    grammar.continuousProbability=.5;
    ExpressionVariation variation(problem,grammar);
    RandomContext random(42);
    std::set<K> observed;
    for(int i=0;i<128;++i) {
        const auto parent=variation.initialize(random.engine()),other=variation.initialize(random.engine());
        auto a=parent,b=other;variation.crossover(parent,other,a,b,1,random.engine());
        const auto child=variation.mutation(a,1,random.engine());
        for(const auto* candidate:std::array<const ExpressionCandidate*,5>{&parent,&other,&a,&b,&child}) {
            const auto& e=candidate->expression();
            check(e.nodeCount()<=31 && e.depth()<=6 && e.variableCount()==2,"mixed-arity variation bounds");
            const auto tokens=e.nodes();const Expression verified(tokens,2,{31,6,8});
            check(verified.toString()==e.toString(),"all varied expressions validate as one tree");
            for(const auto& token:tokens)observed.insert(token.kind());
        }
    }
    check(observed.count(K::Log) && observed.count(K::Divide) && variation.statistics().mutationChanges && variation.statistics().crossoverChanges,"expanded operators actually generated and varied");
    grammar.operators={K::Log};grammar.constants.clear();grammar.continuousProbability=0;
    auto small=RegressionProblem::create({{{1},0}},{2,2,8});
    ExpressionVariation unaryOnly(small,grammar);
    bool sawUnary=false;
    for(int i=0;i<64;++i){const auto e=unaryOnly.initialize(random.engine()).expression();sawUnary|=e.nodeCount()==2;check(e.nodeCount()<=2 && e.depth()<=2,"feasible unary allocation with two-node budget");}
    check(sawUnary,"unary can use a two-node budget");
    ExpressionGrammar disabled;disabled.operators={K::Add,K::Subtract,K::Multiply};
    ExpressionVariation defaults(problem,disabled);
    for(int i=0;i<64;++i)for(const auto& n:defaults.initialize(random.engine()).expression().nodes())
        check(n.kind()!=K::Log && n.kind()!=K::Divide,"explicit old operator list excludes new operators");
    grammar.operators={K::Constant};throws<std::invalid_argument>([&]{ExpressionVariation bad(problem,grammar);});
    const auto partial=RegressionProblem::create({{{1},0},{{0},0},{{-1},0}},{31,6,8});
    const auto measured=partial->measure(log(Expression::variable(0)));
    check(measured.loss.state()==FitnessState::Invalid && !measured.maxAbsoluteError && measured.samplesAttempted==2,"late invalid training row invalidates full loss without partial favorable score");
    const auto report=regression_example::predictionReport(log(Expression::variable(0)),{{{1},0},{{0},0},{{-1},0}});
    check(report.rows==3 && report.invalid==2 && !report.maximum,"diagnostic invalid total inspects every row");
    // Legitimate linear labels, not labels of an undefined log target. Exercise the
    // SAME reporting path as the CLI with a constructed model, without GP discovery.
    const auto finalProblem=RegressionProblem::create({{{1},0},{{2},.6931471805599453}},{31,6,8});
    ExpressionCandidate finalized(log(Expression::variable(0)),finalProblem);finalized.calculateFitness();
    const auto savedLoss=finalized.evaluation(); const auto savedText=finalized.text();
    const auto evaluation=regression_example::evaluationReport(finalized.expression(),
        {{{1},0},{{0},-.6931471805599453},{{-1},-1.3862943611198906},{{2},.6931471805599453}});
    check(finalized.fitnessState()==FitnessState::Valid && evaluation.metrics.loss.state()==FitnessState::Invalid &&
          evaluation.metrics.samplesAttempted==2 && evaluation.predictions.rows==4 && evaluation.predictions.invalid==2 &&
          !evaluation.predictions.maximum && finalized.evaluation()==savedLoss && finalized.text()==savedText,
          "finalized training-valid expression retained while full evaluation loss is invalid and all invalid predictions counted");
    const auto selected=regression_example::selectOperators({"log","div"});
    check(selected==std::vector<K>{K::Log,K::Divide},"operator selection preserves requested order");
    for(const auto& names:std::vector<std::vector<std::string>>{{},{""},{"log","log"},{"protected_div"}})
        throws<std::invalid_argument>([&]{regression_example::selectOperators(names);});
    SymbolicRegressionConfig config;config.population=6;config.elites=1;config.maxGenerationAttempts=2;config.maxEvaluations=18;
    config.maxTrainingLossAttempts=128;config.fitting=ConstantFitConfig{};config.fitting->maxLossAttempts=4;
    config.grammar.operators={K::Add,K::Subtract,K::Multiply,K::Divide,K::Log};
    RandomContext first(8),second(8);
    const auto a=symbolicRegression(problem,config,first),b=symbolicRegression(problem,config,second);
    check(a.best && b.best && a.best->text()==b.best->text() && a.best->evaluation()==b.best->evaluation() &&
        a.trainingWork==b.trainingWork && a.variation==b.variation && a.candidateEvaluations==b.candidateEvaluations &&
        a.stoppingReason==b.stoppingReason && first.engine()==second.engine(),"short serial expanded search repeatability");
}
static void singleLegalCrossoverContracts() {
    using K = ExpressionKind;
    const auto x = Expression::variable(0);
    const auto large = Expression::binary(K::Add, Expression::binary(K::Add, x, x),
                                          Expression::binary(K::Add, x, x));
    const auto deep =
        Expression::unary(K::Log, Expression::unary(K::Log, Expression::binary(K::Add, x, x)));
    const auto medium =
        Expression::binary(K::Add, Expression::unary(K::Log, x), Expression::binary(K::Add, x, x));
    const auto rows = std::vector<RegressionRow>{{{1}, 1}, {{2}, 2}, {{3}, 3}};
    auto bounded = RegressionProblem::create(rows, {7, 4, 8});
    std::vector<Expression> fixtures{x, large, deep, medium};
    ExpressionGrammar generatedGrammar;
    generatedGrammar.initialMaxDepth = 4;
    ExpressionVariation generator(bounded, generatedGrammar);
    std::mt19937 generatedRng(771);
    for (int i = 0; i < 32; ++i)
        fixtures.push_back(generator.initialize(generatedRng).expression());

    // At a one-slot population tail the GA consumes only the first output.
    // Exercise both possible legal directions across deterministic draws.
    auto run = [](bool optIn, const ExpressionCandidate& f, const ExpressionCandidate& m,
                  unsigned seed) {
        ExpressionGrammar grammar;
        grammar.proposalLimit = 1;
        grammar.retainSingleLegalCrossoverChild = optIn;
        ExpressionVariation variation(f.problem(), grammar);
        std::mt19937 rng(seed);
        auto a = f, b = m;
        variation.crossover(f, m, a, b, 1.0f, rng);
        return std::tuple{a.text(), b.text(), variation.statistics(), rng};
    };
    bool sawBoth = false, sawLeftOnly = false, sawRightOnly = false, sawNeither = false;
    for (const auto& fexpr : fixtures)
        for (const auto& mexpr : fixtures)
            for (unsigned seed = 0;
                 seed < 64 && !(sawBoth && sawLeftOnly && sawRightOnly && sawNeither); ++seed) {
                ExpressionCandidate father(fexpr, bounded), mother(mexpr, bounded);
                std::mt19937 probe(seed);
                (void)std::uniform_real_distribution<float>(0, 1)(probe);
                const auto fr =
                    std::uniform_int_distribution<std::size_t>(0, fexpr.nodeCount() - 1)(probe);
                const auto mr =
                    std::uniform_int_distribution<std::size_t>(0, mexpr.nodeCount() - 1)(probe);
                const auto [fb, fe] = expressionSubtree(fexpr, fr);
                const auto [mb, me] = expressionSubtree(mexpr, mr);
                const auto fn = fexpr.nodes(), mn = mexpr.nodes();
                const Expression fs(std::span(fn.data() + fb, fe - fb), 1),
                    ms(std::span(mn.data() + mb, me - mb), 1);
                const auto expectedLeft = replaceExpressionSubtree(fexpr, fr, ms, {7, 4, 8});
                const auto expectedRight = replaceExpressionSubtree(mexpr, mr, fs, {7, 4, 8});
                const bool left = expectedLeft.has_value(), right = expectedRight.has_value();
                if (left && right)
                    sawBoth = true;
                if (left && !right)
                    sawLeftOnly = true;
                if (!left && right)
                    sawRightOnly = true;
                if (!left && !right)
                    sawNeither = true;
                if (left && right) {
                    ExpressionCandidate father(fexpr, bounded), mother(mexpr, bounded);
                    ExpressionGrammar bothGrammar;
                    bothGrammar.proposalLimit = 1;
                    bothGrammar.retainSingleLegalCrossoverChild = true;
                    ExpressionVariation bothVariation(bounded, bothGrammar);
                    std::mt19937 bothRng(seed);
                    auto a = father, b = mother;
                    bothVariation.crossover(father, mother, a, b, 1.0f, bothRng);
                    check(a.text() == expectedLeft->toString() &&
                              b.text() == expectedRight->toString() &&
                              bothVariation.statistics().crossoverFallbacks == 0,
                          "both-legal proposal inserts both children");
                    continue;
                }
                if (!left && !right)
                    continue;
                const auto [va, vb, vs, vr] = run(true, father, mother, seed);
                check(vs.crossoverProposals == 1, "one proposal charged in opt-in arm");
                check((left ? va == expectedLeft->toString() : va == father.text()) &&
                          (right ? vb == expectedRight->toString() : vb == mother.text()),
                      "exactly the legal direction is retained");
                (void)vr;
            }
    check(sawLeftOnly, "left-only legal proposal is retained");
    check(sawRightOnly, "right-only legal proposal is retained");
    check(sawBoth, "both-legal proposal preserves both directions");

    // Exercise a one-sided event through selection, mutation, population scoring,
    // and post-score ranking. The tagged legal child must receive credit from its
    // own score even when ranking reverses its insertion slot.
    bool sawReorderedScoredSingle = false;
    std::size_t auditFatherIndex = 0, auditMotherIndex = 0, auditChildPosition = 0;
    unsigned auditSeed = 0;
    double auditChildScore = 0, auditParentBest = 0;
    bool auditLeft = false;
    std::string auditFatherText, auditMotherText, auditChildText;
    const std::vector<std::array<double, 3>> auditTargets{
        {1, 1, 1}, {2, 2, 2}, {0, 0, 0}, {1, 2, 3}, {2, 4, 6}, {-1, -1, -1}, {1, 4, 9}, {0, 1, 2}};
    for (const auto& labels : auditTargets)
        for (std::size_t fi = 0; fi < fixtures.size(); ++fi)
            for (std::size_t mi = 0; mi < fixtures.size(); ++mi)
                for (unsigned seed = 0; seed < 256 && !sawReorderedScoredSingle; ++seed) {
                    const auto& fexpr = fixtures[fi];
                    const auto& mexpr = fixtures[mi];
                    auto auditProblem = RegressionProblem::create(
                        {{{1}, labels[0]}, {{2}, labels[1]}, {{3}, labels[2]}}, {7, 4, 8});
                    ExpressionCandidate father(fexpr, auditProblem), mother(mexpr, auditProblem);
                    RandomContext auditRandom(seed);
                    Population<ExpressionCandidate, RegressionOrdering> auditPopulation(
                        std::vector<ExpressionCandidate>{father, mother}, auditRandom,
                        ObjectiveDirection::Minimize);
                    const double parentBest = auditPopulation.bestCreature().fitness();
                    ExpressionGrammar auditGrammar;
                    auditGrammar.proposalLimit = 1;
                    auditGrammar.retainSingleLegalCrossoverChild = true;
                    auditGrammar.recordCrossoverAttribution = true;
                    ExpressionVariation auditVariation(auditProblem, auditGrammar);
                    GeneticAlgorithm<decltype(auditPopulation), ExpressionCandidate,
                                     ExpressionVariation>
                        auditGA(1.0f, 1.0f, auditRandom, std::move(auditVariation), 0);
                    check(auditGA.evolve(auditPopulation) == GenerationOutcome::Committed,
                          "one-sided attribution generation commits");
                    const auto& audit = auditGA.variation().crossoverAttribution();
                    if (audit.singleLegalScored != 1)
                        continue;
                    const auto& ranked = auditPopulation.selectionView();
                    std::size_t childPosition = ranked.size();
                    for (std::size_t i = 0; i < ranked.size(); ++i)
                        if (ranked[i].crossoverAuditTag() != 0)
                            childPosition = i;
                    check(childPosition < ranked.size(),
                          "scored one-sided child tag survives ranking");
                    const bool left = audit.leftScored == 1;
                    check((left ? audit.rightScored : audit.leftScored) == 0,
                          "only the legal crossover direction is scored as a crossover child");
                    if ((left ? audit.leftMutationChanged : audit.rightMutationChanged) == 0)
                        continue;
                    const bool actuallyBeatsParentBest =
                        ranked[childPosition].fitness() < parentBest;
                    const auto insertionSlot = left ? std::size_t{0} : std::size_t{1};
                    const bool incorrectlyMappedBeatsParentBest =
                        ranked[insertionSlot].fitness() < parentBest;
                    if (actuallyBeatsParentBest == incorrectlyMappedBeatsParentBest)
                        continue;
                    check((audit.singleLegalBeatParentBest == 1) == actuallyBeatsParentBest,
                          "one-sided improvement credit uses the mutated child's own score and "
                          "parent-generation best");
                    if (childPosition != insertionSlot) {
                        sawReorderedScoredSingle = true;
                        auditFatherIndex = fi;
                        auditMotherIndex = mi;
                        auditChildPosition = childPosition;
                        auditSeed = seed;
                        auditChildScore = ranked[childPosition].fitness();
                        auditParentBest = parentBest;
                        auditLeft = left;
                        auditFatherText = fexpr.toString();
                        auditMotherText = mexpr.toString();
                        auditChildText = ranked[childPosition].text();
                    }
                }
    check(sawReorderedScoredSingle, "deterministic one-sided scored child is credited correctly "
                                    "after ranking reverses insertion order");
    std::cout << "one_sided_reordered_fixture=" << auditFatherIndex << ',' << auditMotherIndex
              << " seed=" << auditSeed << " ranked_slot=" << auditChildPosition
              << " child_mse=" << auditChildScore << " parent_best_mse=" << auditParentBest
              << " direction=" << (auditLeft ? "left" : "right") << " father=" << auditFatherText
              << " mother=" << auditMotherText << " child=" << auditChildText << '\n';
    ExpressionCandidate fittedCandidate(x, bounded);
    fittedCandidate.setCrossoverAuditTag(77);
    fittedCandidate.replaceExpression(large);
    check(fittedCandidate.crossoverAuditTag() == 77,
          "candidate attribution follows expression replacement during preparation/fitting");

    // Both parents are intentionally outside an opt-in Pow grammar's
    // constant-exponent restriction. A one-proposal budget must reject both
    // resulting children and return both parents unchanged.
    auto powProblem = RegressionProblem::create(rows, {31, 6, 8});
    const auto invalidPow =
        Expression::binary(K::Pow, x, Expression::binary(K::Add, x, Expression::constant(1, 1)));
    ExpressionCandidate powFather(invalidPow, powProblem), powMother(invalidPow, powProblem);
    ExpressionGrammar powGrammar;
    powGrammar.operators = {K::Add, K::Pow};
    powGrammar.proposalLimit = 1;
    powGrammar.powerExponentsAreConstants = true;
    powGrammar.retainSingleLegalCrossoverChild = true;
    ExpressionVariation neither(powProblem, powGrammar);
    std::mt19937 neitherRng(7);
    auto neitherA = powFather, neitherB = powMother;
    neither.crossover(powFather, powMother, neitherA, neitherB, 1, neitherRng);
    check(neitherA.text() == powFather.text() && neitherB.text() == powMother.text() &&
              neither.statistics().crossoverFallbacks == 1 &&
              neither.statistics().structuralRejections == 1,
          "neither-legal proposal exhausts and preserves both parents");
    sawNeither = true;
    check(sawNeither, "neither-legal proposal fallback is covered");

    // The all-or-nothing default is byte-for-byte behaviorally identical to an
    // explicit false setting at fixed work: equations, scores, counters, RNG.
    ExpressionGrammar implicitGrammar, explicitGrammar;
    explicitGrammar.retainSingleLegalCrossoverChild = false;
    ExpressionVariation implicit(bounded, implicitGrammar), explicitFalse(bounded, explicitGrammar);
    std::mt19937 r1(991), r2(991);
    ExpressionCandidate largeParent(large, bounded), smallParent(x, bounded);
    auto a1 = largeParent, b1 = smallParent, a2 = largeParent, b2 = smallParent;
    implicit.crossover(largeParent, smallParent, a1, b1, 1, r1);
    explicitFalse.crossover(largeParent, smallParent, a2, b2, 1, r2);
    check(a1.text() == a2.text() && b1.text() == b2.text() && r1 == r2 &&
              implicit.statistics() == explicitFalse.statistics(),
          "default instrumentation preserves equations, work counters and draws");
    a1.calculateFitness();
    a2.calculateFitness();
    check(a1.evaluation() == a2.evaluation(), "default fixed-work score parity");
    ExpressionGrammar instrumentedGrammar;
    instrumentedGrammar.recordCrossoverAttribution = true;
    ExpressionVariation instrumented(bounded, instrumentedGrammar);
    std::mt19937 r3(991);
    auto a3 = largeParent, b3 = smallParent;
    instrumented.crossover(largeParent, smallParent, a3, b3, 1, r3);
    a3.calculateFitness();
    check(a1.text() == a3.text() && b1.text() == b3.text() && r1 == r3 &&
              implicit.statistics() == instrumented.statistics() &&
              a1.evaluation() == a3.evaluation() &&
              instrumented.crossoverAttribution().proposals ==
                  instrumented.statistics().crossoverProposals,
          "baseline attribution instrumentation preserves equations, scores, work and draws");
    // Exercise the real GA tail: a one-member next generation inserts and scores
    // child A only; child B cannot consume another candidate evaluation.
    RandomContext oneSlotRandom(17);
    ExpressionCandidate only(x, bounded);
    Population<ExpressionCandidate, RegressionOrdering> oneSlotPopulation(
        std::vector<ExpressionCandidate>{only}, oneSlotRandom, ObjectiveDirection::Minimize);
    ExpressionVariation oneSlotVariation(bounded, [] {
        ExpressionGrammar g;
        g.retainSingleLegalCrossoverChild = true;
        g.recordCrossoverAttribution = true;
        return g;
    }());
    GeneticAlgorithm<decltype(oneSlotPopulation), ExpressionCandidate, ExpressionVariation>
        oneSlotGA(1.0f, 0.0f, oneSlotRandom, std::move(oneSlotVariation), 0);
    check(oneSlotGA.evolve(oneSlotPopulation) == GenerationOutcome::Committed &&
              oneSlotRandom.evaluationAttempts() == 2 && oneSlotPopulation.creatures()->size() == 1,
          "one-slot population inserts and scores only one crossover child");
    const auto& oneSlotAttribution = oneSlotGA.variation().crossoverAttribution();
    check(oneSlotAttribution.leftInserted == 1 && oneSlotAttribution.leftScored == 1 &&
              oneSlotAttribution.rightProduced == 1 && oneSlotAttribution.rightInserted == 0 &&
              oneSlotAttribution.rightScored == 0,
          "unused final-slot direction is offered but not inserted or scored");

    auto attributedProblem =
        RegressionProblem::create({{{1}, 1.234}, {{2}, 2.345}, {{3}, 3.456}}, {31, 6, 8});
    SymbolicRegressionConfig attributionConfig;
    attributionConfig.population = 4;
    attributionConfig.elites = 0;
    attributionConfig.maxGenerationAttempts = 1;
    attributionConfig.maxEvaluations = 8;
    attributionConfig.maxTrainingLossAttempts = 32;
    attributionConfig.crossoverRate = 1;
    attributionConfig.mutationRate = 0;
    attributionConfig.grammar.recordCrossoverAttribution = true;
    RandomContext attributionRandom(332);
    const auto attributed =
        symbolicRegression(attributedProblem, attributionConfig, attributionRandom);
    auto plainConfig = attributionConfig;
    plainConfig.grammar.recordCrossoverAttribution = false;
    RandomContext plainRandom(332);
    const auto plain = symbolicRegression(attributedProblem, plainConfig, plainRandom);
    const auto& attribution = attributed.crossoverAttribution;
    check(attributed.best && plain.best && attributed.best->text() == plain.best->text() &&
              attributed.best->evaluation() == plain.best->evaluation() &&
              attributed.trainingWork == plain.trainingWork &&
              attributed.candidateEvaluations == plain.candidateEvaluations &&
              attributed.variation == plain.variation &&
              attributed.stoppingReason == plain.stoppingReason &&
              attributionRandom.engine() == plainRandom.engine(),
          "fixed-work baseline attribution preserves equations, scores, work and draws");
    check(attribution.proposals == attributed.variation.crossoverProposals &&
              attribution.leftLegalProposals + attribution.rightLegalProposals <=
                  2 * attribution.proposals &&
              attribution.leftInserted == 2 && attribution.rightInserted == 2 &&
              attribution.leftScored == 2 && attribution.rightScored == 2,
          "pilot attribution reports legal directions, insertion, and scoring");
}
int main() {
    try {
        arithmetic();
        structure();
        variationAndLoss();
        singleLegalCrossoverContracts();
        std::cout << "strict division/log contracts passed\n";
    } catch (const std::exception& e) {
        regression_example::printError(e);
        return 1;
    }
}
