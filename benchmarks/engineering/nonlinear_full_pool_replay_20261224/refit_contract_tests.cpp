#define GENETIK_RENAME_MAIN
#include "probe_fresh.cpp"
#undef main
#include <bit>

namespace {
void check(bool value, const char* text) { if (!value) throw std::runtime_error(text); }
std::vector<RegressionRow> rowsFor(double (*f)(double,double)) {
    std::vector<RegressionRow> rows;
    for (int i=0;i<24;++i) {
        double x=-0.9+0.075*i, z=0.2+0.03*i;
        rows.push_back({{x,z},f(x,z)});
    }
    return rows;
}
double targetLinear(double x,double) { return 1.25-0.75*x; }
double targetOther(double x,double z) { return 0.4*std::sin(x)+0.3*std::cos(z)+0.1; }
std::uint64_t bits(double x) { return std::bit_cast<std::uint64_t>(x); }
}
int main() try {
    check(familyFor(2026129401ULL)=="log_radical"&&familyFor(2026129440ULL)=="log_radical"&&
          familyFor(2026129501ULL)=="exp_product3"&&familyFor(2026129540ULL)=="exp_product3",
          "fresh seed-family binding");
    for (const auto seed : {2026129401ULL,2026129501ULL}) {
        const auto extra=rows(seed,256,seed+0x30000ULL,true);
        check(extra.size()==256,"wider assessment row count");
        for(const auto& row:extra){bool outside=false;for(std::size_t j=0;j<row.inputs.size();++j){const auto [lo,hi]=bounds(seed,j,false);outside=outside||row.inputs[j]<lo||row.inputs[j]>hi;}check(outside,"wider row is not outside training box");}
    }
    bool emptyRejected=false;
    try { (void)run(Policy{"S1",true,false,false,1}, {}, {}, -1.0, 0); }
    catch(const std::invalid_argument&) { emptyRejected=true; }
    check(emptyRejected,"empty candidate pool was accessed before validation");
    const ExpressionLimits lim{31,8,2.0};
    const auto train=rowsFor(targetLinear);
    auto problem=RegressionProblem::create(train,lim);
    // Selected indices update only the requested coefficients; a separate
    // inner constant remains byte-for-byte unchanged.
    auto e=parseExpression("(0.0 + (0.5 * (x0 + 0.25)))",2,{},lim);
    auto nodes=e.nodes(); std::size_t inner=0; for(std::size_t i=0;i<nodes.size();++i) if(nodes[i].kind()==ExpressionKind::Constant&&i>1) inner=i;
    ConstantFitConfig cfg; cfg.method=ConstantFitMethod::LevenbergMarquardt; cfg.lower=-2; cfg.upper=2; cfg.maxLossAttempts=128;
    TrainingObjective objective(problem,128); auto fit=fitSelectedConstants(e,objective,std::array<std::size_t,2>{0,1},cfg);
    check(fit.loss.state()==FitnessState::Valid,"selected fit invalid");
    check(fit.expression.nodes()[inner].constantValue()==0.25,"unselected inner constant changed");
    check(fit.expression.nodes()[1].constantValue()<0.0,"signed coefficient not recovered");

    // Decode the two affine-sum orientations independently and retain the same
    // terms, coefficient slots, and public score.
    for (const auto& pair : {std::pair{"sin(x0)","cos(x1)"},std::pair{"cos(x1)","sin(x0)"}}) {
        auto l=parseExpression(pair.first,2,{},lim), r=parseExpression(pair.second,2,{},lim);
        auto model=materialize(l,r,{0.1,0.4,0.3},2);
        auto loss=problem->measure(problem->checkedExpression(model)).loss;
        std::vector<std::string> flds{"seed","1","1",pair.first,pair.second,"ok",[&]{std::ostringstream s;s<<std::setprecision(17)<<loss.score();return s.str();}(),model.toString()};
        auto decoded=decode(flds,problem,2);
        check(decoded.initial.expression.sameRepresentation(model),"affine orientation decode");
    }

    // A unit argument multiplier preserves every archived-style prediction
    // bitwise; literal-bearing terms do not get an extra scale.
    const auto other=rowsFor(targetOther); auto p2=RegressionProblem::create(other,lim);
    auto left=parseExpression("sin(x0)",2,{},lim), right=parseExpression("cos(x1)",2,{},lim);
    auto bare=materialize(left,right,{0.1,0.4,0.3},2);
    Entry noLiteral{1,1,{bare,p2->measure(p2->checkedExpression(bare)).loss.score(),bare.toString()},
                    {ExpressionKind::Cos,ExpressionKind::Sin},left.nodeCount(),right.nodeCount(),left.toString(),right.toString()};
    Result work{noLiteral.initial,1,1}; std::size_t ls=noLiteral.leftSize; auto scaled=withScales(noLiteral,work,ls);
    check(work.inserted==2,"absent literal scales not inserted");
    for(const auto& row:other) check(bits(bare.evaluate(row.inputs).value())==bits(scaled.evaluate(row.inputs).value()),"unit scale changed binary64 prediction");
    auto lLit=parseExpression("sin(x0 + 0.25)",2,{},lim), rLit=parseExpression("cos(x1 + 0.5)",2,{},lim);
    auto litModel=materialize(lLit,rLit,{0.1,0.4,0.3},2);
    Entry literals{1,1,{litModel,p2->measure(p2->checkedExpression(litModel)).loss.score(),litModel.toString()},
                   {ExpressionKind::Cos,ExpressionKind::Sin},lLit.nodeCount(),rLit.nodeCount(),lLit.toString(),rLit.toString()};
    Result litWork{literals.initial,1,1}; std::size_t lsz=literals.leftSize; auto unchanged=withScales(literals,litWork,lsz);
    check(litWork.inserted==0&&unchanged.sameRepresentation(litModel),"literal-bearing terms incorrectly scaled");

    // Valid depth-eight incumbent falls back unchanged when inserted scales
    // would exceed the public expression depth limit.
    auto deep=parseExpression("sin(cos(exp(log(x0))))",2,{},lim);
    auto shallow=parseExpression("cos(x1)",2,{},lim); auto deepModel=materialize(deep,shallow,{0.1,0.4,0.3},2);
    check(deepModel.depth()==8,"fixture is not at depth boundary");
    Entry depthEntry{1,1,{deepModel,0,deepModel.toString()},{ExpressionKind::Cos,ExpressionKind::Sin},deep.nodeCount(),shallow.nodeCount(),deep.toString(),shallow.toString()};
    Result depthWork{depthEntry.initial,1,1}; std::size_t deepSize=depthEntry.leftSize; auto fallback=withScales(depthEntry,depthWork,deepSize);
    check(depthWork.skipped==1&&depthWork.inserted==0&&fallback.sameRepresentation(deepModel),"over-depth scale fallback");

    // Invalid starting rows return an invalid fit without throwing.
    auto invalidExpr=parseExpression("(x0 / 0.0)",2,{},lim);
    auto invalidProblem=RegressionProblem::create(train,lim); TrainingObjective invalidObj(invalidProblem,8);
    auto invalidFit=fitConstants(invalidExpr,invalidObj,cfg);
    check(invalidFit.loss.state()!=FitnessState::Valid,"invalid starting domain accepted");

    // Identical selected derivatives are reported as a singular LM system.
    std::vector<RegressionRow> singularRows; for(int i=1;i<20;++i){double x=i/10.0;singularRows.push_back({{x,0.0},2.0+0.7*x});}
    auto singularProblem=RegressionProblem::create(singularRows,lim);
    auto singular=parseExpression("(1.0 + (0.5 * ((x0 + 0.25) + 0.5)))",2,{},lim);
    TrainingObjective singularObj(singularProblem,128); auto singularFit=fitSelectedConstants(singular,singularObj,std::array<std::size_t,2>{3,5},cfg);
    check(singularFit.optimizerStop.has_value()&&*singularFit.optimizerStop==LMStop::SingularSystem,"singular fit not reported");

    // Declining a fit preserves the incumbent, and training/node/text ties
    // are deterministic.
    auto exact=parseExpression("(1.25 + (-0.75 * x0))",2,{},lim);
    TrainingObjective exactObj(problem,128); auto exactFit=fitConstants(exact,exactObj,cfg);
    check(exactFit.expression.sameRepresentation(exact),"declined exact incumbent changed");
    Scored a{Expression::constant(1.0,2,lim),1.0,"a"}, b{Expression::constant(2.0,2,lim),1.0,"b"};
    check(better(a,b)&&!better(b,a),"node/text tie ordering");

    // If all candidates share the first two unary root operators, the diverse
    // policy performs one fit and does not invent a second signature.
    auto same1=parseExpression("((0.1 + (0.4 * sin(x0))) + (0.3 * sin(x1)))",2,{},lim);
    auto same2=parseExpression("((0.2 + (0.3 * sin(x0))) + (0.2 * sin(x1)))",2,{},lim);
    auto makeEntry=[&](std::size_t rank,const Expression& x){auto loss=p2->measure(p2->checkedExpression(x)).loss.score();return Entry{1,rank,{x,loss,x.toString()},{ExpressionKind::Sin,ExpressionKind::Sin},parseExpression("sin(x0)",2,{},lim).nodeCount(),parseExpression("sin(x1)",2,{},lim).nodeCount(),"sin(x0)","sin(x1)"};};
    std::vector<Entry> same{makeEntry(1,same1),makeEntry(2,same2)}; std::sort(same.begin(),same.end(),earlier);
    const auto noSecond=run(Policy{"SdivScale",true,true,true,2,true},same,p2,-1.0,1234);
    check(noSecond.fits==1,"no-second-signature case fit an ineligible candidate");
    std::cout<<"all nonlinear-refit contracts passed\\n";
    return 0;
} catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
