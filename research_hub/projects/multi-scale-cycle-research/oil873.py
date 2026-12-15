"""US-OIL-OVERLAP. Decompose gains at fixed historic forecasts; never re-train."""
from energy669 import inputs,assets,pd,np,out,corr
from turn422 import Path,json,hashlib
from getspf426 import root
def load():
    for name,digest in json.loads(Path("r432/archives.json").read_bytes()).items():
        assert hashlib.sha256((root/name).read_bytes()).hexdigest()==digest
    a=pd.read_csv(".local/r670.csv",index_col="origin")
    b=pd.read_csv("r865/predictions.csv",index_col="origin").query("id=='Oil'")
    assert a.index.is_unique and b.index.is_unique
    shared=a.index.intersection(b.index).sort_values()
    out(pd.DataFrame([dict(source=k,n=len(d),common=len(shared),unmatched=" ".join(d.index.difference(shared)))
             for k,d in [("energy",a),("mix",b)]]),"r868/coverage.csv")
    a=a.loc[shared];b=b.loc[shared]
    cols=["S","Sx","C","Cx","U","y"]
    a[cols]=a[cols]*100
    for v in [a,b]:
        for k in ["last","mature"]:v[k]=pd.PeriodIndex(v[k],freq="M")
        v.index=pd.PeriodIndex(v.index,freq="M")
        assert (v.mature==v.index+5).all() and (v["last"]<v.index).all()
    assert np.max(abs(a.y-b.y))<1e-8
    prices=assets().Oil*100
    assert np.max(abs(prices.rolling(3).sum().shift(-3).reindex(a.index)-a.y))<1e-8
    out(pd.DataFrame(dict(t=a.index,confirm=a.mature,old_n=a.n_train,new_n=b.n_train,label_gap=a.y-b.y,
           simple_gap=a.S-b.S,complex_gap=a.C-b.C)).reset_index(drop=True),"r868/labels.csv")
    return dict(energy=a,mix=b),prices
def joint(f,b,power):
    w=pd.DataFrame()
    for key,g in f.items():
        w[key]=abs(g.y-g[b])**power-abs(g.y-g[b+"x"])**power
        w[key+"_increment"]=g[b+"x"]-g[b]
    return w
def overlap(f):
    rows=[];history=[]
    for b in ["S","C"]:
        for p in [2,1]:
            z=joint(f,b,p)
            history.append(z.reset_index().assign(b=b,p=p))
            for name,g in [("all",z),("before2020",z[z.index.year<2020]),("pandemic",z[z.index.year.isin([2020,2021])]),
                          ("later",z[z.index.year>=2022]),("year",z.groupby(z.index.year).sum())]:
                a,c=g.energy,g.mix
                rows.append(dict(base=b,power=p,period=name,n=len(a),rank_loss=a.rank().corr(c.rank()),
                  rank_increment=g.energy_increment.rank().corr(g.mix_increment.rank()),
                  same=(a*c>0).sum(),win_both=((a>0)&(c>0)).sum(),lose_both=((a<0)&(c<0)).sum(),
                  top_ten=len(a.nlargest(10).index.intersection(c.nlargest(10).index))))
    out(pd.DataFrame(rows),"r869/overlap.csv")
    out(pd.concat(history,ignore_index=True),"r869/increments.csv")
def assign(z,b,r):
    old=z[b].values;ext=z[b+"x"].values
    base=(z.y-z[b])**2;actual=base-(z.y-z[b+"x"])**2
    cols=[]
    for j in [1,2,3]:
        t=z.index+j
        cols.append(pd.DataFrame(dict(q=t,component=2*(ext-old)*r.loc[t].values+(old**2-ext**2)/3)))
    d=pd.concat(cols,ignore_index=True).groupby("q").component.agg(["size","sum"])
    assert np.isclose(d["sum"].sum(),actual.sum(),rtol=1e-8,atol=1e-6)
    def excluding(t,e):return (z.index+3<t)|(z.index+1>e)
    def gain(select):return actual[select].sum()/base[select].sum()
    d["without"]= [gain(excluding(t,t)) for t in d.index]
    d["without_year"]=[gain(excluding(pd.Period(f"{t.year}-01"),pd.Period(f"{t.year}-12"))) for t in d.index]
    d["without12"]=[gain(excluding(t,t+11)) if t+11<=d.index[-1] else np.nan for t in d.index]
    extra=excluding(pd.Period("2008-01"),pd.Period("2009-12"))&excluding(pd.Period("2020-01"),pd.Period("2022-12"))
    summary=dict(n=len(z),months=len(d),net=actual.sum(),gain=gain(np.ones(len(z),bool)),peak=d["sum"].idxmax(),
        largest=d["sum"].max(),month=d.without.min(),worst=d.without.idxmin(),year=d.without_year.min(),
        block=d.without12.min(),block_start=d.without12.idxmin(),clean=gain(extra),
        **{"phase"+str(k):gain(z.index.asi8%3==k) for k in range(3)})
    return d,summary
def run():
    f,r=load();overlap(f)
    allrows=[];diag=[];bounds=[]
    for k,z in f.items():
        for b in ["S","C"]:
            d,w=assign(z,b,r)
            allrows.append(d.reset_index().assign(k=k,b=b))
            diag.append(dict(k=k,b=b,**w))
            for sample,sub in [("all",z),("drop_peak",z[(z.index+3<w["peak"])|(z.index+1>w["peak"])])]:
                for p in [1,2]:
                    err=abs(sub[b+"x"]-sub.y)**p
                    bounds.append(dict(model=k,b=b,sample=sample,power=p,n=len(sub),candidate=err.mean(),
                       zero=abs(sub.y).pow(p).mean(),mean=abs(sub.y-sub.U).pow(p).mean()))
    out(pd.concat(allrows,ignore_index=True),"r870/calendar.csv")
    out(pd.DataFrame(diag),"r871/impact.csv")
    out(pd.DataFrame(bounds),"r872/opponents.csv")
    a=inputs()
    if isinstance(a,tuple):a=a[0]
    d=f["mix"].join(a[["relative","oil","core_aligned"]])
    assert d.relative.notna().all()
    rows=[]
    for tag,z in [("all",d),("early",d[d.index<pd.Period("2015-02")]),("published",d[d.index>=pd.Period("2015-02")]),
                  ("ex",d[((d.index+3).year<2020)|(d.index.year>2021)])]:
        rows.append(dict(tag=tag,n=len(z),rank=z["mix"].rank().corr(z.relative.rank()),
           same=(z["mix"]*z.relative>0).sum(),oil=z["mix"].rank().corr(z.oil.rank())))
    out(pd.DataFrame(rows),"r873/sources.csv")
if __name__=="__main__":run()
