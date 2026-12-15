from notices307 import pd,np,Path,ROOT,read,json,hashlib,write,notices
from morning101 import B,fit
from opening29 import bars,touch
from direct import direct,panel
clocks={"0820":480,"0850":510,"0920":540}
def collect():
    a=bars()
    event=touch(a,.05)
    y,_=direct()
    base=panel("inverse",a.close)[0][B].shift()
    base["y"]=y.shift()
    base["end"]=a.index.to_series().shift(-4)
    when=event["first"]
    hit=a.index.to_series().iloc[:-5].copy()
    hit[:]=a.index[np.arange(len(hit))+when.values]
    hit=hit.where(when.ne(0))
    base["hit"]=hit.reindex(a.index).shift()
    base["open_hit"]=a.open*1.00036+a.close.shift()*.05*a.index.to_series().diff().dt.days/365>=a.close.shift()*1.15
    assert base.hit.notna().equals(base.y.eq(1))
    rows=[]
    assert hashlib.sha256((ROOT/"manifest.json").read_bytes()).hexdigest()==read("r66/checks.json")["manifest"]
    for page in read(ROOT/"manifest.json")["pages"]:
        p=(ROOT/page["path"]).read_bytes()
        assert hashlib.sha256(p).hexdigest()==page["sha256"]
        rows.extend(json.loads(p)["bars"]["SOXS"])
    x=pd.DataFrame(rows).drop_duplicates()
    x.index=pd.to_datetime(x.t,utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None)
    assert x.index.is_unique
    for k,start in clocks.items():
        v=x.reindex(a.index+pd.Timedelta(minutes=start)).set_axis(a.index)
        base[k]=np.log(v.c.where(v.n.gt(0)&v.c.between(v.l,v.h)&v.l.gt(0))/a.close.shift())
    f=notices()
    for label in ("jobs","cpi"):
        w=f[f.name.eq(label)].set_index("day").target
        pos=w.index.searchsorted(a.index,side="left")-1
        day=pd.Series(w.iloc[pos].values,index=a.index)
        base[label]=day.eq(a.index).astype(float).where((pos>=0)&day.ge(a.index))
    base["notice"]=base[["jobs","cpi"]].max(axis=1,skipna=False).fillna(-1).astype(int)
    return base.dropna(subset=B+["y","end"])
def predict(f,keys):
    a=f.dropna(subset=keys)
    out=[]
    for q,g in a.loc["2023":].groupby(lambda t:t.to_period("Q")):
        tr=a[a.end<q.start_time]
        if len(tr)<500:continue
        z=g[["y","end","hit","notice","open_hit"]].copy()
        z["n_train"]=len(tr)
        z["last"]=tr.end.max()
        for m,cols in [("S",["down"]),("C",B)]:
            for k,v in [("prior",cols)]+[(h,cols+[h]) for h in keys]:
                z[m+k]=fit(tr[v].values,tr.y.values,g[v].values)
        out.append(z)
    return pd.concat(out)
def scores(z,keys,scope):
    rows=[]
    for name,g in [("all",z),*z.groupby(z.index.year),*[(f"notice{j}",x) for j,x in z.groupby("notice")]]:
        for m in ["S","C"]:
            previous="prior"
            for k in keys:
                base=(g[m+"prior"]-g.y).pow(2)
                prior=(g[m+previous]-g.y).pow(2)
                current=(g[m+k]-g.y).pow(2)
                rows.append(dict(scope=scope,group=name,model=m,at=k,n=len(g),events=g.y.sum(),unique_dates=g.hit.nunique(),
                    n_train_min=g.n_train.min(),observed=g.y.mean(),estimated=g[m+k].mean(),base=base.mean(),score=current.mean(),
                    gain=1-current.mean()/base.mean(),last_gain=1-current.mean()/prior.mean(),delta=(prior-current).sum()))
                previous=k
    return rows
def pressure(z):
    rows=[]
    for label,a in [("all",z),*[(f"notice{j}",g) for j,g in z.groupby("notice")]]:
        for m in ["S","C"]:
            for lo,hi in [("prior","0820"),("0820","0850"),("0850","0920"),("0820","0920")]:
                prior=(a[m+lo]-a.y).pow(2)
                post=(a[m+hi]-a.y).pow(2)
                d=prior-post
                group=a.hit.isna()|~a.hit.duplicated()
                keep=~a.index.isin(d[a.notice.eq(1)].nlargest(2).index)
                def gain(mask):return 1-post[mask].sum()/prior[mask].sum()
                rows.append(dict(group=label,model=m,start=lo,stop=hi,n=len(d),net=d.sum(),gain=1-post.sum()/prior.sum(),
                    omit_best2_notice=gain(keep),no_open=gain(~a.open_hit),unique=gain(group),n_unique=group.sum()))
    return pd.DataFrame(rows)
if __name__=="__main__":
    for n in (379,380,381):Path(f"r{n}").mkdir(exist_ok=True)
    f=collect()
    coverage=[]
    for year,g in f.groupby(f.index.year):
        z=g.dropna(subset=list(clocks))
        coverage.append(dict(year=year,n=len(g),**g[list(clocks)].count().to_dict(),joint=len(z),events=int(z.y.sum()),unique=z.hit.nunique()))
    write(pd.DataFrame(coverage),"r379/coverage.csv")
    summary=[]
    for k in clocks:
        z=predict(f,[k])
        summary+=scores(z,[k],"available")
    ref=pd.read_csv(".local/r102.csv",index_col=0,parse_dates=[0])
    assert z.index.equals(ref.index)
    for name,r in [("Sprior","Down"),("Cprior","B"),("S0920","DG"),("C0920","BG")]:
        assert abs(z[name]-ref[r]).max()<1e-12
    z=predict(f,list(clocks))
    z.to_csv(".local/r380.csv",index_label="day")
    summary+=scores(z,list(clocks),"joint")
    a=pd.DataFrame(summary)
    write(a,"r380/scores_by_time.csv")
    b=pressure(z)
    write(b,"r381/stress.csv")
    print(a[(a.scope=="joint")&(a.model=="S")&a.group.isin(["all","notice1","notice0","notice-1"])][["group","at","n","events","gain","last_gain","delta"]].round(4).to_string(index=False))
