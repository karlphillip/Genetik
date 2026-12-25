// Derived from the nonlinear cascade experiment 7cc06306108589379749c90c0ca0abad6c337989.
// No population, random context, benchmark schedule, held-out rows or caller callbacks.
#include "NonlinearPair.hpp"
#include "Ranking.hpp"
#include <RationalFunctionRegression.hpp>
#include <ConstantFitting.hpp>
#include <SymbolicRegression.hpp>
#include <algorithm>
#include <array>
#include <cmath>
#include <limits>
#include <map>
#include <numeric>
#include <stdexcept>
#include <tuple>
#include <typeinfo>

namespace nonlinear_probe {
namespace {
using Problem = std::shared_ptr<const RegressionProblem>;
using K = ExpressionKind;
constexpr ExpressionLimits limits{31,8,2.0};
constexpr std::size_t maxAttempts = 12 * 128;
constexpr std::size_t pairBound(std::size_t d) {
    const auto pairs = [](auto n) { return n*(n-1)/2; };
    // X has 45 terms per variable plus three terms per pair.
    // Z and I each have four argument forms with 16 scales/operators.
    return pairs(45*d + 3*pairs(d)) + 2*pairs(64*(d + 3*pairs(d)));
}
static_assert(pairBound(3)==599352 && pairBound(2)==106358);

using Points = std::vector<std::vector<double>>;

// Probe only coordinates whose observed training range contains zero.
// Anchor the other coordinates at training midranges, independent of responses.
inline Points probes(const std::vector<RegressionRow>& rows) {
    if (rows.empty() || rows.front().inputs.empty()) throw std::invalid_argument("empty input");
    auto lo = rows.front().inputs;
    auto hi = lo;
    for (const auto& row : rows) {
        if (row.inputs.size() != lo.size()) throw std::invalid_argument("ragged input");
        for (std::size_t j = 0; j < lo.size(); ++j) {
            if (!std::isfinite(row.inputs[j])) throw std::invalid_argument("nonfinite input");
            lo[j] = std::min(lo[j], row.inputs[j]);
            hi[j] = std::max(hi[j], row.inputs[j]);
        }
    }
    auto center = lo;
    for (std::size_t j = 0; j < lo.size(); ++j) center[j] = std::midpoint(lo[j], hi[j]);
    Points out{center};
    for (double zero : {0.0, -0.0}) {
        auto joint = center;
        bool projected = false;
        for (std::size_t j = 0; j < lo.size(); ++j) {
            if (lo[j] > 0 || hi[j] < 0) continue;
            auto p = center;
            joint[j] = p[j] = zero;
            projected = true;
            out.push_back(std::move(p));
        }
        if (projected) out.push_back(std::move(joint));
    }
    return out;
}

inline bool valid(const Expression& e, const Points& points) {
    for (const auto& p : points) {
        const auto v = e.evaluate(p);
        if (!v.valid() || !std::isfinite(v.value())) return false;
    }
    return true;
}

struct Scored {
    Expression expression;
    double loss = std::numeric_limits<double>::infinity();
    std::string text;
};
double score(const Expression& e, const std::vector<RegressionRow>& data) {
    long double sum = 0;
    for (const auto& row : data) {
        const auto value = e.evaluate(row.inputs);
        if (!value.valid() || !std::isfinite(value.value())) return std::numeric_limits<double>::infinity();
        const long double d = static_cast<long double>(value.value()) - row.target;
        sum += d * d;
    }
    return static_cast<double>(sum / static_cast<long double>(data.size()));
}
bool better(const Scored& a, const Scored& b) {
    if (a.loss != b.loss) return a.loss < b.loss;
    if (a.expression.nodeCount() != b.expression.nodeCount()) return a.expression.nodeCount() < b.expression.nodeCount();
    return a.text < b.text;
}

struct Winner {
    std::optional<Scored> best;
    Stage stage = Stage::none;
    void offer(const Expression& e, const Problem& p, Stage origin) {
        if(!valid(e,probes(p->trainingRows()))) return;
        const double loss=score(e,p->trainingRows());
        if(std::isfinite(loss) && (!best || loss < best->loss)) {
            best=Scored{e,loss,e.toString()};
            stage=origin;
        }
    }
    bool done() const { return best && best->loss<=1e-28; }
};

ConstantFitConfig lm() {
    ConstantFitConfig cfg;
    cfg.lower=-2; cfg.upper=2; cfg.initialStep=0.5; cfg.minimumStep=1e-8;
    cfg.maxSweeps=1024; cfg.maxProposals=2048; cfg.maxLossAttempts=128;
    cfg.method=ConstantFitMethod::LevenbergMarquardt;
    cfg.levenbergMarquardt.gradientTolerance=1e-14;
    return cfg;
}

// Finite grid of single-variable terms and three product wrappers per pair.
std::vector<Expression> basis(std::size_t d,std::size_t& original) {
    std::vector<Expression> terms;
    const auto variable=[&](auto i){ return Expression::variable(i,d,limits); };
    for(std::size_t i=0;i<d;++i) {
        const auto x=variable(i);
        for(K op:{K::Sin,K::Cos,K::Log,K::Exp,K::Sqrt}) {
            terms.push_back(Expression::unary(op,x,limits));
            for(double scale:{-1.,-.5,.5,1.}) {
                auto c=Expression::constant(scale,d,limits);
                for(K combine:{K::Add,K::Multiply})
                    terms.push_back(Expression::unary(op,Expression::binary(combine,x,c,limits),limits));
            }
        }
    }
    original=terms.size();
    for(std::size_t i=0;i<d;++i) for(std::size_t j=i+1;j<d;++j) {
        auto product=Expression::binary(K::Multiply,variable(i),variable(j),limits);
        for(K op:{K::Sin,K::Cos,K::Exp}) terms.push_back(Expression::unary(op,product,limits));
    }
    return terms;
}

using Matrix=std::vector<std::vector<double>>;
std::optional<std::vector<double>> qr(const Matrix& design,const std::vector<double>& y) {
    try {
        auto solved=genetik_rational_detail::householderLeastSquaresDetailed(design,y,128,4,65536);
        if(!std::isfinite(solved.pivotRatio)||solved.pivotRatio<1e-10) return {};
        return solved.coefficients;
    } catch(const std::invalid_argument&) {
        return {};
    }
}
bool bounded(const std::vector<double>& v) {
    return std::all_of(v.begin(),v.end(),[](double c){return std::isfinite(c)&&std::abs(c)<=2;});
}
struct Term {
    Expression e;
    std::vector<double> values;
    double mse;
    bool original;
};
struct Centered {
    std::vector<double> values;
    double squared{}, cross{};
    template<class Value>
    explicit Centered(std::size_t n, Value at, const Centered* y = nullptr) : values(n) {
        double mean = 0;
        for (std::size_t i = 0; i < n; ++i) mean += at(i);
        mean /= n;
        for (std::size_t i = 0; i < n; ++i) {
            const double x = at(i) - mean;
            values[i] = x;
            squared += x * x;
            if (y) cross += x * y->values[i];
        }
    }
};

struct CachedProjection {
    Centered y;
    std::vector<Centered> cols;

