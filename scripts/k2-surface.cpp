// Bidirectional area-weighted sampling. Positions in metres, distances in mm.
#include <cmath>
#include <algorithm>
#include <numeric>
#include <vector>
#include <random>
#include <cstdio>
#include <cassert>
using namespace std;
struct P{
 double x[3];double& operator[](int i){return x[i];}
 P operator-(P v){return {x[0]-v[0],x[1]-v[1],x[2]-v[2]};}
 P operator+(P v){return {x[0]+v[0],x[1]+v[1],x[2]+v[2]};}
 P operator*(double a){return {x[0]*a,x[1]*a,x[2]*a};}
 double dot(P v){return x[0]*v[0]+x[1]*v[1]+x[2]*v[2];}
 P cross(P v){return {x[1]*v[2]-x[2]*v[1],x[2]*v[0]-x[0]*v[2],x[0]*v[1]-x[1]*v[0]};}
 double sq(){return dot(*this);}
};
struct F{unsigned i[3];};
double edge(P p,P d){return (p-d*clamp(p.dot(d)/max(d.sq(),1e-40),0.,1.)).sq();}
double distance2(P p,P a,P b,P c){
 P u=b-a,v=c-a,n=u.cross(v),q=p-a;
 if(n.sq()>1.e-34&&u.cross(q).dot(n)>=0&&(c-b).cross(p-b).dot(n)>=0&&q.cross(v).dot(n)>=0)
 return q.dot(n)*q.dot(n)/n.sq();
 return min({edge(q,u),edge(q,v),edge(p-b,c-b)});
}
struct Node{
 P lo={1e9,1e9,1e9},hi={-1e9,-1e9,-1e9};int start,end,L=-1,R=-1;
 double lower(P p){double d=0;for(int j=0;j<3;j++){double h=max({lo[j]-p[j],p[j]-hi[j],0.});d+=h*h;}return d;}
};
struct Mesh{
 vector<P> v;vector<F> f;vector<Node> tree;int deg=0;
 Mesh(int n,int m):v(n),f(m){
  vector<float> raw(n*3);assert(fread(raw.data(),12,n,stdin)==n);assert(fread(f.data(),12,m,stdin)==m);
  for(int i=0;i<n;i++)for(int j=0;j<3;j++)v[i][j]=raw[3*i+j];
 }
 int build(int s,int e){
  int k=tree.size();Node a;a.start=s;a.end=e;
  for(int i=s;i<e;i++)for(auto j:f[i].i)for(int d=0;d<3;d++){a.lo[d]=min(a.lo[d],v[j][d]);a.hi[d]=max(a.hi[d],v[j][d]);}
  tree.push_back(a);
  if(e-s>10){
   P span=a.hi-a.lo;int d=max_element(span.x,span.x+3)-span.x;
   auto c=[&](F z){return v[z.i[0]][d]+v[z.i[1]][d]+v[z.i[2]][d];};
   int m=(s+e)/2;nth_element(f.begin()+s,f.begin()+m,f.begin()+e,[&](F u,F w){return c(u)<c(w);});
   int l=build(s,m),r=build(m,e);tree[k].L=l;tree[k].R=r;
  }
  return k;
 }
 double query(int i,P p,double best){
  Node& n=tree[i];
  if(n.L<0){
   for(int j=n.start;j<n.end;j++){auto t=f[j].i;best=min(best,distance2(p,v[t[0]],v[t[1]],v[t[2]]));}
  }else{
   int l=n.L,r=n.R;double a=tree[l].lower(p),b=tree[r].lower(p);
   if(a>b){swap(a,b);swap(l,r);}
   if(a<best)best=query(l,p,best);
   if(b<best)best=query(r,p,best);
  }
  return best;
 }
};
mt19937 gen(24011);
void run(Mesh& a,Mesh& b,int id,int far,int reverse){
 vector<double> w;double area=0;
 for(auto f:a.f){P p=a.v[f.i[0]];double m=.5*sqrt((a.v[f.i[1]]-p).cross(a.v[f.i[2]]-p).sq());if(!m)a.deg++;area+=m;w.push_back(area);}
 b.build(0,b.f.size());
 int n=max(3500,min(100000,(int)(area*10000)));
 uniform_real_distribution<double> u(0,1);
 for(int i=0;i<n;i++){
  int j=lower_bound(w.begin(),w.end(),area*((i+u(gen))/n))-w.begin();
  auto t=a.f[j].i;double x=u(gen),y=u(gen);if(x+y>1){x=1-x;y=1-y;}
  P p=a.v[t[0]]*(1-x-y)+a.v[t[1]]*x+a.v[t[2]]*y;
  double r[4]={double(id),double(far),double(reverse),sqrt(b.query(0,p,1e9))*1000};
  fwrite(r,sizeof(double),4,stdout);
 }
 fprintf(stderr,"%d %d %d %d %.6f %d\n",id,far,reverse,n,area,a.deg);
}
int main(){unsigned h[6];while(fread(h,4,6,stdin)==6){Mesh a(h[2],h[3]),b(h[4],h[5]);run(a,b,h[0],h[1],0);run(b,a,h[0],h[1],1);}assert(feof(stdin));}
