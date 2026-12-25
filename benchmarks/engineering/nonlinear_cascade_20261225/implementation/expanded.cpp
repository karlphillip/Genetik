// Diagnostic solver for small synthetic problems. No schedule or family inputs.
#define GENETIK_PROBE_TEST
#include "public_probe.cpp"

namespace {
using K = ExpressionKind;
struct Feature {
    Expression term;
    size_t shape;
    std::array<double,128> value{};
    double mean{}, norm{}, rhs{};
};

// Enumerate ALL single variables and all unordered variable pairs. No variable
// partition, disjointness constraint, target mask or special target support.
std::vector<Feature> makeFeatures(const Problem& problem, bool bias) {
    const auto& rows=problem->trainingRows();
    const auto d=problem->dimensions();
    require(rows.size()==128 && (d==2 || d==3),"unsupported dimensions");
    std::vector<Feature> terms;
    size_t id=0;
    auto family=[&](const Expression& argument) {
        for(auto op:{K::Sin,K::Cos,K::Exp}) {
            ++id;
            for(double scale:{.25,.5,.75,1.,-.25,-.5,-.75,-1.}) {
                if(scale<0 && op!=K::Exp) continue; // outer coefficient has either sign
                auto u=Expression::binary(K::Multiply,Expression::constant(scale,d,limits),argument,limits);
                Feature t{Expression::unary(op,u,limits),id};
                bool valid=true;
                for(size_t i=0;i<rows.size();++i) {
                    auto v=t.term.evaluate(rows[i].inputs);
                    if(!v.valid() || !std::isfinite(v.value())) {valid=false;break;}
                    t.value[i]=v.value();
                    if(bias) t.mean+=v.value()/rows.size();
                }
                if(!valid) continue;
                for(size_t i=0;i<rows.size();++i) {
                    t.value[i]-=t.mean;
                    t.norm+=t.value[i]*t.value[i];
                    t.rhs+=t.value[i]*rows[i].target;
                }
                if(t.norm>0 && std::isfinite(t.norm) && std::isfinite(t.rhs))
                    terms.push_back(std::move(t));
            }
        }
    };
    auto expand=[&](const Expression& u) {
        family(u);
        for(auto op:{K::Sin,K::Cos,K::Exp}) family(Expression::unary(op,u,limits));
    };
    for(size_t i=0;i<d;++i) {
        const auto x=Expression::variable(i,d,limits);
        expand(x);
        for(size_t j=i+1;j<d;++j)
            for(auto op:{K::Add,K::Subtract,K::Multiply})
                expand(Expression::binary(op,x,Expression::variable(j,d,limits),limits));
    }
    require(terms.size()<=768,"feature limit");
    return terms;
}

struct Trial {
    double projection;
    size_t i,j;
    double a,b,offset;
};
bool earlierTrial(const Trial& a,const Trial& b) {
    return std::tie(a.projection,a.i,a.j)<std::tie(b.projection,b.i,b.j);
}

Selection solve(const Problem& p,bool bias) {
    const auto& rows=p->trainingRows();
    const auto terms=makeFeatures(p,bias);
    double avg=0;
    if(bias) for(const auto& r:rows) avg+=r.target/rows.size();
    std::map<std::pair<size_t,size_t>,Trial> top;
    size_t tested=0;
    for(size_t i=0;i<terms.size();++i) for(size_t j=0;j<i;++j) {
        ++tested;
        const auto& u=terms[i];
        const auto& v=terms[j];
        const double uv=std::inner_product(u.value.begin(),u.value.end(),v.value.begin(),0.);
        const auto det=u.norm*v.norm-uv*uv;
        if(!(det>1e-10*u.norm*v.norm)) continue;
        const double a=(u.rhs*v.norm-v.rhs*uv)/det;
        const double b=(v.rhs*u.norm-u.rhs*uv)/det;
        const double offset=avg-a*u.mean-b*v.mean;
        const double projection=-(a*u.rhs+b*v.rhs);
        if(!std::isfinite(projection) || !(std::abs(a)<=2 && std::abs(b)<=2 && std::abs(offset)<=2)) continue;
        Trial t{projection,i,j,a,b,offset};
        auto [it,inserted]=top.try_emplace(std::pair{u.shape,v.shape},t);
        if(!inserted && earlierTrial(t,it->second)) it->second=t;
    }
    std::vector<Trial> ranked;
    for(const auto& entry:top) ranked.push_back(entry.second);
    std::sort(ranked.begin(),ranked.end(),earlierTrial);
    Selection winner;
    const auto probes=comparison::probes(rows);
    auto mul=[&](double a,size_t i) {
        return Expression::binary(K::Multiply,Expression::constant(a,p->dimensions(),limits),terms[i].term,limits);
    };
    size_t fits=0,attempts=0;
    for(const auto& t:ranked) {
        if(fits==4) break;
        auto model=Expression::binary(K::Add,mul(t.a,t.i),mul(t.b,t.j),limits);
        if(bias) model=Expression::binary(K::Add,Expression::constant(t.offset,p->dimensions(),limits),model,limits);
        if(!comparison::valid(model,probes) || !std::isfinite(score(model,rows))) continue;
        winner.offer(model,p,"initial");
        ConstantFitConfig cfg;
        cfg.lower=-2;cfg.upper=2;
        cfg.maxSweeps=1024;cfg.maxProposals=2048;cfg.maxLossAttempts=128;
        cfg.method=ConstantFitMethod::LevenbergMarquardt;
        cfg.levenbergMarquardt.gradientTolerance=1e-14;
        TrainingObjective objective(p,128);
        const auto fit=fitConstants(model,objective,cfg);
        require(fit.lossAttempts<=128,"attempt cap");
        ++fits; attempts+=fit.lossAttempts;
        winner.offer(fit.expression,p,"fit");
        std::cout<<"FIT\t"<<fits<<'\t'<<fit.lossAttempts<<'\t'<<model.toString()<<'\t'
                 <<fit.expression.toString()<<'\n';
    }
    std::cout<<"WORK\t"<<terms.size()<<'\t'<<tested<<'\t'<<top.size()<<'\t'<<fits<<'\t'<<attempts<<'\n';
    std::cout<<"RESULT\t"<<(bias?'I':'Z')<<'\t'<<winner.source<<'\t';
    if(winner.best) std::cout<<winner.best->loss<<'\t'<<winner.best->text<<'\n';
    else std::cout<<".\t.\n";
    return winner;
}

Selection original(const Problem& problem) {
    const auto pool=staticPool(problem);
    Selection winner;
    refine(pool.primary,problem,winner,"primary");
    if(winner.needsReserve()) refine(pool.reserve,problem,winner,"reserve");
    return winner;
}

void cascade(const Problem& problem,char arm,std::uint32_t seed) {
    Selection best;
    const auto accept=[&] {return best.best && best.best->loss<=1e-28;};
    const auto step=[&](char tag,auto fn) {
        const auto start=processSeconds();
        std::cout<<"BEGIN\t"<<tag<<'\n';
        const auto current=fn();
        if(current.best) best.offer(current.best->expression,problem,std::string(1,tag));
        std::cout<<"END\t"<<tag<<'\t'<<processSeconds()-start<<'\t';
        if(current.best) std::cout<<current.best->loss<<'\t'<<current.best->text<<'\n';
        else std::cout<<".\t.\n";
    };
    if(arm!='H') step('X',[&]{return original(problem);});
    if(arm=='S'||arm=='C') {
        if(!accept()) step('Z',[&]{return solve(problem,false);});
        if(!accept()) step('I',[&]{return solve(problem,true);});
    }
    if(arm=='H'||(arm=='C' && !accept()))
        step('H',[&]{return execute(problem,'H',seed);});
    std::cout<<"FINAL\t"<<arm<<'\t'<<seed<<'\t'<<best.source<<'\t';
    if(best.best) std::cout<<best.best->loss<<'\t'<<best.best->text<<'\n';
    else std::cout<<".\t.\n";
}
} // namespace

int main(int argc,char** argv) try {
    require(argc>=2 && std::string(argv[1]).size()==1,"expected one arm");
    const char arm=argv[1][0];
    const bool single=arm=='Z'||arm=='I';
    std::uint32_t seed{};
    if(single) require(argc==2,"no seed input for single fits");
    else {
        require(argc==3 && std::string("XSHC").find(arm)!=std::string::npos,"expected X|S|H|C seed");
        const std::string s=argv[2];
        const auto [end,error]=std::from_chars(s.data(),s.data()+s.size(),seed);
        require(error==std::errc{} && end==s.data()+s.size(),"bad seed");
    }
    std::cout<<std::setprecision(17);
    const auto problem=RegressionProblem::create(training(std::cin),limits);
    if(single) solve(problem,arm=='I');
    else cascade(problem,arm,seed);
    return 0;
} catch(const std::exception& e) {
    std::cerr<<e.what()<<'\n';
    return 2;
}
