"""US-SEQUENCE v1.0. Timing based on confirmation, never backdated to first crossing."""
from monthly441 import panel,pd,np,out,Path
from functools import lru_cache
from itertools import product
chains=[["P+","M+","C+","I-","P-"],["P-","M-","C-","I+","P+"]]
pairs=[(a,b) for chain in chains for a,b in zip(chain,chain[1:])]
def inputs():
    g=panel()[["ip","p","m","c"]].copy()
    g.columns=list("IPMC")
    return g
def confirm(x,bands):
    states={};events={}
    for k in x:
        eps=bands[k]
        y=x[k].to_numpy()
        s=np.zeros(len(x),dtype=int);ev=s.copy()
        seen=0;last=0
        for i,value in enumerate(y):
            if not np.isfinite(value):
                last=seen=0
                continue
            sign=1 if value>eps else -1 if value< -eps else 0
            if sign and sign==last:
                if seen==-sign:ev[i]=sign
                seen=sign
            s[i]=seen
            last=sign
        states[k]=s
        for sign in [1,-1]:
            events[k+("+" if sign==1 else "-")]=np.where(ev==sign)[0].tolist()
    return states,events
def both(x,a,b):
    v=x[[a[0],b[0]]].notna().all(axis=1).to_numpy()
    return v,np.cumsum(~v)
def match(x,ev,a,b):
    valid,segment=both(x,a,b)
    e=[i for i in ev[a] if valid[i]]
    f=[i for i in ev[b] if valid[i]]
    @lru_cache(None)
    def solve(i,j):
        if i>=len(e) or j>=len(f):return 0,0,0,0,()
        choices=[solve(i+1,j),solve(i,j+1)]
        dis=f[j]-e[i]
        if abs(dis)<=12 and segment[e[i]]==segment[f[j]]:
            n,c,lo,hi,p=solve(i+1,j+1)
            choices.append((n+1,c+abs(dis),lo+int(dis>0),hi+int(dis>0),((e[i],f[j]),)+p))
        # On each continuous segment with a common distance cap, uncrossing
        # paired dates never increases cost. Enumerate chronological solutions.
        best=max((r[0],-r[1]) for r in choices)
        winners=[r for r in choices if (r[0],-r[1])==best]
        n,c,_,_,p=min(winners,key=lambda r:r[-1])
        return n,c,min(r[2] for r in winners),max(r[3] for r in winners),p
    n,c,lo,hi,links=solve(0,0)
    lag=[j-i for i,j in links]
    assert len(links)==n and sum(map(abs,lag))==c
    # Equal-cost non-chronological assignments can tie at zero lag. Scan
    # reachable target bitmasks as well to bound every optimal assignment.
    @lru_cache(None)
    def exact(i,j,mask):
        if i>=len(e) or j>=len(f):return (0,0,0,0)
        while j<len(f) and f[j]<e[i]-12:
            j+=1
            mask>>=1
        candidates=[exact(i+1,j,mask)]
        for u in range(j,len(f)):
            if f[u]>e[i]+12:break
            bit=1<<(u-j)
            if mask&bit or segment[e[i]]!=segment[f[u]]:continue
            nn,cc,l,h=exact(i+1,j,mask|bit)
            inc=int(f[u]>e[i])
            candidates.append((nn+1,cc+abs(f[u]-e[i]),l+inc,h+inc))
        best=max((w[0],-w[1]) for w in candidates)
        winners=[w for w in candidates if (w[0],-w[1])==best]
        return best[0],-best[1],min(w[2] for w in winners),max(w[3] for w in winners)
    nn,cc,lo,hi=exact(0,0,0)
    assert (n,c)==(nn,cc) and lo<=sum(d>0 for d in lag)<=hi
    return dict(source=a,target=b,source_all=len(ev[a]),target_all=len(ev[b]),source_common=len(e),target_common=len(f),
         matched=n,unpaired_source=len(e)-n,unpaired_target=len(f)-n,earlier=sum(d<0 for d in lag),same=lag.count(0),
         later=sum(d>0 for d in lag),later_min=lo,later_max=hi,median=float(np.median(lag)) if n else None,
         total_cost=c),[dict(source=a,target=b,first=x.index[i],second=x.index[j],lag=j-i) for i,j in links]
