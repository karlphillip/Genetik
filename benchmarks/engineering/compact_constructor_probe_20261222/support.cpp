// Extra synthetic coverage diagnostic. All 84 subsets of 3 out of 9 terms.
#define main unused_compact_main
#include "compact_probe.cpp"
#undef main

int main() {
    const ExpressionLimits limits{31,8,2};
    ExpressionGrammar g;
    g.operators={ExpressionKind::Add,ExpressionKind::Multiply};
    std::vector<std::string> terms{"x0","x1","x2"};
    for (int i=0;i<3;i++) for(int j=i;j<3;j++)
        terms.push_back("(x"+std::to_string(i)+"*x"+std::to_string(j)+")");
    std::cout << std::setprecision(17)<<"id\ttrain\tinterp\textra\ttarget\texpression\n";
    int count=0;
    for(int i=0;i<9;i++) for(int j=i+1;j<9;j++) for(int k=j+1;k<9;k++){
        const std::uint64_t id=2026128000ULL+count++;
        std::mt19937_64 rng(id);
        std::uniform_real_distribution<double> size(0.3,0.9);
        auto coeff=[&]() { const auto sign=(rng()&1)?1.0:-1.0; return sign*size(rng); };
        std::ostringstream s;
        s<<std::setprecision(17);
        for(int idx:{i,j,k}) s<<"("<<coeff()<<")*"<<terms[idx]<<" + ";
        s<<"("<<coeff()<<")";
        const auto truth=parseExpression(s.str(),3,{},limits);
        auto makeRows=[&](int n, double radius){
            std::vector<RegressionRow> rows;
            std::uniform_real_distribution<double> u(-radius,radius);
            for (int m=0;m<n;m++){
                std::vector<double> x{u(rng),u(rng),u(rng)};
                auto y=truth.evaluate(x);
                if(!y.valid()) throw std::runtime_error("invalid target");
                rows.push_back({x,y.value()});
            }
            return rows;
        };
        const auto train=makeRows(128,0.8);
        const auto problem=RegressionProblem::create(train,limits);
        auto b=compact(*problem,g);
        if(b.models.empty()) throw std::runtime_error("no model");
        const auto &e=b.models.front();
        auto test=makeRows(256,0.8),wide=makeRows(256,1.44);
        std::cout<<id<<'\t'<<mse(e,train)<<'\t'<<mse(e,test)<<'\t'<<mse(e,wide)<<'\t'
                 <<s.str()<<'\t'<<e.toString()<<'\n';
    }
    return count!=84;
}
