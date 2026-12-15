"""US-LEAD-MATRIX v1.0. Conditional and stand-alone information, direct horizons."""
from month437 import data,pd,np,out
from turn422 import metrics,valid,Path
from itertools import permutations
axes=["ip","infl","m","c"]
labels=dict(ip="I",infl="P",m="M",c="C")
def columns(k):return [k,k+"3"]
def prepare():
    f=data().loc[:"2026-11",axes].copy()
    audit=[]
    for k in axes:
        f[k+"3"]=f[k].shift(3)
        f[k+"sd"]=f[k].rolling(60,min_periods=60).std(ddof=0)
        s=f[k].dropna()
        audit.append(dict(axis=k,first=s.index.min(),last=s.index.max(),n=len(s),
            missing=" ".join(map(str,f.index[f[k].isna()])),source="FRED-MD",lag_months=2))
    out(pd.DataFrame(audit),"r593/availability.csv")
    return f
def model(f,source,key,h):
    full=sum([columns(k) for k in axes],[])
    a=f[full].assign(y=f[key].shift(-h),sd=f[key+"sd"]).dropna(subset=full+["y"])
    X=a[full].values;Y=a.y.values
    simple=columns(key)
    other=[k for k in full if k not in columns(source)]
    subsets={"S":simple,"Sx":simple+columns(source),"C":other,"Cx":full}
    ids={k:[full.index(s) for s in v] for k,v in subsets.items()}
    rows=[]
    for i,t in enumerate(a.index):
        n=int(a.index.searchsorted(t-h))
        if n<84:continue
        tr=Y[:n]
        row=dict(origin=t,mature=t+h,last=a.index[n-1]+h,y=Y[i],n_train=n,U=tr.mean(),
            hold=a[key].iloc[i],sd=a.sd.iloc[i])
        assert row["last"]<t and t+h<=pd.Period("2026-11")
        for name,col in ids.items():
            x=X[:n,col]
            mu=x.mean(0)
            scale=x.std(0)
            scale[scale<1e-12]=1
            u=(x-mu)/scale
            beta=np.linalg.solve(u.T@u+4*np.eye(len(col)),u.T@(tr-tr.mean()))
            row[name]=tr.mean()+((X[i,col]-mu)/scale)@beta
            if name=="Cx":
                row["current"]=beta[full.index(source)]
                row["prior"]=beta[full.index(source+"3")]
        rows.append(row)
    return pd.DataFrame(rows)
def measure(z,s,k,h):
    summary={};groups=[];signs=[];norm=[];ok=True
    ident=labels[s]+"_to_"+labels[k]
    for power in [2,1]:
        r=metrics(z,power)
        e=z[["U","S","C","Sx","Cx","hold"]].sub(z.y,axis=0).abs().pow(power)
        r["hold"]=e.hold.mean()
        ok=ok and valid(r) and max(r["Sx"],r["Cx"])<r["hold"]
        if power==2:ok=ok and min(r["S_gain"],r["C_gain"])>=.01
        for b in ["S","C"]:
            delta=e[b]-e[b+"x"]
            m=delta.rolling(12).sum().to_numpy()
            top,i,j=max((m[i]+m[j],i,j) for i in range(11,len(z)-12) for j in range(i+12,len(z)))
            keep=np.ones(len(z),dtype=bool)
            keep[i-11:i+1]=False;keep[j-11:j+1]=False
            r["block_"+b]=(delta.sum()-top)/e[b][keep].sum()
            ok=ok and r["block_"+b]>0
        crisis=((z.origin.dt.year<=2009)&(z.mature.dt.year>=2008))|((z.origin.dt.year<=2021)&(z.mature.dt.year>=2020))
        sub=[("historical",z.origin<pd.Period("2015-02")),("published",z.origin>=pd.Period("2015-02")),
             ("no_crises",~crisis)]+[("phase"+str(j),z.origin.array.asi8%3==j) for j in range(3)]
        for sample,idx in sub:
            loss=e[idx].sum()
            gs=1-loss.Sx/loss.S
            gc=1-loss.Cx/loss.C
            groups.append(dict(id=ident,h=h,power=power,sample=sample,n=int(idx.sum()),S_gain=gs,C_gain=gc))
            if sample!="historical":ok=ok and min(gs,gc)>0
        if power==2:summary.update(r)
        else:summary.update({"mae_"+name:v for name,v in r.items() if name not in ["first","final","years"]})
        active=z.sd.notna()&z.sd.gt(0)
        scaled=e[active].div(z.sd[active].pow(power),axis=0).mean()
        norm.append(dict(id=ident,h=h,power=power,n=int(active.sum()),
             S_gain=1-scaled.Sx/scaled.S,C_gain=1-scaled.Cx/scaled.C))
    for name,g in [("all",z),("published",z[z.origin>=pd.Period("2015-02")])]:
        for j in ["current","prior"]:
            signals=np.sign(g[j])
            signs.append(dict(id=ident,h=h,period=name,term=j,n=len(g),positive=signals.gt(0).sum(),
                  negative=signals.lt(0).sum(),flips=(signals.diff().abs()==2).sum(),
                  q10=g[j].quantile(.1),median=g[j].median(),q90=g[j].quantile(.9)))
    enough=len(z)>=120 and summary["years"]>=10
    row=dict(id=ident,asset=labels[k],n=len(z),skill=summary["C_gain"],pass_screen=bool(ok and enough),
       outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED",**summary)
    return row,groups,signs,norm
def run():
    f=prepare()
    groups=[];signs=[];norm=[];clock=[]
    for i,h in enumerate([5,8,14],594):
        rows=[];full={};panels=[]
        for s,k in permutations(axes,2):
            z=model(f,s,k,h)
            if k in full:
                assert z[["origin","mature","n_train","y","S","Cx"]].equals(full[k])
            else:
                full[k]=z[["origin","mature","n_train","y","S","Cx"]]
                clock.append(dict(axis=k,h=h,first=z.origin.min(),last=z.origin.max(),
                    last_input=z.origin.max()-2,start=z.origin.max()+h-4,end=z.origin.max()+h-2,
                    mature=z.mature.max(),rows=len(z),ordering_verified=True))
            r,g,c,n=measure(z,s,k,h)
            rows.append(r);groups+=g;signs+=c;norm+=n
            panels.append(z.assign(id=r["id"]))
        result=pd.DataFrame(rows)
        out(result,f"r{i}/scores.csv")
        out(pd.concat(panels,ignore_index=True),f".local/lead{i}.csv")
        print(i,result[["id","n","S_gain","C_gain","C_year","block_C","outcome"]].round(4).to_string(index=False))
    out(pd.DataFrame(groups),"r597/comparison.csv")
    out(pd.DataFrame(signs),"r598/direction.csv")
    out(pd.DataFrame(norm),"r599/scaled.csv")
    out(pd.DataFrame(clock),"r600/calendar.csv")
if __name__=="__main__":run()
