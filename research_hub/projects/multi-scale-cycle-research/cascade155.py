from diffusion151 import feature,pd,np,prices,write,lock,Path
from screen import panel
from calendar28 import ridge
from validate30 import paired
def data():
    p,q,buy,ok=feature(include_paths=True)
    cols=p.columns.difference(["BTCUSDT","ETHUSDT"])
    p,q,buy,ok=[v[cols] for v in (p,q,buy,ok)]
    count=ok.sum(axis=1)
    valid=count.ge(20)
    f=panel("BTCUSDT",prices["BTCUSDT"])[0][["t","dd","v","down","ew"]].reindex(p.index)
    f["n"]=count
    f["end"]=p.index.to_series().shift(-7)
    # Keep every member selected at the origin. Missing outcomes widen bounds.
    positive=pd.DataFrame(False,index=p.index,columns=p.columns)
    missing=positive.copy()
    for t in range(1,8):
        next_day=p.shift(-t)
        positive|=next_day.le(.93*p)
        missing|=next_day.isna()
    f["lower"]=(ok&positive).sum(axis=1)/count
    f["upper"]=(ok&(positive|missing)).sum(axis=1)/count
    f.loc[~valid|f.end.isna(),["lower","upper"]]=np.nan
    f["unknown"]=(ok&~positive&missing).sum(axis=1)
    assert np.allclose((f.upper-f.lower).dropna(),(f.unknown/count).loc[f.upper.dropna().index])
    r=np.log(p).diff(7).where(ok)
    assert r.notna().sum(axis=1).equals(count)
    f["trend"]=r.mean(axis=1)
    f["dispersion"]=r.std(axis=1)
    f["negative"]=r.le(np.log(.93)).sum(axis=1)/count
    for key,values in [("flow",2*buy/q-1),("ret",np.log(p).diff()),("volume",np.log(q).diff())]:
        v=values.where(ok)
        assert v.notna().sum(axis=1).equals(count)
        f[key]=v.mean(axis=1).where(valid).shift()
    for col in ["lower","upper"]:
        f["lag_"+col]=f[col].shift(7)
    f=f[valid&f.end.notna()].copy()
    lock(f,"r154/inputs.json")
    return f
def forecast(f,col,start="2019",stop="2024"):
    a=f.assign(y=f[col],lag=f["lag_"+col]).dropna()
    a=a[a.end<stop]
    s=["lag"]
    c=s+["trend","dispersion","negative","t","dd","v","down","ew"]
    parts=[]
    for q,g in a[a.index>=start].groupby(lambda t:t.to_period("Q")):
        tr=a[a.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["y","end","lag"]].copy()
        z["U"]=tr.y.mean()
        z["last_train_end"]=tr.end.max()
        for model,cols in [("S",s),("C",c),("Splus",s+["flow"]),("Cplus",c+["flow"]),("price",c+["ret"]),("volume",c+["volume"])]:
            z[model]=np.clip(ridge(tr,g,cols),0,1)
        parts.append(z)
    return pd.concat(parts)
def score(z,k):
    a=z.drop(columns=["y","end","last_train_end"]).sub(z.y,axis=0).pow(2)
    yr=a.groupby(a.index.year).sum()
    assert z.index.to_series().diff().dropna().dt.days.eq(1).all()
    r=dict(id=k,asset="USDT_COHORT",n=len(z),separated=len(z.iloc[::7]),**a.mean().to_dict())
    good=r["Cplus"]<a.drop(columns=["Splus","Cplus"]).mean().min()
    for b in ["S","C"]:
        x=b+"plus"
        gain=1-r[x]/r[b]
        annual=1-yr[x]/yr[b]
        omit=(1-(a[x].sum()-yr[x])/(a[b].sum()-yr[b])).min()
        trim=paired(a[b],a[x])["omit2"]
        good=good and gain>=.01 and (annual>0).mean()>.5 and min(omit,trim)>0
        r.update({b+"_gain":gain,b+"_min_year":omit,b+"_omit2":trim,**{b+str(i):v for i,v in annual.items()}})
    enough=len(yr)>=3 and r["separated"]>=100
    r.update(skill=r["C_gain"],pass_screen=bool(good and enough),
        outcome="BLOCKED" if not enough else ("EXPLORATORY" if good else "REJECTED"))
    return r
if __name__=="__main__":
    for name in ["r154","r155"]:
        Path(name).mkdir(exist_ok=True)
    f=data()
    f["width"]=f.upper-f.lower
    out=f.groupby(f.index.year).agg(n=("n","size"),min_pairs=("n","min"),max_pairs=("n","max"),unknown=("unknown","sum"),
        lower=("lower","mean"),upper=("upper","mean"),width=("width","mean"),max_width=("width","max"))
    write(out.rename_axis("year").reset_index(),"r154/coverage.csv")
    print(out.to_string())
    rows=[]
    for k in ["lower","upper"]:
        z=forecast(f,k)
        z.to_csv(".local/r155-"+k+".csv",lineterminator="\n")
        rows.append(score(z,k))
    a=pd.DataFrame(rows)
    write(a,"r155/scores.csv")
    print(a[["id","n","separated","S_gain","C_gain","C_min_year","C_omit2","outcome"]].to_string(index=False))
