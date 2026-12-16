"""CREDIT-SAME-WEEK 1.0. Verify raw overlap before comparing a fixed economic week over six months."""
from extend1351 import pd,Path,folder,parse,hashlib,types
from weekly1333 import panel,names,out,np
def check():
    early,dates,_=panel()
    a=pd.read_csv("r1351/registry.csv")
    assert len(a)==150 and a.status.eq("ok").all()
    long={k:{} for k in names}
    compare=[]
    for item in a.to_dict("records"):
        b=(folder/item["file"]).read_bytes()
        assert hashlib.sha256(b).hexdigest()==item["sha256"]
        k=names[types.index(item["series"])]
        frame=parse(b,item)
        for col in frame:
            t=pd.to_datetime(col.split("_")[-1],format="%Y%m%d")
            v=frame[col].dropna()
            assert t not in long[k] and t in early[k]
            u=early[k][t]
            common=v.reindex(u.index)
            ok=(u-common).abs()
            compare.append(dict(axis=k,version=t,n=len(u),extended=len(v),start=v.index[0],end=v.index[-1],
                     same_terminal=u.index[-1]==v.index[-1],missing=common.isna().sum(),gap=ok.max(),conflicts=ok.gt(1e-9).sum()))
            long[k][t]=v
    d=pd.DataFrame(compare)
    out(d,"r1351/overlap.csv")
    assert len(d)==len(dates)*2 and d.same_terminal.all() and d.missing.sum()==d.conflicts.sum()==0
    print(d.groupby("axis")[["n","extended","missing","conflicts"]].sum())
    return long,dates
def fixed(long,dates):
    prec=pd.read_csv("r1346/precision.csv",parse_dates=["day"]).set_index(["axis","day","w"])
    rows=[]
    for k,series in long.items():
        for w in [4,13]:
            for i,t in enumerate(dates):
                v=series[t];e=v.index[-1];b=e-pd.Timedelta(weeks=w)
                change=round(v[e]-v[b],10)
                assert abs(change-prec.at[(k,t,w),"change"])<1e-9
                before=prec.at[(k,t,w),"grid"]
                prev=np.nan
                if i>0 and series[dates[i-1]].index[-1]==e-pd.Timedelta(weeks=1):
                    prev=prec.at[(k,dates[i-1],w),"change"]
                for lag in [1,4,13,26]:
                    info=dict(axis=k,w=w,origin=t,start=b,end=e,lag=lag,first=change,previous=prev,
                        positive=change>0,clear_first=abs(change)>before+1e-10,repeat=bool(change*prev>0),
                        cross=bool(change*prev<0),common=i+26<len(dates))
                    if i+lag>=len(dates):
                        rows.append(dict(**info,status="pending"));continue
                    u=dates[i+lag];x=series[u]
                    last=x.index[-1]
                    after=prec.at[(k,u,w),"grid"]
                    if not (e in x.index and b in x.index):
                        rows.append(dict(**info,status="missing"));continue
                    fixed=round(x[e]-x[b],10)
                    current=round(x[last]-x[last-pd.Timedelta(weeks=w)],10)
                    rows.append(dict(**info,status="ok",later=u,last=last,actual=(last-e).days//7,revision=round(fixed-change,10),
                            restated=fixed,now=current,clear_both=info["clear_first"] and abs(fixed)>after+1e-10,
                            changed=(change>0)!=(fixed>0),to_zero=change!=0 and fixed==0,opposite=change*fixed<0,
                            fixed_same=change*fixed>0,new_same=change*current>0,restated_positive=fixed>0,new_positive=current>0))
    d=pd.DataFrame(rows)
    out(d,"r1352/fixed.csv")
    return d
def describe(d):
    a=d[d.status=="ok"].copy()
    for k in ["changed","opposite","clear_both","to_zero","fixed_same","new_same","restated_positive","new_positive"]:
        a[k]=a[k].astype(bool)
    old=pd.read_csv("r1349/paths.csv").query("status=='ok'")
    now=a.assign(origin=a.origin.dt.strftime("%Y-%m-%d"))
    v=old.merge(now,on=["axis","w","origin","lag"],suffixes=("_then","_long"),validate="one_to_one")
    assert len(v)==len(old) and np.allclose(v.revised,v.restated) and np.allclose(v.future,v.now) and v.changed_then.eq(v.changed_long).all()
    summary=[];groups=[];years=[]
    for (k,w,l),g in a.groupby(["axis","w","lag"]):
        for year,h in g.groupby(g.origin.dt.year):
            years.append(dict(axis=k,w=w,lag=l,year=year,n=len(h),changed=h.changed.sum(),rate=h.changed.mean()))
        for name,f in [("all",g),("common",g[g.common]),("common_clear",g[g.common&g.clear_both])]:
            summary.append(dict(axis=k,w=w,lag=l,sample=name,n=len(f),elapsed_more=(f.actual>l).sum(),positive=f.positive.sum(),
                      changed=f.changed.sum(),opposite=f.opposite.sum(),to_zero=f.to_zero.sum(),abs_median=f.revision.abs().median(),
                      positive_kept=(f.positive&f.restated_positive).sum(),new_positive=(f.positive&f.new_positive).sum()))
        for name,q in [("repeat",g.repeat),("cross",g.cross),("other",~g.repeat&~g.cross)]:
            for sign in [-1,1]:
                v=g[g.common&q&np.sign(g["first"]).eq(sign)]
                groups.append(dict(axis=k,w=w,lag=l,kind=name,sign=sign,n=len(v),fixed=v.fixed_same.sum(),rolling=v.new_same.sum(),
                   reversed=v.opposite.sum(),zero=v.to_zero.sum(),clear=v.clear_both.sum(),clear_reversed=(v.clear_both&v.opposite).sum()))
    out(pd.DataFrame(summary),"r1353/summary.csv")
    out(pd.DataFrame(years),"r1353/by_year.csv")
    out(pd.DataFrame(groups),"r1354/persistence.csv")
if __name__=="__main__":describe(fixed(*check()))
