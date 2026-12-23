#define QUADRATIC_PUBLIC_PROBE_NO_MAIN
#include "public_compare.cpp"
#undef QUADRATIC_PUBLIC_PROBE_NO_MAIN
#include <sys/resource.h>

int main(int argc,char**argv){
    if(argc!=4){std::cerr<<"usage: constructor_profile WI DATASET_SEED SEARCH_SEED\n";return 2;}
    const auto wi=std::stoull(argv[1]),dataset=std::stoull(argv[2]),search=std::stoull(argv[3]);
    const auto& spec=specs[wi];const auto train=RegressionProblem::create(rowsFor(wi,spec.rows,dataset,dataset,0),{31,6,2});
    ConstructiveInitializerConfig cc;cc.seed=search^0x9e3779b97f4a7c15ULL;
    const auto start=std::clock();
    const auto built=genetik_constructive_detail::buildJointCandidates(*train,grammar(),cc.seed,2,cc,0.0);
    const double cpu=double(std::clock()-start)/CLOCKS_PER_SEC;
    rusage usage{};getrusage(RUSAGE_SELF,&usage);
    const auto&s=built.stats;
    std::cout<<spec.name<<'\t'<<dataset<<'\t'<<search<<'\t'<<built.batch.status<<'\t'<<built.batch.workUnits<<'\t'
             <<built.batch.expressions.size()<<'\t'<<s.generated<<'\t'<<s.evaluated<<'\t'<<s.valid<<'\t'<<s.invalid<<'\t'
             <<s.estimatedTemplates<<'\t'<<s.estimatedPairCount<<'\t'<<s.uniquePairScores<<'\t'<<s.pairDraws<<'\t'
             <<s.estimatedWorkspaceBytes<<'\t'<<s.peakFeatureBytes<<'\t'<<std::setprecision(17)<<double(s.estimatedWork)<<'\t'
             <<cpu<<'\t'<<usage.ru_maxrss<<'\t'<<s.generationCpu<<'\t'<<s.featureCpu<<'\t'<<s.diversityCpu<<'\t'<<s.pairCardinalityCpu<<'\t'
             <<s.pairSamplingCpu<<'\t'<<s.compositionCpu<<'\t'<<s.screeningCpu<<'\t'<<s.constructionCpu<<'\t';
    for(std::size_t i=0;i<built.batch.expressions.size();++i){if(i)std::cout<<" || ";std::cout<<built.batch.expressions[i].toString();}
    std::cout<<'\n';
}
