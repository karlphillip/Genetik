#include <ExpressionParsing.hpp>
#include <NonlinearPairRegression.hpp>
#include <algorithm>
#include <array>
#include <bit>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <limits>
#include <numeric>
#include <random>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
using Point = std::vector<double>;
std::uint64_t streamSeed(std::uint64_t id, std::uint64_t tag);
struct Case {
    std::uint64_t id{};
    unsigned family{}, regime{}, replicate{}, i{}, j{}, k{};
    bool log{};
    std::array<double,4> c{};
    std::string familyName() const {
        static constexpr const char* names[] = {"log_radical","exp_product","sin_product","cos_product","exp_sum","nested"};
        return names[family];
    }
    std::string regimeName() const {
        static constexpr const char* names[] = {"dyadic","simple_fraction","decimal","continuous","near_grid"};
        return names[regime];
    }
    double value(const Point& x) const {
        const auto [a,b,d,e] = c;
        switch(family) {
            case 0: return a*std::log(x[0]+1.1)+b*std::sqrt(x[1]+1.2)+d;
            case 1: return a*std::exp(b*x[i]*x[j])+d*std::sin(e*x[k]);
            case 2: return a*std::sin(b*x[i]*x[j])+d*std::exp(e*x[k]);
            case 3: return a*std::cos(b*x[i]*x[j])+d*std::sin(e*x[k]);
            case 4: return a*std::exp(b*(x[i]+x[j]))+d*std::sin(e*x[k]);
            case 5: return a*std::sin(b*std::cos(x[i]+x[j]))+d*std::exp(e*x[k]);
        }
        throw std::logic_error("family");
    }
    std::string target() const {
        std::ostringstream s; s << std::setprecision(17);
        if(family==0) s<<c[0]<<"*log(x0+1.1)+"<<c[1]<<"*sqrt(x1+1.2)+"<<c[2];
        else if(family==1) s<<c[0]<<"*exp("<<c[1]<<"*x"<<i<<"*x"<<j<<")+"<<c[2]<<"*sin("<<c[3]<<"*x"<<k<<")";
        else if(family==2) s<<c[0]<<"*sin("<<c[1]<<"*x"<<i<<"*x"<<j<<")+"<<c[2]<<"*exp("<<c[3]<<"*x"<<k<<")";
        else if(family==3) s<<c[0]<<"*cos("<<c[1]<<"*x"<<i<<"*x"<<j<<")+"<<c[2]<<"*sin("<<c[3]<<"*x"<<k<<")";
        else if(family==4) s<<c[0]<<"*exp("<<c[1]<<"*(x"<<i<<"+x"<<j<<"))+"<<c[2]<<"*sin("<<c[3]<<"*x"<<k<<")";
        else s<<c[0]<<"*sin("<<c[1]<<"*cos(x"<<i<<"+x"<<j<<"))+"<<c[2]<<"*exp("<<c[3]<<"*x"<<k<<")";
        return s.str();
    }
    std::uint64_t coefficientSeed() const { return streamSeed(id,0x434f454646ULL); }
    std::uint64_t samplingSeed() const { return streamSeed(id,0x53414d504c45ULL); }
    std::uint64_t negativeSeed() const { return streamSeed(id,0x4e45474154495645ULL); }
};

