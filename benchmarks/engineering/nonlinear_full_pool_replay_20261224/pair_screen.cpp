#define main archived_assembly_screen_main
#include "assembly_source.cpp"
#undef main

namespace {
struct ProjectedPair { std::size_t a{}, b{}; double mse{}; };
struct WorkStats { std::uint64_t qrSolves{}, qrWork{}, featureRows{}, publicRows{}; };
long double projectedMse(const Term& a, const Term& b, const std::vector<RegressionRow>& rows) {
    const std::size_t n = rows.size();
    long double my = 0, ma = 0, mb = 0;
    for (std::size_t i = 0; i < n; ++i) { my += rows[i].target; ma += a.values[i]; mb += b.values[i]; }
    my /= n; ma /= n; mb /= n;
    long double yy = 0, aa = 0, bb = 0, ay = 0, by = 0, ab = 0;
    for (std::size_t i = 0; i < n; ++i) {
        const long double y = rows[i].target - my, x = a.values[i] - ma, z = b.values[i] - mb;
        yy += y*y; aa += x*x; bb += z*z; ay += x*y; by += z*y; ab += x*z;
    }
    if (!(aa > 0) || !(bb > 0)) return std::numeric_limits<long double>::infinity();
    const long double rho = ab / std::sqrt(aa * bb);
    const long double det = 1 - rho*rho;
    if (!(det > 1e-10L)) return std::numeric_limits<long double>::infinity();
    const long double ra = ay / std::sqrt(aa), rb = by / std::sqrt(bb);
    const long double single = (yy - ra*ra) / n;
    return single - (rb - ra*rho)*(rb - ra*rho) / det / n;
}
std::optional<LeastSquares> trackedSolve(const std::vector<std::vector<double>>& design,
                                         const std::vector<double>& y, WorkStats& work) {
    try {
        ++work.qrSolves;
        auto r=genetik_rational_detail::householderLeastSquaresDetailed(
            design,y,10000,3,32*1024*1024,&work.qrWork);
        if(!std::isfinite(r.pivotRatio)||r.pivotRatio<1e-10)return {};
        return LeastSquares{std::move(r.coefficients),r.pivotRatio};
    } catch (...) { return {}; }
}
std::optional<Choice> trackedBuildPair(const Term& a,const Term& b,
    const std::vector<RegressionRow>& train,const std::shared_ptr<const RegressionProblem>& problem,
    ExpressionLimits limits,WorkStats& work) {
    std::vector<std::vector<double>> design(train.size(),std::vector<double>(3));
    std::vector<double> y(train.size());
    for(std::size_t i=0;i<train.size();++i){design[i]={1.0,a.values[i],b.values[i]};y[i]=train[i].target;}
    auto c=trackedSolve(design,y,work);if(!c||!boundedCoefficients(c->coefficients))return {};
    try{auto e=materialize({a.e,b.e},{c->coefficients[1],c->coefficients[2]},c->coefficients[0],problem->dimensions(),limits);
        if(e.nodeCount()>31||e.depth()>8)return {};
        auto checked=problem->checkedExpression(e);work.publicRows+=train.size();auto loss=problem->measure(checked).loss;
        if(loss.state()!=FitnessState::Valid||!std::isfinite(loss.score()))return {};
        return Choice{checked,loss.score(),checked.nodeCount(),checked.toString(),0,"joint_qr"};
    }catch(...){return {};}
}

}
int main(int argc, char** argv) try {
    if (argc != 5) { std::cerr << "usage: pair_screen family[0|1] seed trace.tsv output-dir\n"; return 2; }
    const std::size_t family = std::stoul(argv[1]);
    const auto seed = std::stoull(argv[2]);
    if (family > 1) throw std::invalid_argument("family");
    const std::string outputDir = argv[4];
    std::ofstream sourceOut(outputDir + "/term-sources-" + std::to_string(seed) + ".tsv");
    std::ofstream termOut(outputDir + "/terms-" + std::to_string(seed) + ".tsv");
    std::ofstream pairOut(outputDir + "/pair-slots-" + std::to_string(seed) + ".tsv");
    std::ofstream workOut(outputDir + "/pair-work-" + std::to_string(seed) + ".tsv");
    if (!sourceOut || !termOut || !pairOut || !workOut) throw std::runtime_error("open audit outputs");
    sourceOut << "generation\tterm_index\tproposal_id\troot_index\tproposal_kind\toperator\tconstant\n";
    termOut << "generation\trank\tstatus\tmse\tnodes\tdepth\texpression\n";
    pairOut << "seed\tgeneration\trank\tleft\tright\tstatus\ttraining_mse\texpression\n";
    workOut << "seed\tgeneration\traw_proposals\traw_terms\texact_duplicates\tinvalid_terms\tvalid_features\tpossible_pairs\tnonsingular_pairs\tqr_solves\tqr_work_units\tfeature_row_evaluations\tpublic_score_rows\tcpu_seconds\n";
    const ExpressionLimits limits{31,8,2};
    const auto law = lawFor(family, seed);
    const auto train = rows(family, law, 128, seed + 0x10000, false);
    const auto problem = RegressionProblem::create(train, limits);
    auto batches = readBatches(argv[3], seed, family);
    if (batches.size() != 20) throw std::runtime_error("batch count");
    for (const auto& batch : batches) {
        const auto batchCpu=std::clock(); WorkStats stats;
        std::size_t raw=0, dups=0, invalid=0;
        auto expressions = generatedTerms(batch, specs[family].dims, limits, raw, dups, invalid, sourceOut);
        std::vector<Term> terms; terms.reserve(expressions.size());
        for (auto& e : expressions) {
            std::vector<double> vals; vals.reserve(train.size()); bool valid=true;
            for (const auto& row : train) { ++stats.featureRows; auto v=e.evaluate(row.inputs); if (!v.valid() || !std::isfinite(v.value())) { valid=false; break; } vals.push_back(v.value()); }
            if (!valid) continue;
            std::vector<std::vector<double>> design(train.size(), std::vector<double>(2)); std::vector<double> y(train.size());
            for (std::size_t i=0;i<train.size();++i) { design[i]={1.0,vals[i]}; y[i]=train[i].target; }
            auto c=trackedSolve(design,y,stats); if (!c || !boundedCoefficients(c->coefficients)) continue;
            try {
                auto model=materialize({e},{c->coefficients[1]},c->coefficients[0],problem->dimensions(),limits);
                stats.publicRows+=train.size(); auto loss=problem->measure(problem->checkedExpression(model)).loss;
                if (loss.state()!=FitnessState::Valid || !std::isfinite(loss.score())) continue;
                terms.push_back({std::move(e),{},std::move(vals),loss.score(),c->coefficients[0],c->coefficients[1]});
                terms.back().key=exact(terms.back().e);
            } catch (...) { continue; }
        }
        const double base=baselineMse(train);
        std::stable_sort(terms.begin(),terms.end(),[&](const Term& a,const Term& b){
            const double ga=base-a.mse, gb=base-b.mse;
            if (ga!=gb) return ga>gb;
            if (a.e.nodeCount()!=b.e.nodeCount()) return a.e.nodeCount()<b.e.nodeCount();
            return a.key<b.key;
        });
        for (std::size_t i=0;i<terms.size();++i) termOut<<batch.generation<<'\t'<<i+1<<"\tretained"<<'\t'<<std::setprecision(17)<<terms[i].mse<<'\t'<<terms[i].e.nodeCount()<<'\t'<<terms[i].e.depth()<<'\t'<<terms[i].e.toString()<<'\n';
        if (terms.size() > 32) terms.erase(terms.begin() + 32, terms.end());
        std::vector<ProjectedPair> pairs;
        const std::uint64_t possible=terms.size()*(terms.size()-1)/2;
        for (std::size_t i=0;i<terms.size();++i) for (std::size_t j=i+1;j<terms.size();++j) {
            const auto v=projectedMse(terms[i],terms[j],train);
            if (std::isfinite(v)) pairs.push_back({i,j,static_cast<double>(v)});
        }
        auto rounded=[](double x){ return std::round(x*1e14)/1e14; };
        std::stable_sort(pairs.begin(),pairs.end(),[&](const auto& a,const auto& b){
            const auto x=rounded(a.mse), y=rounded(b.mse);
            if (x!=y) return x<y; if (a.a!=b.a) return a.a<b.a; return a.b<b.b;
        });
        for (std::size_t slot=0;slot<8;++slot) {
            if (slot>=pairs.size()) { pairOut<<seed<<'\t'<<batch.generation<<'\t'<<slot+1<<"\t.\t.\tmissing\tinf\t.\n"; continue; }
            const auto& p=pairs[slot]; auto choice=trackedBuildPair(terms[p.a],terms[p.b],train,problem,limits,stats);
            if (!choice) { pairOut<<seed<<'\t'<<batch.generation<<'\t'<<slot+1<<'\t'<<terms[p.a].e.toString()<<'\t'<<terms[p.b].e.toString()<<"\tinvalid\tinf\t.\n"; continue; }
            pairOut<<seed<<'\t'<<batch.generation<<'\t'<<slot+1<<'\t'<<terms[p.a].e.toString()<<'\t'<<terms[p.b].e.toString()<<"\tok\t"<<std::setprecision(17)<<choice->train<<'\t'<<choice->text<<'\n';
        }
        workOut<<seed<<'\t'<<batch.generation<<'\t'<<batch.offspring.size()<<'\t'<<raw<<'\t'<<dups<<'\t'<<invalid<<'\t'<<terms.size()<<'\t'<<possible<<'\t'<<pairs.size()<<'\t'<<stats.qrSolves<<'\t'<<stats.qrWork<<'\t'<<stats.featureRows<<'\t'<<stats.publicRows<<'\t'<<double(std::clock()-batchCpu)/CLOCKS_PER_SEC<<'\n';
    }
    return 0;
} catch (const std::exception& e) { std::cerr<<e.what()<<'\n'; return 1; }
