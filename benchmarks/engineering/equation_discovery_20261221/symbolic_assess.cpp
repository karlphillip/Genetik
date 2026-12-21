#include <ExpressionParsing.hpp>
#include <SymbolicAlgebra.hpp>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>
namespace {
std::vector<std::string> split(const std::string&s){std::vector<std::string>v;std::size_t p=0;for(;;){auto q=s.find('\t',p);if(q==std::string::npos){v.push_back(s.substr(p));break;}v.push_back(s.substr(p,q-p));p=q+1;}return v;}
std::size_t dimensions(const std::string&w){if(w=="linear"||w=="rational"||w=="trig_interaction"||w=="log_radical")return 2;if(w=="polynomial3"||w=="nested3"||w=="exp_product3")return 3;return 5;}
}
int main(int argc,char**argv){if(argc!=3){std::cerr<<"usage: symbolic_assess runs.tsv symbolic.tsv\n";return 2;}std::ifstream in(argv[1]);std::ofstream out(argv[2]);if(!in||!out)return 2;std::string line;if(!std::getline(in,line))return 2;out<<"workload\tarm\tbudget_s\tdataset_seed\tdisposition\tstrict_binary64_same_representation\n";
 while(std::getline(in,line)){auto f=split(line);if(f.size()!=29){std::cerr<<"bad run width "<<f.size()<<"\n";return 1;}const auto d=dimensions(f[0]);std::string disposition="unresolved";bool strict=false;if(!f[26].empty()){try{const auto a=parseExpression(f[4],d),b=parseExpression(f[26],d);strict=a.sameRepresentation(b);if(strict)disposition="proved";else{const auto sa=SymbolicExpression::fromExpression(a),sb=SymbolicExpression::fromExpression(b);const auto cmp=compareSymbolicPolynomials(sa,sb);if(cmp.conclusion==SymbolicEquivalence::DistinctPolynomialForms)disposition="disproved";else if(cmp.conclusion==SymbolicEquivalence::EqualUnderAssumptions&&cmp.leftAssumptions.empty()&&cmp.rightAssumptions.empty())disposition="proved";}}catch(...){disposition="unresolved";}}
 out<<f[0]<<'\t'<<f[1]<<'\t'<<f[2]<<'\t'<<f[3]<<'\t'<<disposition<<'\t'<<(strict?"true":"false")<<'\n';}
}
