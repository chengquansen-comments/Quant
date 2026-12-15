"""First reports vs revised seasonal and next-issue historical fields."""
from get776 import root
from fx727 import frame
from turn422 import pd,np,out,corr
keys=["NO","SH","UO","DT","IV","PP","PR"]
measures=["ip","infl","m","c"]
periods=pd.period_range("2008-01","2026-11",freq="M")
def inputs():
    z=frame("r776/first.csv")
    assert z.index.equals(periods)
    def recent(name):
        t=pd.read_csv(root/name,index_col=0,encoding="latin1").iloc[-len(z):]
        assert list(t.index)==[q.strftime("%b-%y") for q in periods]
        t.index=periods
        return t
    current=recent("bos_dif.csv")
    full=recent("bos_history.csv")
    z.loc[z.status!="OK",z.columns[2:]]=np.nan
    rows=[];values=[]
    for k in keys:
        for suffix,check in [("C","old"),("F","oldF")]:
            key=k+suffix
            assert np.allclose(current[key],full[key.lower()+"dfsa"],atol=.10001,rtol=0)
            w=pd.DataFrame(dict(original=z[key],revised=current[key],next_previous=z[k+check].shift(-1)))
            w["next_change"]=(w.next_previous-w.original).round(3)
            w["revision"]=(w.revised-w.original).round(3)
            values.append(w.assign(key=key).reset_index(names="t"))
            v=w.dropna(subset=["next_change"])
            jan=v[v.index.month==12]
            regular=v[v.index.month!=12]
            w=w.dropna(subset=["revision"])
            rows.append(dict(key=key,n=len(w),changed=w.revision.ne(0).sum(),flip=(w.original*w.revised<0).sum(),
                   sign_diff=(np.sign(w.original)!=np.sign(w.revised)).sum(),median=w.revision.abs().median(),
                   largest=w.revision.abs().max(),month=w.revision.abs().idxmax(),
                   jan=len(jan),jan_changed=jan.next_change.ne(0).sum(),
                   other=len(regular),other_changed=regular.next_change.ne(0).sum()))
    return z,current,pd.DataFrame(rows),pd.concat(values,ignore_index=True)
def features(a):
    x=frame(".local/fx722.csv")[measures+["slope","spread"]].copy()
    x=x.join(x[measures].shift(3).add_suffix("_prior"))
    x=x.reindex(periods)
    x["gap"]=a.NOC-a.SHC
    x["backlog"]=a.UOC
    x["delivery"]=a.DTC
    x["cost"]=a.PPC-a.PRC
    x["received"]=a.PRC
    return x
def run():
    a,b,r,w=inputs()
    out(r,"r777/summary.csv")
    out(w,"r777/changes.csv")
    out(w[w.next_change.notna()&w.next_change.ne(0)&(w.t.dt.month!=12)],"r777/exceptions.csv")
    x=features(a)
    rows=[]
    for k,cols in [("ip",["gap","backlog","delivery"]),("infl",["cost","received","delivery"])]:
        for source in cols:
            for h in [2,5]:
                y=pd.DataFrame(dict(s=x[source],future=x[k].shift(-h),known=x[k]))
                for tag,g in [("all",y),("early",y[y.index<pd.Period("2015-02")]),("recent",y[y.index>=pd.Period("2015-02")])]:
                    d=g.dropna()
                    rows.append(dict(axis=k,signal=source,h=h,period=tag,n=len(d),rank=corr(d,0),conditional=corr(d,1)))
    out(pd.DataFrame(rows),"r778/lead.csv")
if __name__=="__main__":run()
