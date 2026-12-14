"""Weekly descriptive audit. Missing Wednesdays break the weekly difference."""
import json
from oi39 import cache,get
from signals21 import pd,np,prices,panel,write,Path
from screen import walk

def raw():
    dest=Path("r39/files.csv")
    if dest.exists():
        fixed=pd.read_csv(dest,keep_default_na=False)
        rows=[]
        for r in fixed.itertuples():
            if r.sha:
                a=get(pd.Timestamp(r.day).date())
                assert a.get("sha")==r.sha and a["valid"]==r.valid
                rows.append(a)
            else:
                rows.append(dict(day=r.day,valid=False,error=r.error))
    else:
        rows=json.loads((cache/"index.json").read_bytes())
    f=pd.DataFrame(rows).set_index("day")
    f.index=pd.to_datetime(f.index)
    assert f.index.equals(pd.date_range(end="2026-10-14",periods=252,freq="W-WED"))
    if "error" not in f:
        f["error"]=""
    if not dest.exists():
        write(f.drop(columns="oi").reset_index(),dest)
    valid=f.valid
    print(len(f),f.sha.count(),valid.sum(),(f.ordered==False).sum(),(f.n!=f.distinct).where(f.sha.notna()).sum())
    print(f.error.value_counts().head())
    f["x"]=np.log(f.oi.where(valid)).diff()
    assert np.isfinite(f.x.dropna()).all()
    return f

def sample(k,x):
    ix=prices[k].index
    f,_=panel(k,pd.Series(0.,index=ix))
    z=walk(f,"2021","2027")
    z=z.join(x,how="inner").dropna()
    assert (z.index.dayofweek==4).all()
    assert (z.end-z.index).eq(pd.Timedelta(days=7)).all()
    assert z.end.max()<=ix.max() and (z.last_train_end<z.index).all()
    assert (z.index.to_series().diff().dropna().dt.days>=7).all()
    assert z.x.ne(0).all()
    return z

def stats(k,z):
    support=z.groupby([z.index.year.rename("year"),z.x.gt(0).rename("increase")]).y.agg(["size","sum"])
    write(support.reset_index(),f"r40/{k}-support.csv")
    print(k,len(z),support.groupby(level="increase").sum().to_dict())
    enough=support.groupby(level="increase").sum()["sum"].min()>=30
    out=[]
    for name in ["B","Down","EWMA"]:
        y=z.y-z[name]
        x=z.x
        def cov(g):
            return g.x.cov(g.y) if len(g)>1 else np.nan
        g=pd.DataFrame(dict(x=x,y=y))
        years=g.groupby(g.index.year).apply(cov)
        contrib=(x-x.mean())*(y-y.mean())
        minus=[cov(g.drop(t)) for t in x.index]
        two=cov(g.drop(contrib.nlargest(2).index))
        four=[cov(g[(g.index<t)|(g.index>=t+pd.Timedelta(days=28))]) for t in x.index]
        # Four-week blocks on the calendar, including gaps.
        group=(g.index-g.index[0]).days//28
        blocks=contrib.groupby(group).sum()
        sign=cov(g)>0 and (years.dropna()>0).mean()>.5 and two>0
        out.append(dict(asset=k,baseline=name,n=len(g),events=int(z.y.sum()),cov=cov(g),correlation=x.corr(y),
            min_drop_one=min(minus),drop_top_two=two,min_drop_four_weeks=min(four),
            blocks=len(blocks),positive_blocks=int(blocks.gt(0).sum()),enough=bool(enough),sign_pass=bool(sign),
            **{str(i):a for i,a in years.items()}))
    return out
if __name__=="__main__":
    for k in ["r39","r40"]:
        Path(k).mkdir(exist_ok=True)
    a=raw()
    x=a.x.copy()
    x.index+=pd.Timedelta(days=2)
    rows=[]
    for key in ["BTCUSDT","ETHUSDT"]:
        z=sample(key,x)
        z.to_csv(".local/r40-"+key+".csv",lineterminator="\n")
        rows.extend(stats(key,z))
    b=pd.DataFrame(rows)
    print(b[["asset","baseline","n","events","correlation","drop_top_two","enough","sign_pass"]].to_string(index=False))
    write(b,"r40/residuals.csv")

