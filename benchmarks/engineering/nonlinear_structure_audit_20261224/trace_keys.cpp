#include <SymbolicRegression.hpp>
#include <ExpressionParsing.hpp>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>
std::vector<std::string> split(const std::string&s){std::vector<std::string>v;std::string x;for(char c:s){if(c=='\t'){v.push_back(x);x.clear();}else x.push_back(c);}v.push_back(x);return v;}
int main(int argc,char**argv){if(argc!=2)return 2;std::ifstream in(argv[1]);std::string line;std::size_t dims=0;while(std::getline(in,line)){auto f=split(line);if(f[0]=="RUN"){auto w=f[1];dims=w=="feynman5"?5:(w=="nested3"||w=="exp_product3"?3:2);continue;}if((f[0]=="PROPOSAL"&&f.size()>=10)||(f[0]=="MEMBER"&&f.size()>=6)){const auto text=f[0]=="PROPOSAL"?f[9]:f[5];try{ExpressionLimits limits{31,8,2};auto e=parseExpression(text,dims,{},limits);std::cout<<(f[0]=="PROPOSAL"?"PKEY":"MKEY")<<'\t'<<f[1]<<'\t'<<f[2]<<'\t'<<genetik_detail::expressionStructureKey(e)<<'\n';}catch(const std::exception&e){std::cerr<<argv[1]<<": "<<e.what()<<"\n";return 1;}}}}