std::vector<double> fractions() {
    std::vector<double> v;
    for(unsigned q=3;q<=31;++q) {
        if((q & (q-1))==0) continue;
        for(unsigned p=1;p<=q;++p) {
            const double x=static_cast<double>(p)/q;
            if(std::gcd(p,q)==1 && x>=.3 && x<=.9) v.push_back(x);
        }
    }
    std::sort(v.begin(),v.end()); v.erase(std::unique(v.begin(),v.end()),v.end());
    return v;
}
std::uint64_t streamSeed(std::uint64_t id, std::uint64_t tag) {
    // SplitMix64-style deterministic derivation; each purpose has a disjoint tag.
    auto z=(id ^ (id<116000000 ? 0xf3c9b8762d41ab52ULL : 0x2abd6163c8302ad3ULL))+tag+0x9e3779b97f4a7c15ULL; z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL;
    z=(z^(z>>27))*0x94d049bb133111ebULL; return z^(z>>31);
}
Case makeCase(std::uint64_t id) {
    constexpr std::uint64_t first = 116000000, smoke = 117000000;
    const auto index = id >= smoke ? id - smoke : (id < first ? id - 106000000 : id - first);
    if(index>=240) throw std::invalid_argument("ID outside confirmation or disposable fixture range");
    Case q; q.id=id; q.family=static_cast<unsigned>(index/40);
    const unsigned within=static_cast<unsigned>(index%40); q.regime=within/8; q.replicate=within%8; q.log=q.family==0;
    if(!q.log) {
        const unsigned n=q.regime*8+q.replicate;
        q.k=(n/3+n%3)%3; q.i=std::min((q.k+1)%3,(q.k+2)%3); q.j=std::max((q.k+1)%3,(q.k+2)%3);
    }
    std::mt19937_64 g(q.coefficientSeed());
    std::uniform_int_distribution<unsigned> dyadic(5,14), decimal(31,89);
    std::uniform_real_distribution<double> continuous(.3,.9);
    const auto fs=fractions(); std::uniform_int_distribution<std::size_t> fraction(0,fs.size()-1);
    auto coeff=[&]() {
        switch(q.regime) {
            case 0: case 4: return static_cast<double>(dyadic(g))/16.;
            case 1: return fs[fraction(g)];
            case 2: return static_cast<double>(decimal(g))/100.;
            case 3: return continuous(g);
            default: throw std::logic_error("coefficient regime");
        }
    };
    q.c[0]=coeff(); q.c[1]=coeff(); q.c[2]=coeff();
    if(!q.log) q.c[3]=coeff();
    if(q.regime==4) {
        const unsigned used=q.log?3:4;
        std::mt19937_64 control(q.negativeSeed());
        std::uniform_int_distribution<unsigned> slot(0,used-1);
        std::bernoulli_distribution sign(.5);
        const bool positive = sign(control);
        q.c[slot(control)] += positive ? 1e-10 : -1e-10;
    }
    return q;
}
template<class Fn> void sampleSplit(const Case& q, std::uint64_t purpose, unsigned count, bool wide, Fn fn) {
    const double lo=q.log?(wide?.02:.15):(wide?-1.44:-.8);
    const double hi=q.log?(wide?2.5:1.6):(wide?1.44:.8);
    std::mt19937_64 rng(streamSeed(q.id,purpose));
    std::uniform_real_distribution<double> draw(lo,hi);
    for(unsigned n=0;n<count;++n) {
        Point p(q.log?2:3); bool outside;
        do {
            outside=false;
            for(double& x:p) {
                x=draw(rng);
                if(q.replicate%3==1) x=.5*(draw(rng)+draw(rng));
                else if(q.replicate%3==2) {
                    std::normal_distribution<double> normal((lo+hi)/2,(hi-lo)/5);
                    x=std::clamp(normal(rng),lo,hi);
                }
                outside=outside || x<(q.log?.15:-.8) || x>(q.log?1.6:.8);
            }
        } while(wide&&!outside);
        fn(p);
    }
}
bool finiteAt(const Expression& e, const Point& x) {
    auto r=e.evaluate(x); return r.valid() && std::isfinite(r.value());
}
bool finiteProbes(const std::shared_ptr<const RegressionProblem>& p, const Expression& e) {
    const auto probePoints=genetik_nonlinear_pair_detail::probes(p->trainingRows());
    return genetik_nonlinear_pair_detail::valid(e,probePoints) && genetik_nonlinear_pair_detail::corners(p,e);
}
bool finiteBoundary(const Expression& e, bool log) {
    const unsigned dims=log?2:3; const double lo=log?.02:-1.44, hi=log?2.5:1.44;
    Point mid(dims,(lo+hi)/2);
    if(!finiteAt(e,mid)) return false;
    for(unsigned i=0;i<dims;++i) for(double x:{lo,hi}) { auto p=mid;p[i]=x;if(!finiteAt(e,p))return false; }
    for(unsigned mask=0;mask<(1U<<dims);++mask) { auto p=mid;for(unsigned i=0;i<dims;++i)p[i]=(mask>>i)&1U?hi:lo;if(!finiteAt(e,p))return false; }
    return true;
}
struct Metrics { double mse{}; unsigned invalid{}, equalBits{}; };
Metrics assessment(const Case& q, const Expression& e, std::uint64_t seed, unsigned count, bool wide) {
    long double sum=0; unsigned invalid=0, equal=0;
    sampleSplit(q,seed,count,wide,[&](const Point& p){
        const double target=q.value(p); const auto prediction=e.evaluate(p);
        if(!prediction.valid() || !std::isfinite(prediction.value())) {++invalid;return;}
        const double diff=prediction.value()-target; sum+=static_cast<long double>(diff)*diff;
        if(std::bit_cast<std::uint64_t>(prediction.value())==std::bit_cast<std::uint64_t>(target)) ++equal;
    });
    return {invalid?std::numeric_limits<double>::infinity():static_cast<double>(sum/count),invalid,equal};
}
ExpressionGrammar grammar() {
    ExpressionGrammar g; g.operators={ExpressionKind::Add,ExpressionKind::Subtract,ExpressionKind::Multiply,
        ExpressionKind::Sin,ExpressionKind::Cos,ExpressionKind::Log,ExpressionKind::Sqrt,ExpressionKind::Exp}; return g;
}
}

