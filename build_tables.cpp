#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <fstream>
#include <iostream>
#include <map>
#include <vector>
#include <string>
using namespace std;
constexpr int N=200;
struct Event {int gain, next; double p;};
vector<Event> ev[6];
double bust[6];
int cnt[7];
int score(int &used){
    if(cnt[1]&&cnt[2]&&cnt[3]&&cnt[4]&&cnt[5]){used=5;return 125;}
    if(cnt[2]&&cnt[3]&&cnt[4]&&cnt[5]&&cnt[6]){used=5;return 250;}
    int s=0; used=0;
    for(int f=1;f<=6;++f){
        int c=cnt[f],base=f==1?100:f*10;
        if(c>=3){s+=base*(c==3?1:c==4?2:10);used+=c;}
        else if(f==1||f==5){s+=c*(f==1?10:5);used+=c;}
    }
    return s;
}
void enumerate(int n,int depth,map<pair<int,int>,int>& freq){
    if(depth==n){
        int used=0,g=score(used),left=n-used;
        freq[{g/5,left?left:5}]++;
        return;
    }
    for(int x=1;x<=6;x++){cnt[x]++;enumerate(n,depth+1,freq);cnt[x]--;}
}
struct V { double v, d; };
double w[N][N];
bool pits, hot;
int minimum(int a){
    if(pits){
        if(a==0)return 10;
        if(a>=40&&a<60)return 60-a;
        if(a>=120&&a<140)return 140-a;
    }
    return 1;
}
// Value of a turn and its derivative with respect to the value q of a failed turn.
V solve(int a,int b,double q){
    int cap=N-a, least=minimum(a);
    V data[N+1][6];
    double stop[N+1];
    for(int t=0;t<cap;t++)stop[t]=1-w[b][a+t];
    stop[cap]=1;
    for(int n=1;n<=4;n++)data[cap][n]={1,0};
    if(hot){
        double ph=0;
        for(auto e:ev[5])if(e.next==5)ph+=e.p;
        double pb=bust[5];
        data[cap][5]={(1-pb-ph+pb*q)/(1-ph),pb/(1-ph)};
    }else data[cap][5]={1,0};
    for(int t=cap-1;t>=0;t--){
        for(int n=1;n<=5;n++){
            if(t==0&&n!=5) continue;
            V r{q*bust[n],bust[n]};
            for(auto e:ev[n]){
                const V &x=data[min(t+e.gain,cap)][e.next];
                r.v+=e.p*x.v; r.d+=e.p*x.d;
            }
            if(t>=least&&(!hot||n!=5)&&stop[t]>=r.v)
                data[t][n]={stop[t],0};
            else data[t][n]=r;
        }
    }
    return data[0][5];
}
int main(int argc,char**argv){
    if(argc!=4){cerr<<"usage: build_tables OUTPUT pits[0/1] hot[0/1]\n";return 1;}
    pits=stoi(argv[2]);hot=stoi(argv[3]);
    for(int n=1;n<=5;n++){
        map<pair<int,int>,int> counts;enumerate(n,0,counts);
        double total=pow(6,n);
        for(auto [k,c]:counts){
            if(k.first==0)bust[n]=c/total;
            else ev[n].push_back({k.first,k.second,c/total});
        }
        cerr<<n<<": bust="<<bust[n]<<", outcomes="<<ev[n].size()<<"\n";
    }
    int maxit=0; double residual=0;
    for(int a=N-1;a>=0;a--){
        for(int b=N-1;b>=a;b--){
            // All positive-score bank transitions go to pairs already computed.
            double va=0.5,vb=0.5;
            bool converged=false;
            for(int i=0;i<60;i++){
                V x=solve(a,b,1-vb), y=a==b?x:solve(b,a,1-va);
                double err=max(abs(x.v-va),abs(y.v-vb));
                if(err<1e-12){maxit=max(maxit,i+1);residual=max(residual,err);converged=true;break;}
                double A=x.v+x.d*vb,B=y.v+y.d*va;
                double denom=1-x.d*y.d;
                if(denom<1e-12){cerr<<"singular\n";return 2;}
                if(a==b){va=vb=A/(1+x.d);}
                else{
                    va=clamp((A-x.d*B)/denom,0.,1.);
                    vb=clamp((B-y.d*A)/denom,0.,1.);
                }
            }
            if(!converged){cerr<<"not converged at "<<a<<","<<b<<"\n";return 3;}
            w[a][b]=va;w[b][a]=vb;
        }
        if(a%50==0)cerr<<"row "<<a<<" done\n";
    }
    ofstream out(argv[1],ios::binary);
    for(auto &row:w)for(double p:row){float x=p;out.write((char*)&x,sizeof(x));}
    cerr<<"Initial P="<<w[0][0]<<" max iterations="<<maxit<<" max residual="<<residual<<"\n";
}
