// Use the same screen, guarded selection and refinements as the archived wrapper.
#define GENETIK_PROBE_TEST
#include "public_probe.cpp"
#include <ExpressionParsing.hpp>

int main(int argc, char** argv) try {
    require(argc==2,"dictionary X|shadow|draws");
    std::cout << std::setprecision(17);
    const std::string mode=argv[1];
    if(mode=="draws") {
        std::uint32_t seed;
        while(std::cin>>seed) {
            using K=ExpressionKind;
            comparison::propose(3,seed,true,limits,[&](const auto&, auto i,auto j,auto op,auto f) {
                if(f==K::Sin) std::cout << seed << '\t' << i << j << '\t'
                    << (op==K::Multiply?"mul":op==K::Add?"add":"sub") << '\n';
            });
        }
        require(std::cin.eof(),"invalid draw input");
        return 0;
    }
    require(mode=="X"||mode=="shadow","invalid policy");
    std::string incumbent;
    if(mode=="shadow") require(bool(std::getline(std::cin,incumbent)),"missing incumbent");
    const auto problem=RegressionProblem::create(training(std::cin),limits);
    if(mode=="shadow") {
        Selection winner;
        winner.offer(parseExpression(incumbent,problem->dimensions(),{},limits),problem,"primary");
        require(bool(winner.best),"invalid archived candidate");
        std::cout<<"PROTECTED\t"<<winner.needsReserve()<<'\t'<<winner.best->loss<<'\n';
        if(winner.needsReserve()) isolatedReserve(problem,winner);
        std::cout<<"RESULT\tH\t0\t"<<winner.source<<'\t'
                 <<winner.best->loss<<'\t'<<winner.best->text<<'\n';
        return 0;
    }
    const auto pool=staticPool(problem);
    std::cout<<"WORK\t"<<pool.primary.size()<<'\t'<<pool.reserve.size()<<'\t'
             <<pool.projections<<'\t'<<pool.uniquePairs<<'\t'<<pool.work.qrSolves
             <<'\t'<<pool.work.qrWork<<'\t'<<pool.work.featureRows<<'\t'
             <<pool.work.publicRows<<'\t'<<pool.invalidStarts<<'\n';
    Selection winner;
    refine(pool.primary,problem,winner,"primary");
    bool trigger=winner.needsReserve();
    std::cout<<"PROTECTED\t"<<trigger<<'\t'<<(winner.best?winner.best->text:".")<<'\n';
    if(trigger) refine(pool.reserve,problem,winner,"reserve");
    std::cout<<"RESULT\tX\t0\t"<<winner.source<<'\t';
    if(winner.best) std::cout<<winner.best->loss<<'\t'<<winner.best->text<<'\n';
    else std::cout<<".\t.\n";
    return 0;
} catch(const std::exception& e) {
    std::cerr<<e.what()<<'\n';
    return 2;
}
