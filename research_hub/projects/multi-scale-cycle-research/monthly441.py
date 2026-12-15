"""MONTHLY-TURN v1.0. Predict signs of future full three-month windows."""
from turn422 import rolling,metrics,corr,valid,permutations
from month437 import data,out,pd,np,Path
axes=["ip","p","m","c"]
real=["hours","claims","permit"]
def panel():
    f=data().loc[:"2026-11"].copy()
    f["p"]=f.infl-f.infl_old
    assert (f.vintage.dropna()+1==f.dropna(subset=["vintage"]).index).all()
    return f
def pairwise(f):
    rows=[]
    for sample,d in [("whole",f),("published",f.loc["2015-02":])]:
        for x,y in permutations(axes,2):
            for h in (1,3,6,12):
                valid=d[[x,y]].notna().all(axis=1).rolling(h+1).sum().shift(-h).eq(h+1)
                v=pd.DataFrame(dict(x=d[x],future=d[y].shift(-h),current=d[y]))[valid]
                clean=v[((v.index+h).year<2020)|(v.index.year>2021)]
                rows.append(dict(sample=sample,x=x,y=y,h=h,n=len(v),rank=corr(v,False),
                         partial=corr(v,True),ex2020=corr(clean,True),n_clean=len(clean)))
    return pd.DataFrame(rows)
def matrix(f,k,block):
    a=f.copy()
    a["d"]=np.sign(a[k])
    a["lag"]=a[k].shift()
    a["mature"]=a.index+6
    target=a.d
    complete=target.rolling(7).count().shift(-6).eq(7)&target.ne(0)
    a["y"]=((target*target.shift(-5)<0)&(target*target.shift(-6)<0)).astype(float).where(complete)
    # Never passed into features. Diagnostic time clock only.
    a["hidden"]=((target*target.shift(-1)<0)|(target*target.shift(-2)<0)).where(complete)
    s=[k,"d"]
    c=s+["lag","slope","u"]
    left=[x for x in axes if x!=k]
    if block==440:return a,s+left,c+left,real
    return a,s,c,left
def runs(s):
    return int((s&~s.shift(fill_value=False)).sum())
def detail(z):
    mask=z.set_index("origin")
    x=mask.reindex(pd.period_range(mask.index.min(),mask.index.max(),freq="M"))
    return dict(n=len(z),n_pos=int(z.y.sum()),runs=runs(x.y.eq(1)),
        up=runs(x.y.eq(1)&x.d.lt(0)),down=runs(x.y.eq(1)&x.d.gt(0)),
        hidden=int((z.hidden&z.y.eq(1)).sum()))
def skill(z,k):
    base=((z[k]-z.y)**2).sum()
    return float(1-((z[k+"x"]-z.y)**2).sum()/base) if base>0 else None
def screen(f,i):
    records=[];pred=[];sub=[]
    for k in axes:
        a,s,c,extra=matrix(f,k,i)
        # 84 mature observations and 10 events in each class before the first live fit.
        b=a.dropna(subset=s+c+extra+["y"])
        z=rolling(b,s,c,extra,84,True)
        counts=b.y.cumsum()
        pos=counts.reindex(pd.PeriodIndex(z.origin)-7,method="ffill").to_numpy()
        z=z[(pos>=10)&(z.n_train-pos>=10)].copy()
        assert not z.empty and (z.mature<=f.index.max()).all()
        z["d"]=a.d.loc[z.origin].values
        z["hidden"]=a.hidden.loc[z.origin].astype(bool).values
        z["phase"]=z.origin.array.asi8%6
        z["axis"]=k;z["round"]=i
        pred.append(z)
        r=metrics(z)
        u=detail(z)
        eligible=u["n"]>=120 and u["n_pos"]>=30 and u["runs"]>=10 and min(u["up"],u["down"])>=5
        modern=z[z.origin>=pd.Period("2015-02")]
        ok=eligible and valid(r) and min(skill(modern,k0) for k0 in ["C","S"])>0
        records.append(dict(id=k,asset="US_monthly_"+k,skill=r["C_gain"],pass_screen=bool(ok),
            outcome="EXPLORATORY" if ok else "REJECTED" if eligible else "BLOCKED",**u,**r))
        for name,g in [("all",z),("published",modern),("visible_only",z[~z.hidden]),("already_opposite",z[z.hidden]),
                       *[("phase"+str(j),z[z.phase==j]) for j in range(6)],
                       *[(str(y),g) for y,g in z.groupby(z.origin.dt.year)]]:
            if len(g):
                sub.append(dict(block=i,axis=k,sample=name,n=len(g),events=int(g.y.sum()),
                            S_gain=skill(g,"S"),C_gain=skill(g,"C")))
    result=pd.DataFrame(records)
    out(result,f"r{i}/scores.csv")
    out(pd.concat(pred,ignore_index=True),f"r{i}/predictions.csv")
    print(i,result[["id","n","n_pos","runs","up","down","hidden","C_gain","S_gain","C_trim","C_year","outcome"]].round(4).to_string(index=False))
    return pd.DataFrame(sub)
if __name__=="__main__":
    f=panel()
    out(pairwise(f),"r438/lead.csv")
    out(pd.concat([screen(f,i) for i in [439,440]],ignore_index=True),"r441/dissection.csv")
