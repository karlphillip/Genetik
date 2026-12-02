#include <RationalFunctionRegression.hpp>
#include <cmath>
#include <iostream>
#include <stdexcept>

static void require(bool ok, const char* message) { if (!ok) throw std::runtime_error(message); }
static void near(double a, double b, double tolerance, const char* message) {
    if (!(std::abs(a-b) <= tolerance)) throw std::runtime_error(message);
}
static std::vector<RationalObservation> data(auto fn, std::initializer_list<double> xs) {
    std::vector<RationalObservation> rows;
    for (double x : xs) rows.push_back({x,fn(x)});
    return rows;
}
static Expression rationalReferenceA() {
    using K=ExpressionKind;
    const std::vector<ExpressionNode> nodes{
        ExpressionNode::variable(0),ExpressionNode::constant(1.4),ExpressionNode::binary(K::Multiply),
        ExpressionNode::constant(.2),ExpressionNode::binary(K::Add),
        ExpressionNode::variable(0),ExpressionNode::power(2),ExpressionNode::constant(.8),
        ExpressionNode::binary(K::Add),ExpressionNode::binary(K::Divide)};
    return Expression(nodes,1,{31,8,8,128});
}
static Expression rationalReferenceB() {
    using K=ExpressionKind;
    const std::vector<ExpressionNode> nodes{
        ExpressionNode::variable(0),ExpressionNode::power(2),ExpressionNode::constant(.8),ExpressionNode::binary(K::Multiply),
        ExpressionNode::constant(-1),ExpressionNode::binary(K::Add),
        ExpressionNode::variable(0),ExpressionNode::constant(2.5),ExpressionNode::binary(K::Add),ExpressionNode::binary(K::Divide)};
    return Expression(nodes,1,{31,8,8,128});
}
static Expression nonrationalReference() {
    using K=ExpressionKind;
    const std::vector<ExpressionNode> nodes{ExpressionNode::variable(0),ExpressionNode::constant(1.1),
        ExpressionNode::binary(K::Multiply),ExpressionNode::unary(K::Sin),ExpressionNode::constant(.2),ExpressionNode::binary(K::Add)};
    return Expression(nodes,1,{31,8,8,128});
}
static RationalModel modelFromCoefficients(std::vector<double> numerator, std::vector<double> denominator) {
    RationalConfig config;
    RationalModel model;
    model.numeratorDegree=static_cast<unsigned>(numerator.size()-1);
    model.denominatorDegree=static_cast<unsigned>(denominator.size()-1);
    model.numerator=numerator;model.denominator=denominator;
    std::vector<double> theta(model.denominatorDegree+model.numeratorDegree+1);
    for(unsigned j=1;j<=model.denominatorDegree;++j)theta[j-1]=denominator[j];
    for(unsigned j=0;j<=model.numeratorDegree;++j)theta[model.denominatorDegree+j]=numerator[j];
    double bound=1;for(double value:theta)bound=std::max(bound,std::abs(value));
    const auto parameterized=genetik_rational_detail::parameterizedExpression(
        model.numeratorDegree,model.denominatorDegree,theta.size(),config);
    model.expression=genetik_rational_detail::materialize(parameterized,theta,bound);
    model.denominatorExpression=genetik_rational_detail::materializeDenominator(
        model.denominatorDegree,theta,config.expressionLimits,bound);
    return model;
}
static double independentlyMeasuredSse(const RationalModel& model,
                                       const std::vector<RationalObservation>& rows) {
    double sum = 0;
    for (const auto& row : rows) {
        const auto prediction = model.expression.evaluate(std::array{row.x});
        require(prediction.valid(), "returned rational expression evaluates independently");
        const double residual = prediction.value() - row.y;
        sum += residual * residual;
    }
    return sum;
}
static void checkCompletedModelScores(const RationalFitResult& result,
                                      const std::vector<RationalObservation>& rows,
                                      const RationalConfig& config) {
    double maxY = 0;
    for (const auto& row : rows) maxY = std::max(maxY, std::abs(row.y));
    const double scoreFloor = std::numeric_limits<double>::epsilon() * (maxY + 1.0);
    for (const auto& model : result.models) {
        const double sse = independentlyMeasuredSse(model, rows);
        near(model.trainingSSE, sse, 1e-12,
             "stored completed-model training SSE matches independent expression evaluation");
        const auto parameterCount = model.numeratorDegree + model.denominatorDegree + 1;
        const double meanLoss = std::max(sse / static_cast<double>(rows.size()), scoreFloor * scoreFloor);
        const double score = static_cast<double>(rows.size()) * std::log(meanLoss) +
            config.complexityWeight * static_cast<double>(parameterCount) *
                std::log(static_cast<double>(rows.size()));
        near(model.trainingScore, score, 1e-10,
             "stored completed-model training score matches independent recomputation");
    }
}
int main() {
    try {

        // Review regression: caller mutations cannot leave diagnostics and
        // the executable expressions with different mathematical models.
        auto reviewModel = modelFromCoefficients({1.0}, {1.0, 0.4});
        reviewModel.denominator[1] = 0.1; // executable expression still has root -2.5
        const auto inconsistentDomain = assessRationalDomain(reviewModel, {}, {-3.0, 0.0});
        const auto inconsistentPoint = predictRationalChecked(reviewModel, -2.5);
        require(inconsistentDomain.status == DomainStatus::Invalid &&
                inconsistentDomain.reason == "inconsistent_model_representation" &&
                inconsistentPoint.status == RationalPredictionStatus::Invalid &&
                inconsistentPoint.reason == "inconsistent_model_representation",
                "inconsistent coefficients and expressions cannot produce a valid domain certificate or prediction");
        auto expressionOnlyMutation=modelFromCoefficients({1.0},{1.0,0.4});
        expressionOnlyMutation.denominatorExpression=modelFromCoefficients({1.0},{1.0,0.1}).denominatorExpression;
        require(assessRationalDomain(expressionOnlyMutation,{}, {-3.0,0.0}).status==DomainStatus::Invalid&&
                predictRationalChecked(expressionOnlyMutation,-2.5).reason=="inconsistent_model_representation",
                "expression-only denominator mutation is rejected by diagnostics and prediction");

        const std::vector<std::vector<double>> tinyFullRank{{1e-20, 0.0}, {0.0, 1e-20}};
        const std::vector<double> tinyRhs{1e-20, 2e-20};
        const auto tinySolved = genetik_rational_detail::householderLeastSquaresDetailed(tinyFullRank, tinyRhs);
        near(tinySolved.coefficients[0], 1.0, 1e-12, "scale-aware QR solves small full-rank system x0");
        near(tinySolved.coefficients[1], 2.0, 1e-12, "scale-aware QR solves small full-rank system x1");
        const std::vector<std::vector<double>> largeFullRank{{1e20,0.0},{0.0,1e20}};
        const std::vector<double> largeRhs{1e20,2e20};
        const auto largeSolved=genetik_rational_detail::householderLeastSquaresDetailed(largeFullRank,largeRhs);
        near(largeSolved.coefficients[0],1.0,1e-12,"large uniformly scaled QR solution x0");
        near(largeSolved.coefficients[1],2.0,1e-12,"large uniformly scaled QR solution x1");
        bool rankRejected=false;
        try { (void)genetik_rational_detail::householderLeastSquaresDetailed(
            {{1.0,2.0},{2.0,4.0},{3.0,6.0}},{1.0,2.0,3.0}); }
        catch(const std::invalid_argument&) { rankRejected=true; }
        require(rankRejected,"genuinely rank-deficient QR system remains rejected");
        const auto nearlyDependent=genetik_rational_detail::householderLeastSquaresDetailed(
            {{1.0,1.0},{1.0,1.0+1e-13},{1.0,1.0-1e-13}},{2.0,2.0,2.0});
        require(nearlyDependent.pivotRatio>0.0&&nearlyDependent.pivotRatio<1e-10,
                "nearly dependent columns retain an explicit small pivot diagnostic");
        bool nonfiniteQrRejected=false;
        try { (void)genetik_rational_detail::householderLeastSquaresDetailed(
            {{1.0,std::numeric_limits<double>::infinity()},{0.0,1.0}},{1.0,2.0}); }
        catch(const std::invalid_argument&) { nonfiniteQrRejected=true; }
        require(nonfiniteQrRejected,"nonfinite QR input rejected");

        const Expression zeroDomain(std::array{ExpressionNode::variable(0),ExpressionNode::variable(0),
            ExpressionNode::binary(ExpressionKind::Divide)},1);
        require(!zeroDomain.evaluate(std::array{0.0}).valid(),"expression division domain failure retained");
        const Expression overflow(std::array{ExpressionNode::constant(std::numeric_limits<double>::max()),
            ExpressionNode::constant(2),ExpressionNode::binary(ExpressionKind::Multiply)},0);
        require(!overflow.evaluate(std::span<const double>{}).valid(),"overflow prediction retained as invalid");
        const auto refA=rationalReferenceA(),refB=rationalReferenceB(),refControl=nonrationalReference();
        for(double x:{-1.8,-1.,-.25,.2,1.,1.8}) {
            near(refA.evaluate(std::array{x}).value(),(1.4*x+.2)/(x*x+.8),1e-14,"independent rational A reference grammar preflight");
            near(refB.evaluate(std::array{x}).value(),(.8*x*x-1)/(x+2.5),1e-14,"independent rational B reference grammar preflight");
            near(refControl.evaluate(std::array{x}).value(),std::sin(1.1*x)+.2,1e-14,"nonrational control grammar preflight");
        }
        require(refA.nodeCount()<=31&&refB.depth()<=8&&refControl.arithmeticCost()<=128,"reference expression resource preflight");
        const auto rational = data([](double x){return (2.3*x+0.7)/(x*x+1.5);}, {-2,-1.5,-1,-.5,-.2,.2,.5,1,1.5,2});

        // A later family may exhaust the fixed work allowance after previous
        // families have been fully scored. The best completed model remains
        // available, while the result still reports the incomplete search.
        std::vector<RationalObservation> fixedWorkRows;
        for (int i = 0; i < 11; ++i) {
            const double x = -1.0 + 0.2 * static_cast<double>(i);
            fixedWorkRows.push_back({x, 1.0 + 2.0 * x});
        }
        RationalConfig fixedWorkConfig;
        fixedWorkConfig.maximumNumeratorDegree = 3;
        fixedWorkConfig.maximumDenominatorDegree = 0;
        fixedWorkConfig.maximumParameters = 4;
        fixedWorkConfig.maximumArithmeticOperations = 300;
        const auto exhaustedAfterFit = fitRationalFunction(fixedWorkRows, fixedWorkConfig);
        require(exhaustedAfterFit.status == RationalStatus::ResourceLimit &&
                exhaustedAfterFit.detail == "design operation allowance" &&
                exhaustedAfterFit.models.size() == 2 && exhaustedAfterFit.selected == 1,
                "resource exhaustion retains the best fully scored model for the caller");
        require(exhaustedAfterFit.trainingLossEvaluations == 2 &&
                exhaustedAfterFit.arithmeticOperations == 253 &&
                exhaustedAfterFit.linearAlgebraOperations == 113 &&
                exhaustedAfterFit.attemptedFamilies == 3 &&
                exhaustedAfterFit.rankFailures == 0 && exhaustedAfterFit.invalidModels == 0 &&
                exhaustedAfterFit.lmWork.objectiveEvaluations == 0 &&
                exhaustedAfterFit.lmWork.jacobianEvaluations == 0 &&
                exhaustedAfterFit.lmWork.mathematicalOperations == 0,
                "resource-exhausted result retains exact work counters");
        require(exhaustedAfterFit.models[*exhaustedAfterFit.selected].expression.toString() ==
                    "((1.0 + (2.0 * x0)) / 1.0)",
                "resource-limited selection uses the existing training-score ranking");
        near(independentlyMeasuredSse(exhaustedAfterFit.models[*exhaustedAfterFit.selected], fixedWorkRows),
             0.0, 1e-14, "selected model predictions independently recover the training fixture");
        checkCompletedModelScores(exhaustedAfterFit, fixedWorkRows, fixedWorkConfig);

        auto noFitConfig = fixedWorkConfig;
        noFitConfig.maximumArithmeticOperations = 1;
        const auto exhaustedBeforeFit = fitRationalFunction(fixedWorkRows, noFitConfig);
        require(exhaustedBeforeFit.status == RationalStatus::ResourceLimit &&
                exhaustedBeforeFit.detail == "design operation allowance" &&
                exhaustedBeforeFit.models.empty() && !exhaustedBeforeFit.selected &&
                exhaustedBeforeFit.attemptedFamilies == 1 &&
                exhaustedBeforeFit.trainingLossEvaluations == 0 &&
                exhaustedBeforeFit.arithmeticOperations == 0 &&
                exhaustedBeforeFit.linearAlgebraOperations == 0 &&
                exhaustedBeforeFit.lmWork.objectiveEvaluations == 0 &&
                exhaustedBeforeFit.lmWork.jacobianEvaluations == 0 &&
                exhaustedBeforeFit.lmWork.mathematicalOperations == 0,
                "exhaustion before the first valid model remains explicit without a selection");

        auto completeConfig = fixedWorkConfig;
        completeConfig.maximumArithmeticOperations = 1000000;
        const auto normallyCompleted = fitRationalFunction(fixedWorkRows, completeConfig);
        require(normallyCompleted.status == RationalStatus::Success && normallyCompleted.selected == 1 &&
                normallyCompleted.models.size() == 4 && normallyCompleted.trainingLossEvaluations == 4 &&
                normallyCompleted.arithmeticOperations == 858 &&
                normallyCompleted.linearAlgebraOperations == 652 &&
                normallyCompleted.lmWork.objectiveEvaluations == 0 &&
                normallyCompleted.lmWork.jacobianEvaluations == 0 &&
                normallyCompleted.lmWork.mathematicalOperations == 0,
                "normal completion preserves the established selected model and work counters");
        checkCompletedModelScores(normallyCompleted, fixedWorkRows, completeConfig);

        const std::vector<RationalObservation> overflowRows{{-1e160, 1.0}, {0.0, 1.0}, {1e160, 1.0}};
        RationalConfig overflowConfig;
        overflowConfig.maximumNumeratorDegree = 2;
        overflowConfig.maximumDenominatorDegree = 0;
        const auto invalidAfterFit = fitRationalFunction(overflowRows, overflowConfig);
        require(invalidAfterFit.status == RationalStatus::InvalidInput &&
                invalidAfterFit.detail == "power basis overflow" && invalidAfterFit.models.size() == 1 &&
                !invalidAfterFit.selected,
                "InvalidInput preserves completed models for inspection without selecting one");
        checkCompletedModelScores(invalidAfterFit, overflowRows, overflowConfig);

        auto subunitCoefficients=RationalConfig{};
        subunitCoefficients.maximumNumeratorDegree=1;subunitCoefficients.maximumDenominatorDegree=0;
        subunitCoefficients.maximumAbsoluteCoefficient=.5;
        const auto smallPolynomial=data([](double x){return .2+.1*x;},{-1,0,1});
        const auto smallPolynomialFit=fitRationalFunction(smallPolynomial,subunitCoefficients);
        require(smallPolynomialFit.status==RationalStatus::Success&&smallPolynomialFit.selected,
                "coefficient bound below one applies to free coefficients while Q(0)=1 remains representable");
        require(assessRationalDomain(smallPolynomialFit.models[*smallPolynomialFit.selected],{},
                                     {-1,1},1e-10,65536,.5).status==DomainStatus::Valid,
                "domain diagnostics apply coefficient bounds to free coefficients, not fixed Q(0)=1");
        auto impossibleNormalization=subunitCoefficients;
        impossibleNormalization.expressionLimits.maxAbsConstant=.5;
        bool fixedNormalizationRejected=false;
        try { (void)fitRationalFunction(smallPolynomial,impossibleNormalization); }
        catch(const std::invalid_argument&) { fixedNormalizationRejected=true; }
        require(fixedNormalizationRejected,"expression constant limit below fixed Q(0)=1 is rejected as configuration error");
        auto lmBudget = RationalConfig{};
        lmBudget.refineWithLM = true;
        lmBudget.lm.maxIterations = 8;
        lmBudget.lm.maxObjectiveEvaluations = 24;
        const auto lmUnboundedReference = fitRationalFunction(rational,lmBudget);
        require(lmUnboundedReference.status == RationalStatus::Success, "unbounded LM budget reference succeeds");
        const auto unboundedLinearWork=lmUnboundedReference.linearAlgebraOperations+
                                       lmUnboundedReference.lmWork.linearAlgebraOperations;
        lmBudget.maximumLinearAlgebraOperations=lmUnboundedReference.linearAlgebraOperations+
            lmUnboundedReference.lmWork.linearAlgebraOperations/2;
        const auto lmBounded = fitRationalFunction(rational, lmBudget);
        const auto boundedLinearWork=lmBounded.linearAlgebraOperations+lmBounded.lmWork.linearAlgebraOperations;
        require(unboundedLinearWork>lmBudget.maximumLinearAlgebraOperations,
                "LM fixture has enough work to cross the configured combined allowance without enforcement");
        require(boundedLinearWork<=lmBudget.maximumLinearAlgebraOperations &&
                (lmBounded.status==RationalStatus::ResourceLimit || lmBounded.lmWork.linearAlgebraOperations<
                 lmUnboundedReference.lmWork.linearAlgebraOperations),
                "QR and LM together obey the configured linear algebra allowance");
        RationalConfig c;
        const auto s8Development=data([](double x){return x/(1+x*x);},{-2,-1.5,-1,-.5,-.2,.2,.5,1,1.5,2});
        auto dev=fitRationalFunction(s8Development,c);require(dev.status==RationalStatus::Success,"S8 rational development fit");
        require(dev.models[*dev.selected].trainingSSE<1e-24,"S8 rational topology recovery");
        auto fit=fitRationalFunction(rational,c);
        require(fit.status==RationalStatus::Success && fit.selected.has_value(),"rational fit success");
        auto repeat=fitRationalFunction(rational,c);
        require(repeat.status==RationalStatus::Success && repeat.selected.has_value() &&
                repeat.models[*repeat.selected].expression.toString()==fit.models[*fit.selected].expression.toString() &&
                repeat.models[*repeat.selected].numerator==fit.models[*fit.selected].numerator &&
                repeat.models[*repeat.selected].denominator==fit.models[*fit.selected].denominator,
                "deterministic coefficients and expression serialization");
        const auto& model=fit.models[*fit.selected];
        require(model.numeratorDegree==1 && model.denominatorDegree==2,"rational degree selection");
        require(model.trainingSSE<1e-24,"rational exact training recovery");
        near(model.denominator.front(),1,0,"denominator normalization");
        for(const auto& row:rational) near(*model.predict(row.x,c.minimumAbsoluteDenominator),row.y,1e-11,"rational expression evaluator");
        require(model.expression.variableCount()==1 && model.expression.nodeCount()<=c.maximumParameters*8+8,"ordinary bounded Genetik expression");

        const auto polynomial=data([](double x){return 2-3*x+.5*x*x;},{-2,-1.2,-.4,.3,1.1,2});
        auto poly=fitRationalFunction(polynomial,c);require(poly.status==RationalStatus::Success,"polynomial success");
        require(poly.models[*poly.selected].numeratorDegree==2 && poly.models[*poly.selected].denominatorDegree==0,"polynomial degree selection");
        const auto constant=data([](double){return -2.5;},{-1,0,1,2});
        auto con=fitRationalFunction(constant,c);require(con.status==RationalStatus::Success,"constant model");
        near(*con.models[*con.selected].predict(.2),-2.5,1e-12,"negative constant");
        const auto improper=data([](double x){return (x*x*x+2*x+1)/(x+2);},{-1.5,-1,-.5,0,.5,1,2,3});
        auto imp=fitRationalFunction(improper,c);require(imp.status==RationalStatus::Success,"improper rational success");
        for(const auto& row:improper) near(*imp.models[*imp.selected].predict(row.x),row.y,1e-8,"improper rational prediction");

        auto repeated=data([](double x){return (x*x-1)/(x-1);},{-2,-1,0,.5,1.5,2});
        auto rep=fitRationalFunction(repeated,c);require(rep.status==RationalStatus::Success,"redundant/reducible rational fit");
        const auto poleData=data([](double x){return 1.0/(x+2.5);},{-1.5,-1,-.5,0,.5,1,1.5});
        auto poleFit=fitRationalFunction(poleData,c);require(poleFit.status==RationalStatus::Success,"nonzero-constant denominator fit");
        require(!poleFit.models[*poleFit.selected].predict(-2.5,c.minimumAbsoluteDenominator),"pole rejected by explicit denominator check");
        require(!poleFit.models[*poleFit.selected].predict(-2.5+1e-12,c.minimumAbsoluteDenominator),"near-pole denominator rejected");
        const auto validPoint=predictRationalChecked(poleFit.models[*poleFit.selected],0.0);
        require(validPoint.status==RationalPredictionStatus::Valid&&validPoint.value.has_value()&&validPoint.reason=="valid",
                "checked point prediction reports a finite value");
        const auto invalidPoint=predictRationalChecked(poleFit.models[*poleFit.selected],-2.5);
        require(invalidPoint.status==RationalPredictionStatus::Invalid&&!invalidPoint.value&&invalidPoint.reason=="zero_denominator",
                "zero denominator is explicitly invalid");
        const auto uncertainPoint=predictRationalChecked(poleFit.models[*poleFit.selected],-2.5+1e-12);
        require(uncertainPoint.status==RationalPredictionStatus::Uncertain&&!uncertainPoint.value&&uncertainPoint.reason=="denominator_near_zero",
                "near-pole point is withheld as numerically uncertain");
        auto overflowingModel=poleFit.models[*poleFit.selected];
        overflowingModel.expression=Expression(std::array{ExpressionNode::constant(std::numeric_limits<double>::max()),
            ExpressionNode::constant(2),ExpressionNode::binary(ExpressionKind::Multiply)},1);
        const auto invalidPrediction=predictRationalChecked(overflowingModel,0.0);
        require(invalidPrediction.status==RationalPredictionStatus::Invalid&&!invalidPrediction.value&&
                invalidPrediction.reason=="inconsistent_model_representation",
                "mismatched executable expression is rejected before it can contradict coefficient diagnostics");
        const auto consistentOverflow=modelFromCoefficients({0,0,0,1e6},{1});
        const auto overflowResult=predictRationalChecked(consistentOverflow,1e200);
        require(overflowResult.status==RationalPredictionStatus::Invalid&&!overflowResult.value&&
                overflowResult.reason=="invalid_rational_expression",
                "overflow remains invalid for a coefficient-consistent rational model");
        auto noisy=rational;for(std::size_t i=0;i<noisy.size();++i)noisy[i].y+=((i%2)?1:-1)*1e-4;
        auto noise=fitRationalFunction(noisy,c);require(noise.status==RationalStatus::Success && std::isfinite(noise.models[*noise.selected].trainingSSE),"noisy fit");
        const auto nonrational=data([](double x){return std::sin(x);},{-2,-1.5,-1,-.5,0,.5,1,1.5,2});
        auto nr=fitRationalFunction(nonrational,c);require(nr.status==RationalStatus::Success,"bounded approximation to nonrational control");

        auto lmConfig=c;lmConfig.refineWithLM=true;lmConfig.lm.maxIterations=12;lmConfig.lm.maxObjectiveEvaluations=32;
        auto lm=fitRationalFunction(rational,lmConfig);require(lm.status==RationalStatus::Success,"LM refinement path");
        require(lm.models[*lm.selected].refined,"LM was requested");
        require(lm.models[*lm.selected].trainingSSE<=model.trainingSSE+1e-18,"LM refinement retained no-worse prediction score");

        const std::array<double,3> safeInputs{-1.8,0,1.8};
        const auto safe=assessRationalDomain(model,safeInputs,{-1.8,1.8});
        require(safe.status==DomainStatus::Valid&&safe.assessedInterval.lower==-1.8&&safe.assessedInterval.upper==1.8,
                "outward interval check certifies denominator away from zero and reports the assessed interval");
        auto nearPoleModel=modelFromCoefficients({1},{1,.4});
        const auto crossing=assessRationalDomain(nearPoleModel,safeInputs,{-3,0});
        require(crossing.status==DomainStatus::Invalid&&!crossing.possiblePoleIntervals.empty(),"denominator root in domain reported invalid");
        const auto nearPole=assessRationalDomain(nearPoleModel,safeInputs,{-2.4,-2.0});
        require(nearPole.status==DomainStatus::Valid,"near-pole interval separated from zero is certifiable");
        require(std::abs(genetik_rational_detail::polynomialValue(nearPoleModel.denominator,-2.4))>.039,"small denominator is reported as near pole rather than singular");
        auto repeatedRoot=modelFromCoefficients({1},{1,2,1});
        const auto evenPole=assessRationalDomain(repeatedRoot,safeInputs,{-2,0});
        require(evenPole.status==DomainStatus::Invalid,"even-multiplicity denominator zero is found");
        auto positiveQuadratic=modelFromCoefficients({1},{1,0,1});
        const auto boundedUncertain=assessRationalDomain(positiveQuadratic,safeInputs,{-1,1},1e-10,1);
        require(boundedUncertain.status==DomainStatus::Uncertain,"diagnostic resource exhaustion remains uncertain");
        auto nonfiniteDiagnostic=nearPoleModel;nonfiniteDiagnostic.denominator={1,std::numeric_limits<double>::infinity()};
        require(assessRationalDomain(nonfiniteDiagnostic,safeInputs,{-1,1}).status==DomainStatus::Invalid,
                "nonfinite denominator coefficients are invalid");

        auto duplicate=fitRationalFunction(data([](double){return 1.;},{0,0,0,0}),c);
        require(duplicate.status==RationalStatus::Success || duplicate.status==RationalStatus::RankDeficient,"rank-deficient status explicit");
        auto nonfinite=std::vector<RationalObservation>{{0,1},{1,std::numeric_limits<double>::infinity()}};
        require(fitRationalFunction(nonfinite,c).status==RationalStatus::InvalidInput,"nonfinite observations rejected");
        auto overflowing=std::vector<RationalObservation>{{1e200,1e200},{1.1e200,2e200}};
        require(fitRationalFunction(overflowing,c).status==RationalStatus::InvalidInput,"polynomial-basis overflow reported");
        auto lowOps=c;lowOps.maximumArithmeticOperations=1;
        require(fitRationalFunction(rational,lowOps).status==RationalStatus::ResourceLimit,"arithmetic operation cap enforced");
        auto lowQr=c;lowQr.maximumLinearAlgebraOperations=1;
        require(fitRationalFunction(rational,lowQr).status==RationalStatus::ResourceLimit,"linear algebra cap enforced");
        auto rowLimited=c;rowLimited.maximumRows=2;
        require(fitRationalFunction(rational,rowLimited).status==RationalStatus::ResourceLimit,"row bound enforced");
        auto memoryLimited=c;memoryLimited.maximumWorkspaceBytes=8;
        require(fitRationalFunction(rational,memoryLimited).status==RationalStatus::ResourceLimit,"workspace bound enforced");
        auto parameterLimited=c;parameterLimited.maximumParameters=2;
        auto limited=fitRationalFunction(rational,parameterLimited);
        require(limited.status==RationalStatus::Success && limited.models[*limited.selected].numerator.size()+limited.models[*limited.selected].denominator.size()-1<=2,"parameter bound enforced");
        bool invalidConfig=false;try{auto bad=c;bad.maximumNumeratorDegree=4;(void)fitRationalFunction(rational,bad);}catch(const std::invalid_argument&){invalidConfig=true;}
        require(invalidConfig,"degree limit rejected");
        invalidConfig=false;try{auto bad=c;bad.operators.erase(std::find(bad.operators.begin(),bad.operators.end(),ExpressionKind::Divide));(void)fitRationalFunction(rational,bad);}catch(const std::invalid_argument&){invalidConfig=true;}
        require(invalidConfig,"required grammar operator rejected");
        std::cout<<"S13 rational correctness, limits, family selection and optional LM passed\n";
        return 0;
    } catch (const std::exception& e) { std::cerr<<e.what()<<'\n'; return 1; }
}
