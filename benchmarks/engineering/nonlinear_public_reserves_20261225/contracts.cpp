#define GENETIK_PROBE_TEST
#include "public_probe.cpp"

int main() try {
    std::ostringstream input;
    for(int i=0;i<128;++i) {
        const int x=(i%8)-4, y=((i/8)%8)-4;
        input<<x<<' '<<y<<' '<<x+y<<'\n';
    }
    std::istringstream in(input.str());
    const auto problem=RegressionProblem::create(training(in),limits);
    auto expression=[](const char* text){return parseExpression(text,2,{},limits);};
    Selection selected;
    selected.offer(expression("x0 / x1"),problem,"invalid");
    require(!selected.best,"invalid candidate accepted");
    selected.offer(expression("x0 + x1"),problem,"first");
    selected.offer(expression("x1 + x0"),problem,"second");
    require(selected.source=="first" && !selected.needsReserve(),"loss tie or trigger");

    // Exercise selection with hand-written members independently of evolution.
    std::vector<Frame> synthetic{{1,{expression("x0"),expression("x1"),
        expression("sin(x0)"),expression("x1 / x0")}}};
    const auto d=screen(problem,synthetic,'D',19);
    require(!d.primary.empty(),"contract has no admitted pair");
    for(char arm:{'P','R'}) {
        const auto h=screen(problem,synthetic,arm,19);
        require(h.primary.size()==d.primary.size()&&!h.reserve.empty(),"pool size");
        for(std::size_t i=0;i<d.primary.size();++i)
            require(h.primary[i].initial.text==d.primary[i].initial.text &&
                    h.primary[i].initial.loss==d.primary[i].initial.loss,"start drift");
    }
    refine(d.primary,problem,selected,"test");
    require(selected.source=="first","incumbent protection");
    // Only two generations on the fixed unit fixture. No experiment IDs.
    auto test=[&](bool observe) {
        auto cfg=config(false);
        cfg.maxGenerationAttempts=2;
        cfg.grammar.operators={ExpressionKind::Multiply};
        cfg.fitting.reset();
        cfg.finalRefinement.reset();
        RandomContext rng(117);
        std::size_t frames=0;
        if(observe) cfg.generationSnapshot=[&](const SymbolicRegressionSnapshot& s){
            require(s.committedCandidates.size()==48,"population size");
            ++frames;
            return false;
        };
        auto r=symbolicRegression(problem,cfg,rng);
        require(r.best.has_value() && r.publishedGenerations==2,"two committed generations");
        if(observe) require(frames==3,"snapshot count");
        return std::tuple{r.best->expression().toString(),r.best->fitness(),r.candidateEvaluations,
                          r.trainingWork.lossAttempts,rng.engine()};
    };
    require(test(true)==test(false),"snapshot neutrality");
    std::cout<<"CONTRACTS_PASSED\n";
} catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
