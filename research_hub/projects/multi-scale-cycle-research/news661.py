"""US-NEWS-NOISE v1.0: historical revisions known at the forecast date."""
from dispersion449 import panel
from cycle416 import load
from long436 import assets,features
from expect429 import pd,np,compare,out,rolling
def build(f,t,k):
    def rate(q,v):
        if v not in t.columns or v>f.index.max():return np.nan
        a=t.loc[q-1:q,v]
        return 400*np.log(a.iloc[1]/a.iloc[0]) if len(a)==2 and a.notna().all() else np.nan
    records=[]
    for q in f.index:
        now=q-1
        change=[rate(q-j,q)-rate(q-j,q-1) for j in [2,3,4,5]]
        records.append(dict(q=q,latest=rate(now,q),next=rate(now,q+1)-rate(now,q),
            later=rate(now,q+4)-rate(now,q),revision=change[0],mean_revision=np.mean(change[1:]),
            abs_revision=np.mean(np.abs(change[1:])),year=sum(rate(q-j,q) for j in range(1,5))*.25))
    a=pd.DataFrame(records).set_index("q")
    a["d1"]=a.revision.shift()
    a["d2"]=a.revision.shift(2)
    a["err"]=a.latest-100*np.log1p(f[k+"now"].shift()/100)
    a["first"]=100*np.log1p(f[k+"known"]/100)
    a["width"]=f[k+"width"]
    a["current"]=100*np.log1p(f[k+"now"]/100)
    a["fc"]=100*np.log1p(f[k+"next"]/100)
    a["next_error"]=100*np.log1p(f[k+"first"].shift(-1)/100)-a.fc
    for j in [2,3,4]:a["Q"+str(j)]=(a.index.quarter==j).astype(float)
    return a
def audit(a,k):
    checks=[]
    for label,g in [("all",a),*[(str(y),g) for y,g in a.groupby(a.index.year//10*10)]]:
        v=g.dropna(subset=["latest","first"])
        check=abs(v.latest-v["first"])
        checks.append(dict(series=k,period=label,complete=len(v),max_gap=check.max(),over_001=(check>.001).sum(),
              vintage_only=(g.latest.notna()&g["first"].isna()).sum(),first_only=(g.latest.isna()&g["first"].notna()).sum()))
    return checks
def assess(a,s,c,add,idx,k):
    z=rolling(a[a.mature<=pd.Period("2026Q3")],s,c,add,40,False)
    assert (z["last"]<z.origin).all() and (z.mature<=pd.Period("2026Q3")).all()
    r,ok=compare(z)
    checks=[]
    threshold=len(z)>=100 and r["years"]>=20
    for power in [1,2]:
        loss=z[["S","C","Sx","Cx"]].sub(z.y,axis=0).abs().pow(power)
        r["zero"+str(power)]=float(abs(z.y).pow(power).mean())
        ok=ok and r["zero"+str(power)]>max(loss.Sx.mean(),loss.Cx.mean())
        masks=[("early",z.origin.dt.year<2000),("late",z.origin.dt.year>=2000)]
        if idx==658:masks.extend(("phase"+str(i),z.origin.array.asi8%4==i) for i in range(4))
        for name,m in masks:
            if not m.any():continue
            b=loss[m].sum()
            gs,gc=1-b.Sx/b.S,1-b.Cx/b.C
            ok=ok and min(gs,gc)>0
            checks.append(dict(series=k,block=idx,power=power,name=name,n=m.sum(),S_gain=gs,C_gain=gc))
    return dict(id=k,asset=k,n=len(z),skill=r["C_gain"],pass_screen=bool(ok and threshold),
       outcome="BLOCKED" if not threshold else "EXPLORATORY" if ok else "REJECTED",**r),checks,z.assign(series=k)
def main():
    f=panel()
    d={k:build(f,v,k) for k,v in zip("gp",load())}
    out(pd.DataFrame(sum([audit(g,k) for k,g in d.items()],[])),"r656/checks.csv")
    amounts=[];subsets=[]
    fields=["mean_revision","abs_revision"]
    for idx in [657,658,660]:
        stats=[];frames=[]
        for k,g in d.items():
            if idx==660:
                a=g.assign(y=g.next_error,mature=g.index+2)
                s=["current","fc"]
                c=s+["err","year","width"]
                add=fields+["revision"]
            else:
                h=1 if idx==657 else 4
                a=g.assign(y=g["next" if h==1 else "later"],mature=g.index+h)
                s=["latest","err"]
                c=s+["revision","d1","d2","year","Q2","Q3","Q4"]
                add=fields
            rec,t,z=assess(a,s,c,add,idx,k)
            stats.append(rec);subsets+=t;frames.append(z)
            if idx!=660:
                for q,b in z.groupby(z.mature.dt.quarter):
                    diff=(b.C-b.y)**2-(b.Cx-b.y)**2
                    amounts.append(dict(series=k,block=idx,confirmation_quarter=q,n=len(b),changed=b.y.abs().gt(.001).sum(),
                              median_abs=b.y.abs().median(),share=b.y.pow(2).sum()/z.y.pow(2).sum(),
                              top=b.origin.loc[b.y.abs().idxmax()],gain=diff.sum()))
        report(idx,stats,frames)
    out(pd.DataFrame(amounts),"r659/season.csv")
    r=assets()
    stats=[];forecasts=[]
    for k in ["market","Chips","Banks","Oil","Util","Gold"]:
        a=features(k,r,f)
        s=["recent"]
        c=s+["annual","risk","gnext","pnext"]
        add=[]
        for key,v in d.items():
            for name in fields:
                a[key+name]=v[name]
                add.append(key+name)
        rec,t,z=assess(a,s,c,add,661,k)
        stats.append(rec);subsets+=t;forecasts.append(z)
    report(661,stats,forecasts)
    out(pd.DataFrame(subsets),"r659/subsets.csv")
def report(i,stats,z):
    scores=pd.DataFrame(stats)
    out(scores,f"r{i}/scores.csv")
    out(pd.concat(z,ignore_index=True),f".local/news{i}.csv")
    print(i,scores[["id","n","S_gain","C_gain","C_year","C_ex","outcome"]].round(4).to_string(index=False))
if __name__=="__main__":main()