    CachedProjection(const std::vector<Term>& terms, const std::vector<RegressionRow>& train)
        : y(train.size(), [&](auto i) { return train[i].target; }) {
        cols.reserve(terms.size());
        for (const auto& t : terms)
            cols.emplace_back(train.size(), [&](auto i) { return t.values[i]; }, &y);
    }

    double mse(std::size_t i, std::size_t j) const {
        const auto& a = cols[i];
        const auto& b = cols[j];
        const double bad = std::numeric_limits<double>::infinity();
        if (!(a.squared > 0) || !(b.squared > 0)) return bad;
        double dot = 0;
        for (std::size_t k = 0; k < y.values.size(); ++k)
            dot += a.values[k] * b.values[k];
        const double rho = dot / std::sqrt(a.squared * b.squared);
        const double det = 1 - rho * rho;
        if (!(det > 1e-10)) return bad;
        const double v = a.cross / std::sqrt(a.squared);
        const double w = b.cross / std::sqrt(b.squared) - v * rho;
        return ((y.squared - v * v) - w * w / det) / y.values.size();
    }
};
Expression scale(const Expression& e,double factor) {
    return Expression::binary(K::Multiply,Expression::constant(factor,e.variableCount(),limits),e,limits);
}

struct Start {
    Scored scored;
    std::array<K,2> signature;
    Expression left,right;
    std::vector<double> coefficients;
};

// Preserve the original pool winner. Reparameterize a coefficient-free
// argument with a unit scale only when it is actually sent to LM.
Expression scaledArgument(const Expression& e) {
    auto nodes=e.nodes();
    if(std::none_of(nodes.begin(),nodes.end(),[](auto n){return n.kind()==K::Constant;})) {
        nodes.insert(nodes.end()-1,{ExpressionNode::constant(1),ExpressionNode::binary(K::Multiply)});
    }
    return Expression(nodes,e.variableCount(),limits);
}

void originalStage(const Problem& p,Winner& winner,Work& work) {
    const auto& rows=p->trainingRows();
    const auto d=p->dimensions();
    const auto points=probes(rows);
    std::vector<double> y;
    for(const auto& row:rows) y.push_back(row.target);
    std::size_t count=0;
    const auto expressions=basis(d,count);
    std::vector<Term> terms;
    for(std::size_t i=0;i<expressions.size();++i) {
        const auto& e=expressions[i];
        Matrix design;
        std::vector<double> values;
        for(const auto& row:rows) {
            auto v=e.evaluate(row.inputs);
            if(!v.valid()||!std::isfinite(v.value())) break;
            design.push_back({1,v.value()});
            values.push_back(v.value());
        }
        if(values.size()!=rows.size()) continue;
        auto c=qr(design,y);
        if(!c||!bounded(*c)) continue;
        auto model=Expression::binary(K::Add,Expression::constant(c->at(0),d,limits),scale(e,c->at(1)),limits);
        const auto loss=p->measure(model).loss;
        if(loss.state()==FitnessState::Valid&&std::isfinite(loss.score()))
            terms.push_back({e,std::move(values),loss.score(),i<count});
    }
    long double mean=std::accumulate(y.begin(),y.end(),0.L)/y.size();
    long double sse=0;
    for(double v:y) sse+=(v-mean)*(v-mean);
    const auto base=static_cast<double>(sse/y.size());
    std::stable_sort(terms.begin(),terms.end(),[&](const Term& a,const Term& b) {
        double ga=base-a.mse,gb=base-b.mse;
        if(ga!=gb) return ga>gb;
        if(a.e.nodeCount()!=b.e.nodeCount()) return a.e.nodeCount()<b.e.nodeCount();
        return genetik_detail::expressionExactKey(a.e)<genetik_detail::expressionExactKey(b.e);
    });
    work.maxFeatures=std::max(work.maxFeatures,terms.size());
    std::vector<bool> original;
    for(const auto& t:terms) original.push_back(t.original);
    CachedProjection projection(terms,rows);
    auto ranked=reserved::rank(original,[&](auto i,auto j){return projection.mse(i,j);});
    work.pairVisits+=ranked.projections;
    const auto combine=[&](const Expression& a,const Expression& b,const std::vector<double>& c) {
        auto shifted=Expression::binary(K::Add,Expression::constant(c[0],d,limits),scale(a,c[1]),limits);
        return Expression::binary(K::Add,shifted,scale(b,c[2]),limits);
    };
    auto fit=[&](const reserved::Ranking& ranking) {
        std::vector<Start> starts;
        for(std::size_t i=0;i<ranking.size;++i) {
            const auto& entry=ranking.entries[i];
            const auto& a=terms.at(entry.a);
            const auto& b=terms.at(entry.b);
            Matrix design;
            for(std::size_t j=0;j<rows.size();++j) design.push_back({1,a.values[j],b.values[j]});
            auto c=qr(design,y);
            if(!c||!bounded(*c)) continue;
            auto e=combine(a.e,b.e,*c);
            if(!valid(e,points)) continue;
            auto loss=p->measure(e).loss;
            if(loss.state()!=FitnessState::Valid||!std::isfinite(loss.score())) continue;
            std::array<K,2> sig{a.e.nodes().back().kind(),b.e.nodes().back().kind()};
            std::sort(sig.begin(),sig.end());
            starts.push_back({{e,loss.score(),e.toString()},sig,a.e,b.e,*c});
        }
        if(starts.empty()) return;
        std::stable_sort(starts.begin(),starts.end(),[](const auto& a,const auto& b){
            return better(a.scored,b.scored);
        });
        auto best=starts.front().scored;
        unsigned used=0;
        for(const auto& t:starts) {
            if(used==2) break;
            if(used && t.signature==starts.front().signature) continue;
            auto start=combine(scaledArgument(t.left),scaledArgument(t.right),t.coefficients);
            TrainingObjective objective(p,128);
            auto result=fitConstants(start,objective,lm());
            ++used;
            ++work.starts;
            work.fitLossAttempts+=result.lossAttempts;
            if(!valid(result.expression,points)) continue;
            auto loss=p->measure(result.expression).loss;
            if(loss.state()!=FitnessState::Valid||!std::isfinite(loss.score())) continue;
            Scored trial{result.expression,loss.score(),result.expression.toString()};
            if(better(trial,best)) best=std::move(trial);
        }
        winner.offer(best.expression,p,Stage::original);
    };
    fit(ranked.original);
    if(!winner.best||winner.best->loss>1e-12) fit(ranked.augmented);
}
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

void expandedStage(const Problem& p,bool bias,Winner& winner,Work& work) {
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
    work.pairVisits+=tested;
    work.maxFeatures=std::max(work.maxFeatures,terms.size());
    auto origin=bias?Stage::intercept:Stage::zeroIntercept;
    const auto points=probes(rows);
    auto mul=[&](double a,size_t i) {
        return Expression::binary(K::Multiply,Expression::constant(a,p->dimensions(),limits),terms[i].term,limits);
    };
    size_t fits=0,checks=0;
    for(const auto& t:ranked) {
        if(fits==4 || checks==16) break;
        // Only a shortlist is verified. QR sees the uncentered design, not
        // the Gram matrix. Reject unreliable starts without changing LM seeds.
        ++checks;
        ++work.projectionChecks;
        Matrix design;
        std::vector<double> y;
        for(const auto& r:rows) {
            const auto a=terms[t.i].term.evaluate(r.inputs);
            const auto b=terms[t.j].term.evaluate(r.inputs);
            std::vector<double> row{a.value(),b.value()};
            if(bias) row.push_back(1);
            design.push_back(std::move(row));
            y.push_back(r.target);
        }
        const auto reference=qr(design,y);
        if(!reference || !bounded(*reference) ||
           std::abs(reference->at(0)-t.a)>1e-7 || std::abs(reference->at(1)-t.b)>1e-7 ||
           (bias && std::abs(reference->at(2)-t.offset)>1e-7)) {
            ++work.rejectedProjections;
            continue;
        }
        auto model=Expression::binary(K::Add,mul(t.a,t.i),mul(t.b,t.j),limits);
        if(bias) model=Expression::binary(K::Add,Expression::constant(t.offset,p->dimensions(),limits),model,limits);
        if(!valid(model,points) || !std::isfinite(score(model,rows))) continue;
        winner.offer(model,p,origin);
        TrainingObjective objective(p,128);
        const auto fit=fitConstants(model,objective,lm());
        ++fits;
        ++work.starts;
        work.fitLossAttempts+=fit.lossAttempts;
        winner.offer(fit.expression,p,origin);
    }
}

// Check finite predictions on all combinations of training minima/maxima.
// No inference outside this set of probes is made.
bool corners(const Problem& p,const Expression& e) {
    auto lo=p->trainingRows().front().inputs;
    auto hi=lo;
    for(const auto& r:p->trainingRows()) for(std::size_t j=0;j<lo.size();++j) {
        lo[j]=std::min(lo[j],r.inputs[j]);
        hi[j]=std::max(hi[j],r.inputs[j]);
    }
    for(unsigned mask=0;mask<(1U<<lo.size());++mask) {
        auto point=lo;
        for(std::size_t j=0;j<lo.size();++j) if(mask&(1U<<j)) point[j]=hi[j];
        const auto v=e.evaluate(point);
        if(!v.valid()||!std::isfinite(v.value())) return false;
    }
    return true;
}
} // namespace

Outcome fitPair(const std::shared_ptr<const RegressionProblem>& p,Options options) {
    Outcome out;
    auto decline=[&](Status reason) {
        out.status=reason;
        return out;
    };
    if(!(options.maxRelativeResidual>=0) || !std::isfinite(options.maxRelativeResidual))
        return decline(Status::invalidOptions);
    if(!p || typeid(*p)!=typeid(RegressionProblem) ||
       p->objective().loss!=RegressionLoss::MeanSquaredError ||
       p->trainingRows().size()!=128 || p->dimensions()<2 || p->dimensions()>3 ||
       p->limits().maxNodes<31 || p->limits().maxDepth<8 || p->limits().maxAbsConstant<2 ||
       p->limits().maxArithmeticOperations<30)
        return decline(Status::unsupportedProblem);
    if(options.maxPairVisits<pairBound(p->dimensions()) || options.maxFitLossAttempts<maxAttempts)
        return decline(Status::budget);

    Matrix design;
    std::vector<double> y;
    double targetNorm=0;
    for(const auto& row:p->trainingRows()) {
        auto values=row.inputs;
        for(double x:values) if(!std::isfinite(x)||std::abs(x)>2) return decline(Status::inputRange);
        if(!std::isfinite(row.target)||std::abs(row.target)>1e8) return decline(Status::inputRange);
        values.push_back(1);
        design.push_back(std::move(values));
        y.push_back(row.target);
        targetNorm=std::hypot(targetNorm,row.target);
    }
    if(targetNorm==0 || !qr(design,y)) return decline(Status::deficientDesign);
    Winner winner;
    originalStage(p,winner,out.work);
    if(!winner.done()) expandedStage(p,false,winner,out.work);
    if(!winner.done()) expandedStage(p,true,winner,out.work);
    if(out.work.pairVisits>pairBound(p->dimensions()) || out.work.fitLossAttempts>maxAttempts ||
       out.work.starts>12 || out.work.projectionChecks>32 || out.work.maxFeatures>768)
        throw std::logic_error("nonlinear pair work bound exceeded");
    if(!winner.best) return decline(Status::noCandidate);
    out.stage=winner.stage;
    const auto model=p->checkedExpression(winner.best->expression);
    const auto measured=p->measure(model);
    if(measured.loss.state()!=FitnessState::Valid || !std::isfinite(measured.loss.score()) ||
       !corners(p,model)) return decline(Status::domain);
    out.trainingMse=measured.loss.score();
    double norm=0;
    bool exact=true;
    for(const auto& row:p->trainingRows()) {
        const auto v=model.evaluate(row.inputs);
        if(!v.valid()||!std::isfinite(v.value())) return decline(Status::domain);
        exact &= v.value()==row.target;
        norm=std::hypot(norm,v.value()-row.target);
    }
    // Never use squared error alone to admit a fit. It can round to zero.
    const double ratio=norm/targetNorm;
    if(!std::isfinite(ratio)) return decline(Status::residual);
    out.relativeResidual=ratio;
    if((!exact && (options.maxRelativeResidual==0 || ratio==0)) || ratio>options.maxRelativeResidual)
        return decline(Status::residual);
    out.expression=model;
    out.status=Status::accepted;
    return out;
}

const char* name(Status s) noexcept {
    switch(s) {
        case Status::accepted:return "accepted";
        case Status::invalidOptions:return "invalid_options";
        case Status::unsupportedProblem:return "unsupported_problem";
        case Status::inputRange:return "input_range";
        case Status::deficientDesign:return "deficient_design";
        case Status::budget:return "budget";
        case Status::noCandidate:return "no_candidate";
        case Status::domain:return "domain";
        case Status::residual:return "residual";
    }
    return "unknown";
}
} // namespace nonlinear_probe
