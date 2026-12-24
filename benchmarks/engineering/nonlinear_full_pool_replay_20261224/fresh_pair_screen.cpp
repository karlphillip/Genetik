#define main archived_assembly_screen_main
#include "assembly_source.cpp"
#undef main
#include "centered.hpp"
#include <filesystem>

namespace {
struct ProjectedPair { std::size_t a{}, b{}; double mse{}; };
struct WorkStats { std::uint64_t qrSolves{}, qrWork{}, featureRows{}, publicRows{}; };
struct PairResult { std::optional<Choice> choice; std::string status{"qr_invalid"}; };
std::optional<LeastSquares> trackedSolve(const std::vector<std::vector<double>>& design,
                                         const std::vector<double>& y, WorkStats& work) {
    try {
        ++work.qrSolves;
        auto r=genetik_rational_detail::householderLeastSquaresDetailed(
            design,y,10000,3,32*1024*1024,&work.qrWork);
        if(!std::isfinite(r.pivotRatio)||r.pivotRatio<1e-10)return {};
        return LeastSquares{std::move(r.coefficients),r.pivotRatio};
    } catch (const std::invalid_argument&) { return {}; }
      catch (const std::length_error&) { return {}; }
      catch (const std::out_of_range&) { return {}; }
}
PairResult trackedBuildPair(const Term& a,const Term& b,
    const std::vector<RegressionRow>& train,const std::shared_ptr<const RegressionProblem>& problem,
    ExpressionLimits limits,WorkStats& work) {
    std::vector<std::vector<double>> design(train.size(),std::vector<double>(3));
    std::vector<double> y(train.size());
    for(std::size_t i=0;i<train.size();++i){design[i]={1.0,a.values[i],b.values[i]};y[i]=train[i].target;}
    auto c=trackedSolve(design,y,work);if(!c)return {{},"qr_invalid"};
    if(!boundedCoefficients(c->coefficients))return {{},"coefficient_bound"};
    try{auto e=materialize({a.e,b.e},{c->coefficients[1],c->coefficients[2]},c->coefficients[0],problem->dimensions(),limits);
        if(e.nodeCount()>31||e.depth()>8)return {{},"expression_limit"};
        auto checked=problem->checkedExpression(e);work.publicRows+=train.size();auto loss=problem->measure(checked).loss;
        if(loss.state()!=FitnessState::Valid||!std::isfinite(loss.score()))return {{},"training_evaluation_invalid"};
        return {Choice{checked,loss.score(),checked.nodeCount(),checked.toString(),0,"joint_qr"},"ok"};
    }catch(const std::invalid_argument&){return {{},"candidate_invalid"};}
     catch(const std::length_error&){return {{},"expression_limit"};}
     catch(const std::out_of_range&){return {{},"candidate_invalid"};}
}
struct CachedTerm { std::optional<Term> term; std::uint64_t evaluatedRows{}; std::string rejection; };
struct PairOutput {
    std::ofstream slots, work;
    explicit PairOutput(const std::string& path, std::uint64_t seed) {
        slots.open(path+"/pair-slots-"+std::to_string(seed)+".tsv");
        work.open(path+"/pair-work-"+std::to_string(seed)+".tsv");
        if(!slots||!work)throw std::runtime_error("open pair output");
        slots<<"seed\tgeneration\trank\tleft\tright\tstatus\ttraining_mse\texpression\n";
        work<<"seed\tgeneration\traw_proposals\traw_terms\texact_duplicates\tinvalid_terms\tdomain_invalid_features\tsingle_fit_rejections\tcoefficient_bound_rejections\tsingle_expression_rejections\tsingle_score_rejections\tvalid_features\tpossible_pairs\tnonsingular_pairs\tqr_solves\tqr_work_units\tfeature_row_evaluations\tpublic_score_rows\tcpu_seconds\tfeature_cache_hits\tfeature_cache_misses\tpair_vector_peak_bytes\n";
    }
};
}

