"""PRICE-TO-INDUSTRY 1.0. Conditional matching is not a forecast test."""
from edge1084 import timelines,pd,np,out
from turn422 import ridge
from update import put
def table():
    a=timelines()
    d=a[a.valid&(a.stage=="m6")&(a.source=="P")].sort_values("origin").copy()
    states=pd.read_csv("r1073/states.csv",parse_dates=["day"]).query("credit==2")
    i=states[states.axis=="I"].set_index("day").sort_index()
    p=states[states.axis=="P"].set_index("day").sort_index()
    j=i.index.searchsorted(d.origin,side="right")-1
    assert min(j)>0 and i.initialized.iloc[j].all()
    d["industry"]=i.value.iloc[j].values
    d["previous"]=i.value.shift().iloc[j].values
    d["price"]=p.value.loc[d.origin].values
    d["turn"]=d.source_turn
    d["y"]=d.early.astype(int)
    d["target_date"]=d.target_date.where(d.early)
    d["logage"]=np.log1p(d.age)
    d["mature"]=d.limit+pd.Timedelta(days=31)
    controls=pd.read_csv("r1081/matches.csv",parse_dates=["origin"]).query("source=='P' and method=='release' and stage=='m6'")
    d=d.merge(controls[["origin","n","controls","early_base"]].rename(columns={"early_base":"base"}),on="origin",how="left",validate="one_to_one")
    d["n"]=d.n.fillna(0).astype(int)
    assert d[["industry","previous","price"]].notna().all().all()
    return d.reset_index(drop=True)
def fit(d):
    a=["target_state","logage","known"];b=a+["industry","previous","price","side"]
    y=d.y.to_numpy(float)
    due=d.mature.to_numpy(dtype="datetime64[ns]")
    begin=d.origin.to_numpy(dtype="datetime64[ns]")
    sizes=np.searchsorted(due,begin,side="left")
    counts=np.r_[0,y.cumsum()][sizes]
    ids=np.where((sizes>=60)&(counts>=3)&(sizes-counts>=3))[0]
    assert (due[sizes[ids]-1]<begin[ids]).all()
    d["n_train"]=sizes;d["U"]=np.nan;d.loc[ids,"U"]=counts[ids]/sizes[ids]
    for name,cols in [("S",a),("C",b),("Sx",a+["turn"]),("Cx",b+["turn"])]:
        x=d[cols].to_numpy(float)
        d[name]=np.nan
        d.loc[ids,name]=np.clip([ridge(x[:sizes[i]],y[:sizes[i]],x[i]) for i in ids],.01,.99)
    return d
def separated(z):
    last=pd.Timestamp("1900-01-01")
    chosen=[]
    for v in z.itertuples():
        start=(v.origin.to_period("M")+1).start_time
        if start>last:
            chosen.append(v.Index)
            last=(v.origin.to_period("M")+6).end_time.normalize()
    return chosen
def run():
    d=fit(table())
    out(d,"r1085/primary.csv")
    s=d[d.n>=3]
    hit=s[s.y==1].drop_duplicates("target_date")
    z=d.dropna(subset=["U"])
    m=z[["S","C","Sx","Cx","U"]].sub(z.y,axis=0).pow(2)
    loss=m.mean()
    metrics={}
    for name in ["S","C"]:
        delta=m[name]-m[name+"x"]
        influence=delta[z.y==1].groupby(z.target_date).sum()
        drop=influence.nlargest(2).index
        def gain(sub):return float(delta.loc[sub].sum()/m[name].loc[sub].sum())
        years=z.origin.dt.year;last=z.mature.dt.year
        metrics[name]=dict(skill=gain(z.index),drop=gain(~z.target_date.isin(drop)),separate=gain(separated(z)),
            clean=gain((years>2021)|(last<2020)),year=min(gain((years>y)|(last<y)) for y in range(years.min(),last.max()+1)))
    support=dict(n=len(s),unique=len(hit),up=int((hit.target_side>0).sum()),down=int((hit.target_side<0).sum()),disjoint=len(separated(s)))
    assert support["n"]<60 and support["unique"]<20
    result=dict(status="BLOCKED",n=len(d),scored=len(z),support=support,hits=int(s.y.sum()),rate=s.y.mean(),
            reference=s.base.mean(),tests=metrics,brier=loss.to_dict())
    put("r1085/results.json",result)
    print(result)
if __name__=="__main__":run()
