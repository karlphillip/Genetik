#include "CoefficientReconstruction.hpp"
#include <atomic>
#include <barrier>
#include <iostream>
#include <thread>

using namespace reconstruction;
std::size_t secondTranslationUnit();
void test(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}
int main() try {
    test(secondTranslationUnit()==4, "link");
    ExpressionGrammar g;
    g.operators.push_back(ExpressionKind::Log);
    RegressionProblem p({{{-1.},-.5},{{0.},0.},{{1.},.5}});
    auto original=parseExpression("0.500000000000004*x0",1);
    const auto before=original.toString();
    Config cfg{Policy::combined,g};
    const auto r=reconstructCoefficients(p,original,cfg);
    test(r.reason==Reason::improved && r.source==Source::rational && r.selected->l2==0 &&
         r.selected->mse==0 && r.work.proposals==2 && r.work.admitted==2, "R/D tie");
    test(r.work.evaluations()==39 && r.work.lossCalls==3 && r.work.lossRows==9, "score accounting");
    const auto& chosen=*r.trials[*r.replacement].expression;
    test(chosen.sameRepresentation(parseExpression("0.5*x0",1)) &&
         p.measure(chosen).loss.score()==r.selected->mse, "paired fitness");
    test(reconstructCoefficients(p,chosen,cfg).reason==Reason::unchanged, "stable exact model");
    test(reconstructCoefficients(p,original,{Policy::hundredths,g}).source==Source::hundredths,
         "hundredths");
    RegressionProblem decimals({{{-1.},-.37},{{1.},.37}});
    auto decimal=parseExpression("0.37000000000001*x0",1);
    test(reconstructCoefficients(decimals,decimal,cfg).source==Source::hundredths,"D win");
    test(reconstructCoefficients(decimals,decimal,{Policy::rational,g}).reason==Reason::unchanged,
         "no decimal leakage");
    auto minus=parseExpression("(-0.500000000000004)*x0",1);
    RegressionProblem neg({{{-1.},.5},{{1.},-.5}});
    test(reconstructCoefficients(neg,minus,cfg).selected->l2==0, "negative coefficient");
    auto offset=parseExpression("(1e-15+(0.500000000000004*x0))-0",1);
    auto strip=reconstructCoefficients(p,offset,cfg);
    test(strip.replacement && strip.trials[*strip.replacement].expression->sameRepresentation(chosen),
         "nested neutral offsets");
    test(std::signbit(detail::snap(-1e-15,Source::rational,1e-14)), "negative zero");
    test(detail::snap(.4375000001, Source::rational,1e-12)==.4375000001, "no premature snapping");
    test(detail::snap(.4375000001, Source::rational,1e-8)==.4375, "radius expansion");
    Config bounded=cfg;
    bounded.maxProposals=1;
    auto b=reconstructCoefficients(p,original,bounded);
    test(b.reason==Reason::budget && b.work.proposals==1 && !b.replacement &&
         b.selected->l2==b.baseline->l2,"incomplete winner discarded");
    bounded.maxProposals=8;
    bounded.maxEstimatedScratchBytes=0;
    test(reconstructCoefficients(p,original,bounded).reason==Reason::budget,"scratch");
    bounded.maxEstimatedScratchBytes=cfg.maxEstimatedScratchBytes;
    bounded.maxEvaluations=r.work.evaluations()-1;
    auto low=reconstructCoefficients(p,original,bounded);
    test(low.reason==Reason::budget && low.work.evaluations()<=bounded.maxEvaluations &&
         !low.replacement,"evaluation cap");
    bounded.maxEvaluations=r.work.evaluations();
    test(reconstructCoefficients(p,original,bounded).source==Source::rational,"cap equality");
    ExecutionContext cancel;
    cancel.requestStop();
    bounded.cancellation=&cancel;
    test(reconstructCoefficients(p,original,bounded).reason==Reason::cancelled,"cancel");
    Config exact=cfg;
    exact.maxRelativeResidual=0;
    test(reconstructCoefficients(p,original,exact).reason==Reason::improved,"zero threshold exact");
    RegressionProblem tiny({{{1e-160},.5000000000000001e-160},{{-1e-160},-.5e-160}});
    auto tinyResult=reconstructCoefficients(tiny,original,exact);
    test(tinyResult.work.proposals && !tinyResult.replacement && tinyResult.work.admitted==0,
         "MSE underflow cannot satisfy zero threshold");
    RegressionProblem zeros({{{-1.},0.},{{1.},0.}});
    test(reconstructCoefficients(zeros,parseExpression("1e-15*x0",1),cfg).selected->l2==0,
         "zero target");
    RegressionProblem bad({{{-1.},1.},{{1.},1.}});
    test(reconstructCoefficients(bad,parseExpression("0*log(x0)",1),cfg).reason==
         Reason::invalidIncumbent, "zero cannot hide invalid domain");
    RegressionProblem corner({{{1.,1.},std::log(2.)},{{-1.,-1.},std::log(2.)}});
    auto checked=reconstructCoefficients(corner,parseExpression("log(x0*x1+1.000000000000002)",2),cfg);
    test(checked.reason==Reason::unchanged && checked.work.rejected==2 &&
         checked.trials[0].score->verdict==Verdict::invalid, "corners");
    auto perturbed=parseExpression("0.5000000001*x0",1);
    RegressionProblem grid({{{1.},.5000000001},{{-1.},-.5000000001}});
    auto guarded=reconstructCoefficients(grid,perturbed,cfg);
    test(!guarded.replacement && guarded.work.rejected==2, "wrong grid law");
    test(reconstructCoefficients(p,parseExpression("sin(x0)",1),cfg).reason==
         Reason::unsupported,"excluded operator");
    test(reconstructCoefficients(p,parseExpression("x0",2),cfg).reason==
         Reason::unsupported,"wrong schema");
    RegressionProblem mae({{{1.},.5}}, {31,6,2}, RegressionLoss::MeanAbsoluteError);
    test(reconstructCoefficients(mae,original,cfg).reason==Reason::unsupported,"wrong objective");
    Config invalid=cfg;
    invalid.maxRelativeResidual=std::numeric_limits<double>::quiet_NaN();
    test(reconstructCoefficients(p,original,invalid).reason==Reason::invalidConfig,"NaN");
    bool thrown=false;
    try { (void)parseExpression("x0+",1); } catch (const ExpressionParseError&) { thrown=true; }
    test(thrown,"malformed expression");
    std::barrier start(2);
    std::atomic<bool> ok=true;
    auto worker=[&] {
        start.arrive_and_wait();
        for(int i=0;i<32;++i) {
            auto repeat=reconstructCoefficients(p,original,cfg);
            if(repeat.source!=r.source || repeat.selected->l2!=r.selected->l2 ||
                repeat.work.evaluations()!=r.work.evaluations()) ok=false;
        }
    };
    { std::jthread a(worker), other(worker); }
    test(ok && original.toString()==before,"concurrency and input preservation");
    std::cout<<"coefficient reconstruction contracts passed\n";
} catch(const std::exception& e) {std::cerr<<e.what()<<'\n';return 1;}