int main(int argc,char**argv) try {
    if(argc!=5){std::cerr<<"usage: fresh_pair_screen family seed trace.tsv output-root\n";return 2;}
    const std::size_t family=std::stoul(argv[1]);const auto seed=std::stoull(argv[2]);
    if(family>1)throw std::invalid_argument("family");
    const std::string root=argv[4];
    const auto fullDir=root+"/full", topDir=root+"/top32";
    std::filesystem::create_directories(fullDir);std::filesystem::create_directories(topDir);
    PairOutput fullOut(fullDir,seed),topOut(topDir,seed);
    std::ofstream sourceOut(root+"/term-sources-"+std::to_string(seed)+".tsv");
    std::ofstream termOut(root+"/terms-"+std::to_string(seed)+".tsv");
    if(!sourceOut||!termOut)throw std::runtime_error("open shared feature audit");
    sourceOut<<"generation\tterm_index\tproposal_id\troot_index\tproposal_kind\toperator\tconstant\n";
    termOut<<"generation\trank\tstatus\tmse\tnodes\tdepth\texpression\n";
    const ExpressionLimits limits{31,8,2};
    const auto law=lawFor(family,seed);const auto train=rows(family,law,128,seed+0x10000,false);
    const auto problem=RegressionProblem::create(train,limits);
    auto batches=readBatches(argv[3],seed,family);if(batches.size()!=20)throw std::runtime_error("batch count");
    std::unordered_map<std::string,CachedTerm> cache;
    std::size_t cacheBytes=0;constexpr std::size_t cacheLimit=16*1024*1024;
    for(const auto&batch:batches){
        const auto batchStart=std::clock();std::size_t raw=0,dups=0,invalid=0,domainInvalid=0,
            singleFitRejected=0,coefficientRejected=0,expressionRejected=0,scoreRejected=0;
        WorkStats sharedStats;
        auto expressions=generatedTerms(batch,specs[family].dims,limits,raw,dups,invalid,sourceOut);
        std::vector<Term> terms;terms.reserve(expressions.size());
        std::uint64_t hits=0,misses=0;
        for(auto&e:expressions){
            const auto key=exact(e);auto found=cache.find(key);
            if(found!=cache.end()){
                ++hits;if(found->second.term)terms.push_back(*found->second.term);
                else if(found->second.rejection=="domain_invalid")++domainInvalid;
                else if(found->second.rejection=="single_fit_rejected")++singleFitRejected;
                else if(found->second.rejection=="coefficient_bound")++coefficientRejected;
                else if(found->second.rejection=="expression_limit"||found->second.rejection=="expression_invalid")++expressionRejected;
                else ++scoreRejected;
                continue;
            }
            ++misses;CachedTerm cached;std::vector<double> vals;vals.reserve(train.size());bool valid=true;
            for(const auto&row:train){++sharedStats.featureRows;++cached.evaluatedRows;auto v=e.evaluate(row.inputs);if(!v.valid()||!std::isfinite(v.value())){valid=false;break;}vals.push_back(v.value());}
            if(!valid){cached.rejection="domain_invalid";++domainInvalid;}
            if(valid){
                std::vector<std::vector<double>> design(train.size(),std::vector<double>(2));std::vector<double> y(train.size());
                for(std::size_t i=0;i<train.size();++i){design[i]={1.0,vals[i]};y[i]=train[i].target;}
                auto c=trackedSolve(design,y,sharedStats);
                if(!c){cached.rejection="single_fit_rejected";++singleFitRejected;}
                else if(!boundedCoefficients(c->coefficients)){cached.rejection="coefficient_bound";++coefficientRejected;}
                else try{
                    auto model=materialize({e},{c->coefficients[1]},c->coefficients[0],problem->dimensions(),limits);
                    if(model.nodeCount()>31||model.depth()>8){cached.rejection="expression_limit";++expressionRejected;}
                    else {sharedStats.publicRows+=train.size();auto loss=problem->measure(problem->checkedExpression(model)).loss;
                        if(loss.state()==FitnessState::Valid&&std::isfinite(loss.score()))cached.term=Term{e,key,std::move(vals),loss.score(),c->coefficients[0],c->coefficients[1]};
                        else {cached.rejection="score_invalid";++scoreRejected;}}
                }catch(const std::invalid_argument&){cached.rejection="expression_invalid";++expressionRejected;}
                 catch(const std::length_error&){cached.rejection="expression_limit";++expressionRejected;}
                 catch(const std::out_of_range&){cached.rejection="expression_invalid";++expressionRejected;}
            }
            const auto estimate=sizeof(CachedTerm)+key.size()+e.nodeCount()*sizeof(ExpressionNode)+train.size()*sizeof(double);
            if(cacheBytes+estimate<=cacheLimit){cacheBytes+=estimate;cache.emplace(key,cached);}
            if(cached.term)terms.push_back(std::move(*cached.term));
        }
        const double base=baselineMse(train);
        std::stable_sort(terms.begin(),terms.end(),[&](const Term&a,const Term&b){const double ga=base-a.mse,gb=base-b.mse;if(ga!=gb)return ga>gb;if(a.e.nodeCount()!=b.e.nodeCount())return a.e.nodeCount()<b.e.nodeCount();return a.key<b.key;});
        for(std::size_t i=0;i<terms.size();++i)termOut<<batch.generation<<'\t'<<i+1<<"\tretained\t"<<std::setprecision(17)<<terms[i].mse<<'\t'<<terms[i].e.nodeCount()<<'\t'<<terms[i].e.depth()<<'\t'<<terms[i].e.toString()<<'\n';
        CachedProjection projection(terms,train);
        const auto sharedCpu=double(std::clock()-batchStart)/CLOCKS_PER_SEC;
        auto screen=[&](PairOutput&out,std::size_t n){
            const auto start=std::clock();WorkStats pairStats;std::vector<ProjectedPair> pairs;
            const std::uint64_t possible=n*(n-1)/2;
            if(possible>2'000'000)throw std::runtime_error("pair candidate limit exceeded");
            pairs.reserve(possible);
            auto rounded=[](double x){return std::round(x*1e14)/1e14;};
            auto less=[&](const auto&a,const auto&b){const auto x=rounded(a.mse),y=rounded(b.mse);if(x!=y)return x<y;if(a.a!=b.a)return a.a<b.a;return a.b<b.b;};
            for(std::size_t i=0;i<n;++i)for(std::size_t j=i+1;j<n;++j){const auto v=projection.mse(i,j);if(std::isfinite(v))pairs.push_back({i,j,v});}
            const auto top=std::min<std::size_t>(8,pairs.size());
            std::partial_sort(pairs.begin(),pairs.begin()+top,pairs.end(),less);
            const auto peakBytes=possible*sizeof(ProjectedPair);
            for(std::size_t slot=0;slot<8;++slot){if(slot>=pairs.size()){out.slots<<seed<<'\t'<<batch.generation<<'\t'<<slot+1<<"\t.\t.\tmissing\tinf\t.\n";continue;}const auto&p=pairs[slot];auto result=trackedBuildPair(terms[p.a],terms[p.b],train,problem,limits,pairStats);if(!result.choice){out.slots<<seed<<'\t'<<batch.generation<<'\t'<<slot+1<<'\t'<<terms[p.a].e.toString()<<'\t'<<terms[p.b].e.toString()<<'\t'<<result.status<<"\tinf\t.\n";continue;}const auto&choice=*result.choice;out.slots<<seed<<'\t'<<batch.generation<<'\t'<<slot+1<<'\t'<<terms[p.a].e.toString()<<'\t'<<terms[p.b].e.toString()<<"\tok\t"<<std::setprecision(17)<<choice.train<<'\t'<<choice.text<<'\n';}
            const double modeCpu=double(std::clock()-start)/CLOCKS_PER_SEC;
            out.work<<seed<<'\t'<<batch.generation<<'\t'<<batch.offspring.size()<<'\t'<<raw<<'\t'<<dups<<'\t'<<invalid<<'\t'<<domainInvalid<<'\t'<<singleFitRejected<<'\t'<<coefficientRejected<<'\t'<<expressionRejected<<'\t'<<scoreRejected<<'\t'<<n<<'\t'<<possible<<'\t'<<pairs.size()<<'\t'<<sharedStats.qrSolves+pairStats.qrSolves<<'\t'<<sharedStats.qrWork+pairStats.qrWork<<'\t'<<sharedStats.featureRows<<'\t'<<sharedStats.publicRows+pairStats.publicRows<<'\t'<<sharedCpu+modeCpu<<'\t'<<hits<<'\t'<<misses<<'\t'<<peakBytes<<'\n';
        };
        const auto fullN=terms.size(),topN=std::min<std::size_t>(32,terms.size());
        if(seed&1U){screen(fullOut,fullN);screen(topOut,topN);}
        else{screen(topOut,topN);screen(fullOut,fullN);}
    }
    return 0;
}catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}
