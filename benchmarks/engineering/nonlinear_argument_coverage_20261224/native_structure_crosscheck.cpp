#include <ExpressionParsing.hpp>
#include <algorithm>
#include <array>
#include <fstream>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <vector>
namespace {
using Vars=std::set<std::size_t>;using Calls=std::vector<std::pair<ExpressionKind,Vars>>;
std::vector<std::string> split(const std::string&s){std::vector<std::string>v;std::stringstream q(s);std::string x;while(std::getline(q,x,'\t'))v.push_back(x);return v;}
std::size_t dims(const std::string&w){if(w=="feynman5")return 5;if(w=="polynomial3"||w=="nested3"||w=="exp_product3")return 3;return 2;}
Calls calls(const Expression&e){std::vector<Vars> stack;Calls out;for(const auto&n:e.nodes()){const auto k=n.kind();const auto a=expressionArity(k);if(k==ExpressionKind::Variable){stack.push_back({n.variableIndex()});continue;}if(k==ExpressionKind::Constant){stack.emplace_back();continue;}if(stack.size()<a)throw std::runtime_error("invalid postfix stack");Vars vars;for(std::size_t i=0;i<a;++i){auto x=std::move(stack.back());stack.pop_back();vars.insert(x.begin(),x.end());}if(k==ExpressionKind::Sin||k==ExpressionKind::Cos||k==ExpressionKind::Log||k==ExpressionKind::Exp||k==ExpressionKind::Sqrt)out.emplace_back(k,vars);stack.push_back(std::move(vars));}if(stack.size()!=1)throw std::runtime_error("postfix stack not singular");return out;}
bool matches(const std::pair<ExpressionKind,Vars>&need,const Calls&got){return std::any_of(got.begin(),got.end(),[&](const auto&f){return f.first==need.first&&std::includes(f.second.begin(),f.second.end(),need.second.begin(),need.second.end());});}
std::string op(ExpressionKind k){return k==ExpressionKind::Sin?"sin":k==ExpressionKind::Cos?"cos":k==ExpressionKind::Log?"log":k==ExpressionKind::Exp?"exp":"sqrt";}
}
int main(int argc,char**argv){auto required=calls(parseExpression("sin(x0*x1)",2));if(required.size()!=1||!matches(required.front(),calls(parseExpression("sin(x0+x1+x2)",3)))||matches(required.front(),calls(parseExpression("sin(x0)+sin(x1)",2))))throw std::runtime_error("native split-argument control failed");if(argc!=3){std::cerr<<"runs.tsv stages.tsv\n";return 2;}std::ifstream ri(argv[1]),si(argv[2]);if(!ri||!si)return 2;std::string line;std::getline(ri,line);std::map<std::string,std::vector<std::pair<ExpressionKind,Vars>>> req;while(std::getline(ri,line)){auto f=split(line);if(f.size()<27)throw std::runtime_error("run columns");const auto id=f[0]+"-"+f[1]+"-"+f[3]+"-"+f[2];auto e=parseExpression(f[4],dims(f[0]));auto c=calls(e);req.emplace(id,std::move(c));}std::getline(si,line);std::map<std::pair<std::string,std::string>,std::vector<std::vector<bool>>> got;std::size_t parsed=0;while(std::getline(si,line)){auto f=split(line);if(f.size()!=14)throw std::runtime_error("stage columns");auto it=req.find(f[0]);if(it==req.end())continue;const auto e=parseExpression(f[13],dims(f[0].substr(0,f[0].find('-'))));auto c=calls(e);std::vector<bool> flags;for(const auto&n:it->second)flags.push_back(matches(n,c));if(f[5]!="inf"&&f[5]!="nan")got[{f[0],f[1]}].push_back(std::move(flags));++parsed;}
std::cout<<"native_parsed_stage_expressions\t"<<parsed<<"\n";for(const std::string stage:{"raw_initial","generation_zero_prepared","generation_zero_best","evolution_best","final_returned"}){std::map<std::string,std::vector<std::pair<ExpressionKind,Vars>>> family;for(const auto&[id,r]:req){auto name=id.substr(0,id.find('-'));if(!r.empty())family[name]=r;}for(const auto&[name,r]:family){std::size_t count=0,pool=0,same=0;std::array<std::size_t,5> hit{};for(const auto&[id,needed]:req){if(id.rfind(name+"-",0)!=0)continue;auto it=got.find({id,stage});if(it==got.end()||it->second.empty())continue;++count;std::vector<bool> any(needed.size(),false);for(const auto&expr:it->second){bool all=true;for(std::size_t i=0;i<expr.size();++i){any[i]=any[i]||expr[i];all=all&&expr[i];}same+=all;}bool allPool=true;for(std::size_t i=0;i<any.size();++i){hit[i]+=any[i];allPool=allPool&&any[i];}pool+=allPool;}std::cout<<name<<'\t'<<stage<<'\t'<<count<<'\t';for(std::size_t i=0;i<r.size();++i)std::cout<<(i?",":"")<<hit[i];std::cout<<'\t'<<pool<<'\t'<<same<<'\n';}}
}
