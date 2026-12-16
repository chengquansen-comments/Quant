"""FINANCIAL-WINDOWS 1.0, credit vs risk before future reporting periods."""
from turn422 import pd,np,out,ridge
from predict956 import nonoverlap
groups=["axis","w","h"]
def data():
    x=pd.read_csv("r1276/financial.csv").rename(columns={"end":"known_week","version":"origin"})
    z=pd.read_csv("r1326/decomposition.csv")
    a=z.merge(x,on=["origin","known_week"],validate="many_to_one")
    assert len(a)==len(z)
    for k in ["origin","end","mature"]:a[k]=pd.to_datetime(a[k])
    assert (a.mature>a.origin).all()
    return a
def fit(a,k,w,h):
    j="credit" if k=="risk" else "risk"
    add=[j+str(w)]
    s=[k,k+str(w)]+(["known"] if h<=w else [])
    c=s+[k+str(17-w),"leverage4","leverage13","supply","demand","adjustment"]
    b=a.dropna(subset=c+add).sort_values("origin")
    assert b.mature.is_monotonic_increasing and b.origin.is_unique and np.allclose(b[k+str(w)],b.old)
    n=np.searchsorted(b.mature.values,b.origin.values,side="left")
    ix=np.flatnonzero(n>=48)
    if not len(ix):return None
    z=b.iloc[ix][groups+["origin","known_week","end","mature","days","timing","y","flat","current"]].copy()
    z["n_train"]=n[ix]
    z["last"]=b.mature.iloc[n[ix]-1].values
    z["side"]=np.sign(b[add[0]].to_numpy()[ix])
    assert (z["last"]<z.origin).all()
    y=b.y.to_numpy()
    z["U"]=[y[:n[i]].mean() for i in ix]
    z["half"]=.5
    for name,cols in [("S",s),("C",c),("Sx",s+add),("Cx",c+add)]:
        x=b[cols].to_numpy()
        z[name]=[np.clip(ridge(x[:n[i]],y[:n[i]],x[i]),0,1) for i in ix]
    return z
def score(v):
    if v is None or not len(v):
        return dict(n=0,independent=0,support=False,pass_screen=False)
    v=v.sort_values("origin")
    y=v.y
    yr=v.origin.dt.year;last=v.mature.dt.year
    separate=nonoverlap(v.assign(end=v.mature+pd.Timedelta(days=1)))
    record=dict(n=len(v),independent=separate.sum(),years=yr.nunique(),events=y.sum(),positive=v.side.gt(0).sum(),negative=v.side.lt(0).sum(),
          first=v.origin.min(),last=v.origin.max(),min_days=v.days.min(),max_days=v.days.max())
    enough=len(v)>=60 and yr.nunique()>=8 and separate.sum()>=20 and min(y.sum(),len(v)-y.sum())>=15 and min(record["positive"],record["negative"])>=10
    others=["U","half","current"]+(["flat"] if v.flat.notna().all() else [])
    err=(v[others+["S","C","Sx","Cx"]].sub(y,axis=0))**2
    avg=err.mean()
    record.update(avg.to_dict())
    i,j=np.where(v.mature.values[:,None]<v.origin.values[None,:])
    wins=True
    for k in ["S","C"]:
        e=err[k]-err[k+"x"]
        gap=e.to_numpy()
        def gain(mask):
            den=err.loc[mask,k].sum()
            return gap[mask].sum()/den if den else np.nan
        if len(i):
            p=np.argmax(gap[i]+gap[j])
            trim=gain(~np.isin(np.arange(len(y)),[i[p],j[p]]))
        else:trim=np.nan
        diag=dict(gain=gain(yr.notna()),trim=trim,separate=gain(separate),clean=gain((yr>2021)|(last<2020)),
                omit=min((gain((yr>t)|(last<t)) for t in range(yr.min(),last.max()+1) if ((yr>t)|(last<t)).any()),default=np.nan))
        wins &= diag["gain"]>=.01 and all(u>0 for u in diag.values()) and avg[k+"x"]<avg[others].min()
        record.update({k+"_"+key:q for key,q in diag.items()})
    for k in ["Cx","Sx"]+others:
        pred=v[k].ge(.5)
        record[k+"_hit"]=y[pred].sum();record[k+"_miss"]=y[~pred].sum()
        record[k+"_false"]=(1-y[pred]).sum()
    return dict(**record,support=enough,pass_screen=bool(wins and enough))
def run():
    d=data();rows=[];paths=[]
    for (axis,w,h),g in d.groupby(groups):
        for sample,v in [("all",g),("since2018",g[g.origin.dt.year>=2018])]:
            z=fit(v,axis,w,h)
            if z is not None:paths.append(z.assign(sample=sample))
            for condition in ["any","ahead","started","past","future"]:
                sel=None if z is None else z if condition=="any" else z[z.days>0] if condition=="ahead" else z[z.timing==condition]
                rows.append(dict(axis=axis,w=w,h=h,sample=sample,criterion=condition,available=len(v),**score(sel)))
    p=pd.concat(paths,ignore_index=True)
    out(p,"r1327/paths.csv")
    a=pd.DataFrame(rows)
    out(a[a.criterion=="any"],"r1328/metrics.csv")
    out(a[a.criterion!="any"],"r1329/timing.csv")
    report=[];missing=[]
    for (k,w,h),v in a.groupby(groups):
        m=v[v.criterion.isin(["any","ahead"])]
        q=m[(m["sample"]=="all")&(m.criterion=="any")].iloc[0]
        info=dict(id=f"FIN-WINDOW-{k}-{w}-{h}",asset=k,w=w,h=h,n=q.n)
        if not q.n:
            missing.append(dict(**info,reason="less_than_48_mature",available=q.available));continue
        eligible=m.support.all()
        win=m.pass_screen.all()
        report.append(dict(**info,independent=q.independent,skill=q.C_gain,simple=q.S_gain,smallest=m.n.min(),
              pass_screen=win,outcome="BLOCKED" if not eligible else "EXPLORATORY" if win else "REJECTED"))
    out(pd.DataFrame(report),"r1330/scores.csv")
    out(pd.DataFrame(missing),"r1330/unavailable.csv")
    print(len(p),len(missing),a.groupby(["sample","criterion"]).pass_screen.sum())
if __name__=="__main__":run()