int main(int argc,char** argv) try {
    if(argc!=4) throw std::invalid_argument("fixtures train|meta|solve|score|assess ID expression");
    const std::string mode=argv[1]; const std::string expr=argv[3];
    std::cout<<std::setprecision(17);
    // The fitting and admission executables do not construct, receive, or inspect a
    // target law, family ID, coefficient regime, or assessment observation.
    if(mode=="solve") {
        std::vector<RegressionRow> rows; std::string line;
        while(std::getline(std::cin,line)) { std::istringstream s(line); RegressionRow r; double x; while(s>>x)r.inputs.push_back(x); if(r.inputs.empty())throw std::runtime_error("empty row");r.target=r.inputs.back();r.inputs.pop_back();rows.push_back(std::move(r)); }
        auto p=RegressionProblem::create(rows,{31,8,2}); auto f=fitNonlinearPair(p,grammar());
        std::cout<<nonlinearPairFitReasonName(f.reason)<<'\t'<<f.work.pairVisits<<'\t'<<f.work.starts<<'\t'<<f.work.fitLossAttempts<<'\t'<<f.work.projectionChecks<<'\t'<<f.work.rejectedProjections<<'\t'<<f.work.maxFeatures<<'\t';
        if(f.expression) std::cout<<f.expression->toString();
        else std::cout<<"-";
        std::cout<<'\n';return 0;
    }
    if(mode=="score") {
        std::vector<RegressionRow> rows; std::string line;
        while(std::getline(std::cin,line)) { std::istringstream s(line); RegressionRow r; double x; while(s>>x)r.inputs.push_back(x); if(r.inputs.empty())throw std::runtime_error("empty row");r.target=r.inputs.back();r.inputs.pop_back();rows.push_back(std::move(r)); }
        auto p=RegressionProblem::create(rows,{31,8,2});
        std::optional<Expression> parsed;
        try { parsed=parseExpression(expr,p->dimensions(),{},p->limits()); }
        catch(const ExpressionParseError&) { std::cout<<"parse\t0\tinf\tinf\tinf\n";return 0; }
        const Expression& e=*parsed;
        const auto allowed=grammar().operators;
        for(const auto& n:e.nodes()) if(n.kind()!=ExpressionKind::Variable && n.kind()!=ExpressionKind::Constant &&
            std::find(allowed.begin(),allowed.end(),n.kind())==allowed.end()) {std::cout<<"grammar\t0\tinf\tinf\tinf\n";return 0;}
        double residual=0,target=0; bool finite=true;
        for(const auto& r:rows) { auto v=e.evaluate(r.inputs);if(!v.valid()||!std::isfinite(v.value())){finite=false;break;}residual=std::hypot(residual,v.value()-r.target);target=std::hypot(target,r.target); }
        const bool probes=finite && finiteProbes(p,e);
        const double ratio=target==0?(residual==0?0:std::numeric_limits<double>::infinity()):residual/target;
        const auto m=p->measure(e);const bool admitted=probes && m.loss.state()==FitnessState::Valid && std::isfinite(m.loss.score()) && ratio<=1e-12;
        std::cout<<(admitted?"admitted":(!finite||!probes?"invalid":"residual"))<<'\t'<<probes<<'\t'<<m.loss.score()<<'\t'<<ratio<<'\t'<<residual<<'\n';return 0;
    }
    const auto q=makeCase(std::stoull(argv[2]));
    if(mode=="meta") {
        std::cout<<q.id<<'\t'<<q.familyName()<<'\t'<<q.regimeName()<<'\t'<<q.replicate<<'\t'
                 <<q.coefficientSeed()<<'\t'<<q.samplingSeed()<<'\t'<<q.negativeSeed()<<'\t'<<q.target()<<'\n'; return 0;
    }
    if(mode=="train") {
        sampleSplit(q,q.samplingSeed(),128,false,[&](const Point& p){for(double x:p)std::cout<<x<<'\t';std::cout<<q.value(p)<<'\n';});return 0;
    }
    if(mode=="assess") {
        Expression e=parseExpression(expr,q.log?2:3,{},ExpressionLimits{31,8,2});
        const auto train=assessment(q,e,q.samplingSeed(),128,false);
        const auto interp=assessment(q,e,q.samplingSeed()+0x10000ULL,256,false);
        const auto outside=assessment(q,e,q.samplingSeed()+0x20000ULL,256,true);
        std::cout<<finiteBoundary(e,q.log)<<'\t'<<e.nodeCount()<<'\t'<<e.depth()<<'\t'
                 <<train.mse<<'\t'<<interp.mse<<'\t'<<outside.mse<<'\t'
                 <<train.invalid<<'\t'<<interp.invalid<<'\t'<<outside.invalid<<'\t'
                 <<train.equalBits<<'\t'<<interp.equalBits<<'\t'<<outside.equalBits<<'\n';return 0;
    }
    throw std::invalid_argument("unknown mode");
} catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 2;}
