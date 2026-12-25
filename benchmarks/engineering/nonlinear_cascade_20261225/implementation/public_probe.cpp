// Single benchmark process. Only this process may see its own training rows.
// No trace macro, test labels, target function or family-specific argument rules.
#ifdef GENETIK_ENABLE_BENCHMARK_TRACE
#error "Use unmodified Genetik headers."
#endif
#include "kernels.hpp"
#include <charconv>
#include <sstream>

namespace {
double processSeconds() {
    const auto ticks=std::clock();
    require(ticks!=std::clock_t(-1),"CPU clock unavailable");
    return double(ticks)/CLOCKS_PER_SEC;
}

struct Frame {
    std::uint64_t generation;
    std::vector<Expression> members;
};

struct Pools {
    std::vector<Entry> primary, reserve;
    WorkStats work;
    std::uint64_t projections=0, uniquePairs=0, invalidStarts=0;
};

Pools screen(const Problem& problem, const std::vector<Frame>& frames, char policy,
             std::uint32_t seed) {
    Pools pools;
    const auto& train=problem->trainingRows();
    const auto points=comparison::probes(train);
    std::unordered_map<std::string,CachedTerm> cache;
    std::size_t cacheBytes=0;
    constexpr std::size_t cacheLimit=16*1024*1024;
    for(const auto& frame:frames) {
        auto& sharedStats=pools.work;
        std::size_t originalCount=0, domainInvalid=0, singleFitRejected=0, coefficientRejected=0;
        std::size_t expressionRejected=0,scoreRejected=0;
        auto expressions=generate(frame.members,problem->dimensions(),limits,policy,seed,originalCount);
        // Same centered projection, cache, coefficient rules and two top-eight lists.
        #include "rank.inc"
        pools.projections+=ranked.projections;
        std::map<std::pair<std::size_t,std::size_t>,PairResult> built;
        auto keep=[&](const reserved::Ranking& ranking,std::vector<Entry>& pool) {
            for(std::size_t k=0;k<ranking.size;++k) {
                const auto& p=ranking.entries[k];
                const auto& a=terms.at(p.a);
                const auto& b=terms.at(p.b);
                auto [it,inserted]=built.try_emplace(std::pair{p.a,p.b});
                if(inserted)
                    it->second=trackedBuildPair(a,b,train,problem,limits,pools.work);
                const auto& candidate=it->second.choice;
                if(!candidate) continue;
                if(!comparison::valid(candidate->expression,points)) {
                    ++pools.invalidStarts;
                    continue;
                }
                Signature signature{a.e.nodes().back().kind(),b.e.nodes().back().kind()};
                std::sort(signature.begin(),signature.end());
                pool.push_back({frame.generation,k+1,
                    {candidate->expression,candidate->train,candidate->text},signature,
                    a.e.nodeCount(),b.e.nodeCount(),a.e.toString(),b.e.toString()});
            }
        };
        keep(ranked.original,pools.primary);
        if(policy!='D') keep(ranked.augmented,pools.reserve);
        pools.uniquePairs+=built.size();
    }
    for(auto* pool:{&pools.primary,&pools.reserve}) std::sort(pool->begin(),pool->end(),earlier);
    return pools;
}

struct Selection {
    std::optional<Scored> best;
    std::string source="none";
    void offer(const Expression& expression,const Problem& problem,const std::string& stage) {
        if(!comparison::valid(expression,comparison::probes(problem->trainingRows()))) return;
        const double loss=score(expression,problem->trainingRows());
        if(std::isfinite(loss)&&(!best||loss<best->loss)){
            best=Scored{expression,loss,expression.toString()};
            source=stage;
        }
    }
    bool needsReserve() const { return !best||best->loss>1e-12; }
};

void refine(const std::vector<Entry>& pool,const Problem& problem,Selection& selection,
            const std::string& stage) {
    if(pool.empty()) return;
    const auto r=run(Policy{"SdivScale",true,true,true,2,true},pool,problem);
    require(r.calls<=256 && r.fits<=2,"reserve work exceeded");
    selection.offer(r.best.expression,problem,stage);
    for(const auto& h:r.fitHistory)
        std::cout<<"FIT\t"<<stage<<'\t'<<h.generation<<'\t'<<h.rank<<'\t'
                 <<h.start<<'\t'<<h.finish<<'\t'<<h.attempts<<'\t'<<h.jacobians<<'\t'
                 <<h.solves<<'\t'<<h.stop<<'\t'<<h.expression<<'\n';
    std::cout<<"PAIR\t"<<stage<<'\t'<<r.generation<<'\t'<<r.rank<<'\t'
             <<r.calls<<'\t'<<r.best.text<<'\n';
}

SymbolicRegressionConfig config(bool longRun) {
    SymbolicRegressionConfig c;
    c.population=48;
    c.elites=2;
    c.maxEvaluations=c.maxTrainingLossAttempts=2'000'000;
    c.maxGenerationAttempts=longRun?100'000:20;
    using K=ExpressionKind;
    c.grammar.operators={K::Add,K::Subtract,K::Multiply,K::Divide,K::Sin,K::Cos,K::Exp,K::Log,K::Sqrt};
    c.grammar.initialMaxDepth=5;
    ConstantFitConfig fit;
    fit.lower=-2; fit.upper=2; fit.initialStep=0.5; fit.minimumStep=1e-8;
    fit.maxSweeps=4; fit.maxProposals=64; fit.maxLossAttempts=64;
    c.fitting=fit;
    fit.maxSweeps=128; fit.maxProposals=8192; fit.maxLossAttempts=400;
    c.finalRefinement=SymbolicFinalRefinementConfig{1200,fit};
    return c;
}

std::vector<RegressionRow> training(std::istream& input) {
    std::vector<RegressionRow> data;
    std::string line;
    while(std::getline(input,line)) {
        std::istringstream row(line);
        std::vector<double> fields;
        double v;
        while(row>>std::ws && !row.eof()) {
            require(bool(row>>v)&&std::isfinite(v),"bad training field");
            fields.push_back(v);
        }
        require(fields.size()==3||fields.size()==4,"two or three predictors required");
        const auto y=fields.back();
        fields.pop_back();
        require(data.empty()||data.front().inputs.size()==fields.size(),"ragged input");
        data.push_back({std::move(fields),y});
    }
    require(data.size()==128,"expected 128 training rows");
    return data;
}

Pools staticPool(const Problem& problem, char policy='P', std::uint32_t seed=0) {
    Frame variables{0,{}};
    for(std::size_t i=0;i<problem->dimensions();++i)
        variables.members.push_back(Expression::variable(i,problem->dimensions(),limits));
    return screen(problem,{variables},policy,seed);
}

// A separate ranking protects the two reserve slots from population terms.
// Keep the original primary result and trigger. No extra primary fits here.
void isolatedReserve(const Problem& problem,Selection& winner,
                     char policy='P',std::uint32_t seed=0) {
    const auto pool=staticPool(problem,policy,seed);
    std::cout<<"STATIC_WORK\t"<<pool.primary.size()<<'\t'<<pool.reserve.size()<<'\t'
             <<pool.projections<<'\t'<<pool.uniquePairs<<'\t'<<pool.work.qrSolves
             <<'\t'<<pool.work.qrWork<<'\t'<<pool.work.featureRows<<'\t'
             <<pool.work.publicRows<<'\t'<<pool.invalidStarts<<'\n';
    refine(pool.reserve,problem,winner,"reserve");
}

Selection execute(const Problem& problem,char arm,std::uint32_t seed) {
    auto c=config(arm=='B');
    const bool hybrid=arm=='D'||arm=='P'||arm=='R'||arm=='H'||arm=='J';
    auto objective=std::make_shared<TrainingObjective>(problem,c.maxTrainingLossAttempts);
    std::vector<Frame> frames;
    if(hybrid||arm=='B') c.generationSnapshot=[&](const SymbolicRegressionSnapshot& s){
        if(hybrid && s.generation>0) {
            require(s.generation==frames.size()+1,"generation order");
            Frame f{s.generation,{}};
            for(const auto& member:s.committedCandidates) f.members.push_back(member.expression());
            require(f.members.size()==c.population,"incomplete population");
            frames.push_back(std::move(f));
        }
        // End evolution through its phase limit. Cancellation would skip final refinement.
        if(arm=='B' && processSeconds()>=5.55)
            objective->setPhaseMaximum(objective->work().lossAttempts);
        return false;
    };
    RandomContext rng(seed);
    auto result=symbolicRegression(problem,c,rng,objective);
    if(hybrid) require(result.publishedGenerations==frames.size(),"commit coverage");
    const auto afterSearch=processSeconds();
    std::cout<<"SEARCH\t"<<searchStopName(result.stoppingReason)<<'\t'<<result.publishedGenerations
             <<'\t'<<result.candidateEvaluations<<'\t'<<result.trainingWork.lossAttempts<<'\t'
             <<result.finalRefinementWork.fittingStarts<<'\t'<<result.finalRefinementWork.lossAttempts
             <<'\t'<<(result.best?result.best->expression().toString():".")<<'\n';
    std::cout<<"ENGINE\t"<<rng.engine()<<'\n';
    Selection winner;
    if(result.best) {
        const auto& e=result.best->expression();
        if(hybrid) winner.offer(e,problem,"evolution");
        else {
            // Report the released comparator unchanged, including any boundary failure.
            winner.best=Scored{e,score(e,problem->trainingRows()),e.toString()};
            winner.source="evolution";
        }
    }
    bool trigger=false;
    double screenEnd=afterSearch;
    if(hybrid) {
        const auto pool=screen(problem,frames,(arm=='H'||arm=='J')?'D':arm,seed);
        screenEnd=processSeconds();
        std::cout<<"WORK\t"<<pool.primary.size()<<'\t'<<pool.reserve.size()<<'\t'
                 <<pool.projections<<'\t'<<pool.uniquePairs<<'\t'<<pool.work.qrSolves
                 <<'\t'<<pool.work.qrWork<<'\t'<<pool.work.featureRows<<'\t'
                 <<pool.work.publicRows<<'\t'<<pool.invalidStarts<<'\n';
        refine(pool.primary,problem,winner,"primary");
        trigger=winner.needsReserve();
        std::cout<<"PROTECTED\t"<<trigger<<'\t'<<(winner.best?winner.best->text:".")<<'\n';
        if(trigger && arm=='H') isolatedReserve(problem,winner);
        else if(trigger && arm=='J') isolatedReserve(problem,winner,'R',seed);
        else if(trigger && arm!='D') refine(pool.reserve,problem,winner,"reserve");
    }
    std::cout<<"CPU\t"<<afterSearch<<'\t'<<screenEnd-afterSearch<<'\t'<<processSeconds()<<'\n';
    std::cout<<"RESULT\t"<<arm<<'\t'<<seed<<'\t'<<winner.source<<'\t';
    if(winner.best) std::cout<<winner.best->loss<<'\t'<<winner.best->text<<'\n';
    else std::cout<<".\t.\n";
    return winner;
}
} // namespace

#ifndef GENETIK_PROBE_TEST
int main(int argc,char** argv) try {
    require(argc==3 && std::string(argv[1]).size()==1 &&
            std::string("BDPRFHJ").find(argv[1][0])!=std::string::npos,"usage: public_probe B|D|P|R|F|H|J seed < train.tsv");
    std::string s=argv[2];
    std::uint32_t seed{};
    auto [end,error]=std::from_chars(s.data(),s.data()+s.size(),seed);
    require(error==std::errc{} && end==s.data()+s.size(),"bad seed");
    std::cout<<std::setprecision(17);
    execute(RegressionProblem::create(training(std::cin),limits),argv[1][0],seed);
    return 0;
} catch(const std::exception& e) {
    std::cerr<<e.what()<<'\n';
    return 2;
}
#endif