def forward(x,ev,a,b):
    ok,segment=both(x,a,b)
    available=[t for t in range(12,len(x)-12) if ok[t-12:t+13].all()]
    starts=[t for t in available if t in ev[a]]
    def rate(t,k):
        return int(any(0<u-t<=k for u in ev[b]))
    rows=[]
    for t in starts:
        controls=[s for s in available if s not in ev[a] and x.index[s].month==x.index[t].month]
        v=dict(source=a,target=b,start=x.index[t],prior=int(any(0<t-u<=12 for u in ev[b])),
               same=int(t in ev[b]),control_n=len(controls))
        for k in [3,6,12]:
            v[f"future{k}"]=rate(t,k)
            v[f"control{k}"]=np.mean([rate(g,k) for g in controls]) if controls else None
        rows.append(v)
    r=dict(source=a,target=b,n=len(starts),prior=sum(v["prior"] for v in rows),same=sum(v["same"] for v in rows))
    for h in [3,6,12]:
        r[f"hits{h}"]=sum(rate(t,h) for t in starts)
        r[f"unique{h}"]=len({u for t in starts for u in ev[b] if 0<u-t<=h})
        r[f"share{h}"]=np.mean([rate(t,h) for t in starts]) if starts else None
        r[f"baseline{h}"]=np.mean([v[f"control{h}"] for v in rows]) if starts else None
    return r,rows
def paths(x,ev):
    ok=x.notna().all(axis=1).to_numpy()
    sequence=[];starts=[]
    for order in chains:
        name=" ".join(order)
        for t in ev[order[0]]:
            candidate=[[t]]
            for key in order[1:]:
                candidate=[g+[u] for g in candidate for u in ev[key] if 0<u-g[-1]<=12 and ok[g[-1]:u+1].all()]
            full=t+48<len(x) and ok[t:t+49].all()
            starts.append(dict(order=name,first=x.index[t],paths=len(candidate),complete48=full,
                               complete36=t+36<len(x) and ok[t:t+37].all()))
            for g in candidate:
                sequence.append(dict(order=name,**{f"stage{j}":x.index[v] for j,v in enumerate(g)},months=g[-1]-g[0],complete48=full))
    out(pd.DataFrame(starts),"r518/starts.csv")
    out(pd.DataFrame(sequence,columns=["order","stage0","stage1","stage2","stage3","stage4","months","complete48"]),"r518/paths.csv")
def main():
    x=inputs()
    counts=[];sensitive=[];links=[];detail=[];fwd=[];chosen=[]
    for real,financial in product([0,.1,.25],[0,.05,.1,.25]):
        bands=dict(I=real,P=real,C=financial,M=financial)
        main=real==0 and financial==.1
        for name,g in [("all",x),("no_crises",x.copy())]:
            if name=="no_crises":g.loc[g.index.year.isin([2008,2009,2020,2021])]=np.nan
            states,ev=confirm(g,bands)
            for k,t in ev.items():
                counts.append(dict(real=real,financial=financial,period=name,event=k,n=len(t),
                    years=g.index[t].year.nunique(),dates=" ".join(map(str,g.index[t]))))
            if main and name=="all":
                paths(g,ev)
                z=pd.DataFrame(states,index=x.index)
                z.index.name="known"
                out(z.reset_index(),"r514/states.csv")
            for a,b in pairs:
                m,r=match(g,ev,a,b)
                sensitive.append(dict(real=real,financial=financial,period=name,**m))
                if main and name=="all":
                    links+=r;chosen.append(m)
                    v,points=forward(g,ev,a,b)
                    detail+=points;fwd.append(v)
    out(pd.DataFrame(counts),"r514/support.csv")
    out(pd.DataFrame(chosen),"r515/pairs.csv")
    out(pd.DataFrame(links),"r515/dates.csv")
    out(pd.DataFrame(sensitive),"r516/variants.csv")
    out(pd.DataFrame(fwd),"r517/forward.csv")
    out(pd.DataFrame(detail),"r517/origins.csv")
    print(pd.DataFrame(chosen)[["source","target","source_all","target_all","matched","earlier","same","later_min","later_max","median"]].to_string(index=False))
    print(pd.DataFrame(fwd)[["source","target","n","prior","hits6","unique6","share6","baseline6"]].round(3).to_string(index=False))
if __name__=="__main__":main()
