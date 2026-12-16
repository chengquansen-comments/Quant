"""CREDIT-REAL-LEADS 1.0. Increment relative to own data, then policy and other axes."""
from turn422 import pd,np,out,rolling,Path
from loans1014 import targets
from itertools import combinations
def assess(d,k,h,left,name):
    extra,fresh=targets[name]
    a=[k,"prior_s","prior_d"]+extra
    b=a+[v for v in "IPMC" if v!=k]+["policy","pol93","pol365"]
    z=rolling(d,a,b,fresh,24,False)
    assert (z["last"]<z.origin).all() and (z.mature==z.origin+h+2).all()
    assert d.loc[z.origin,"exact"].all()
    z["hold"]=d.loc[z.origin,"hold"].values
    z["side"]=np.sign(d.loc[z.origin,fresh[0]].values)
    z["added"]=name;z["axis"]=k;z["h"]=h;z["left"]=left
    years=z.origin.dt.year.to_numpy()
    final=z.mature.dt.year.to_numpy()
    start=z.origin.array.asi8+left
    stop=z.origin.array.asi8+h
    separate=np.zeros(len(z),bool)
    last=-1
    for i,t in enumerate(start):
        if t>=last:
            separate[i]=True;last=stop[i]
    z["separate"]=separate
    info=dict(id=f"SLREAL-{k}-{left}-{h}-{name}",asset=k,added=name,left=left,h=h,n=len(z),independent=sum(separate),first=z.origin.min(),
                end=z.origin.max(),plus=(z.side>0).sum(),minus=(z.side<0).sum(),years=len(np.unique(years)))
    support=len(z)>=60 and info["years"]>=8 and sum(separate)>=20 and min(info["plus"],info["minus"])>=10
    ok=True
    ii,jj=np.where(stop[:,None]<=start[None,:])
    for p,suffix in [(2,""),(1,"_abs")]:
        err=z[["S","C","Sx","Cx","U","hold"]].sub(z.y,axis=0).abs().pow(p)
        avg=err.mean()
        info.update({t+suffix:v for t,v in avg.items()})
        for t in ["S","C"]:
            delta=(err[t]-err[t+"x"]).values
            def gain(mask):
                den=err[t].values[mask].sum()
                return delta[mask].sum()/den if den>0 else np.nan
            best=np.argmax(delta[ii]+delta[jj])
            kept=~np.isin(np.arange(len(z)),[ii[best],jj[best]])
            masks=[(years>q)|(final<q) for q in range(years.min(),final.max()+1)]
            stats=dict(gain=gain(np.ones(len(z),bool)),separate=gain(separate),drop=gain(kept),
                 clean=gain((years>2021)|(final<2020)),omit=min(gain(m) for m in masks if m.any()))
            info.update({t+"_"+n+suffix:w for n,w in stats.items()})
            ok &= stats["gain"]>=(.01 if p==2 else 0) and all(v>0 for v in stats.values()) and avg[t+"x"]<min(avg.U,avg.hold)
    info.update(skill=info["C_gain"],pass_screen=bool(support and ok),outcome="BLOCKED" if not support else ("EXPLORATORY" if ok else "REJECTED"))
    return z,info
def run():
    a=pd.read_csv("r1021/anchors.csv")
    b=pd.read_csv("r1022/targets.csv")
    d=a.merge(b[b.complete],on="origin",validate="one_to_many")
    for col in ["origin","mature"]:d[col]=pd.PeriodIndex(d[col],freq="Q")
    paths=[];scores=[]
    for (left,h,k),g in d.groupby(["left","h","axis"]):
        for name in targets:
            z,info=assess(g.set_index("origin").sort_index(),k,h,left,name)
            paths.append(z);scores.append(info)
    v=pd.concat(paths,ignore_index=True)
    out(v,"r1023/predictions.csv")
    f=pd.DataFrame(scores)
    out(f,"r1024/scores.csv")
    rows=[]
    for (k,name),g in v.groupby(["axis","added"]):
        common=set.intersection(*[set(r.origin) for _,r in g.groupby(["left","h"])])
        for (left,h),r in g.groupby(["left","h"]):
            s=r[r.origin.isin(common)]
            loss=s[["S","C","Sx","Cx","U","hold"]].sub(s.y,axis=0).pow(2).mean()
            rows.append(dict(axis=k,added=name,left=left,h=h,n=len(s),first=s.origin.min(),end=s.origin.max(),
                S_gain=1-loss.Sx/loss.S,C_gain=1-loss.Cx/loss.C,**loss.to_dict()))
    out(pd.DataFrame(rows),"r1025/paired.csv")
    market=pd.read_csv("r1011/origins.csv.gz").query("asset=='Banks_rel' and measure=='return' and regime=='slow'")
    pairs=[]
    for (k,h,name),s in v[v.left.eq(0)&v.h.le(4)].groupby(["axis","h","added"]):
        u=market[(market.h==h*63)&(market.added==name)]
        t=s.copy();t["period"]=t.origin.astype(str)
        x=t.merge(u,on="period",validate="one_to_one",suffixes=("","_stock"))
        m=(x.y-x.C)**2;n=(x.truth-x.C_stock)**2
        improve=m-(x.y-x.Cx)**2;stock=n-(x.truth-x.Cx_stock)**2
        pairs.append(dict(axis=k,added=name,h=h,sessions=63*h,n=len(x),macro=improve.sum()/m.sum(),
          price=stock.sum()/n.sum(),both=((improve>0)&(stock>0)).sum(),rank=improve.rank().corr(stock.rank())))
    out(pd.DataFrame(pairs),"r1026/shared.csv")
    print(len(v),f.outcome.value_counts())
    print(f[f.pass_screen][["id","n","S_gain","C_gain"]])
if __name__=="__main__":run()
