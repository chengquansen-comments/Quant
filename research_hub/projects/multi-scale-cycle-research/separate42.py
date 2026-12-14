from screen import series,prices,pd,np,panel,walk,Path,day
from direct import direct
from signals21 import write

def dated(key,name):
    a=series(key)
    a["known"]=pd.concat([pd.to_datetime(a.vintage_start)+day,
        pd.to_datetime(a.published_at,unit="ms").dt.normalize()+day],axis=1).max(axis=1)
    x=a.sort_values(["known","vintage_start","available_at"]).drop_duplicates("dt").set_index("dt")
    assert (x.known>x.index).all()
    return x[["value","known"]].rename(columns={"value":name,"known":name+"_time"})
def align():
    us=prices["SOXX"].index
    sets=[dated(k,n) for k,n in [("HH2027__BAMLH0A0HYM2","hy"),("HH2027__BAMLC0A0CM","ig"),("DGS2","rate")]]
    x=pd.concat(sets,axis=1,join="inner").sort_index()
    x=x.loc[x.index.isin(us)].copy()
    x["spread"]=(x.hy-x.ig).diff(21)
    x["short"]=x.rate.diff(21)
    t=x[["hy_time","ig_time","rate_time"]].max(axis=1)
    loc=us.searchsorted(t)
    x["known"]=[us[i+2] if i+2<len(us) else pd.NaT for i in loc]
    x["known"]=pd.concat([x.known.shift(j) for j in range(22)],axis=1).max(axis=1,skipna=False)
    x=x.dropna().reset_index(names="observed")
    # Do not let an older observation supersede a newer one after a delayed release.
    x=x.sort_values(["known","observed"]).drop_duplicates("known",keep="last")
    x=x[x.observed.eq(x.observed.cummax())].set_index("known")
    assert x.index.is_unique and x.observed.is_monotonic_increasing
    u=x[["observed","short","spread"]].reindex(us,method="ffill").dropna()
    u=u[(u.index-u.observed).dt.days<=14]
    return x.loc[x.index.isin(u.index)],u
def sign(a):
    return np.sign(a).astype(int)
def profiles(x):
    b=x.assign(rate_sign=sign(x.short),credit_sign=sign(x.spread))
    c=b.groupby([b.index.year.rename("year"),"rate_sign","credit_sign"]).size().reset_index(name="n")
    write(c,"r41/cells.csv")
    out=[]
    for col in ["short","spread"]:
        g=x[col].abs().nlargest(3)
        for t,r in g.items():
            out.append(dict(field=col,known=t.date(),observed=x.observed[t].date(),magnitude=r))
    write(pd.DataFrame(out),"r41/largest.csv")
    print(len(x),x.index.min(),x.index.max(),x.short.corr(x.spread),pd.crosstab(sign(x.short),sign(x.spread)))
def study(x,u):
    y,_=direct()
    df,_=panel("inverse",y.fillna(0)*0)
    df["y"]=y
    pred=walk(df,"2023","2027")
    parts=[]
    coef=[]
    for q,g in u.groupby(u.index.to_period("Q")):
        tr=x[x.index<q.start_time]
        if len(tr)<126:
            continue
        intercept,beta=np.linalg.lstsq(np.c_[np.ones(len(tr)),tr.short],tr.spread,rcond=None)[0]
        coef.append(dict(quarter=str(q),n=len(tr),last_release=tr.index.max().date(),intercept=intercept,beta=beta))
        parts.append(g.assign(credit=g.spread-beta*g.short-intercept))
    write(pd.DataFrame(coef),"r42/betas.csv")
    f=pd.concat(parts).join(pred[["B","Down","y","end"]],how="inner")
    cal=prices["SOXS"].index
    f["phase"]=(cal.get_indexer(f.index)-cal.get_loc(f.index[0]))%5
    f.to_csv(".local/r42.csv",lineterminator="\n")
    rows=[]
    for phase,g in f.groupby("phase"):
        assert (g.index[1:]>=g.end.iloc[:-1].to_numpy()).all()
        for k in ["credit","short","spread"]:
            pos=g[k]>0
            neg=g[k]<0
            for model in ["B","Down"]:
                z=pd.DataFrame(dict(x=g[k],e=g.y-g[model]))
                contrib=(z.x-z.x.mean())*(z.e-z.e.mean())
                rest=z.drop(contrib.abs().nlargest(2).index)
                rows.append(dict(phase=phase,field=k,model=model,n=len(g),positive=pos.sum(),negative=neg.sum(),
                    events_positive=int(g.y[pos].sum()),events_negative=int(g.y[neg].sum()),
                    cov=z.x.cov(z.e),corr=z.x.corr(z.e),omit_two=rest.x.cov(rest.e),
                    **{str(yr):a.x.cov(a.e) for yr,a in z.groupby(z.index.year)}))
    out=pd.DataFrame(rows)
    write(out,"r42/residual.csv")
    print(f.index.min(),f.index.max(),len(f))
    print(out[out.field=="credit"].iloc[:,:11].to_string(index=False))
if __name__=="__main__":
    for folder in ["r41","r42"]:
        Path(folder).mkdir(exist_ok=True)
    x,u=align()
    profiles(x)
    study(x,u)
