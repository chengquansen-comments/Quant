"""CREDIT-RESOLUTION 1.0. Fixed endpoint revisions vs persistence, no forecasting model changes."""
from weekly1333 import panel,pd,np,out
from get1331 import root,types
import io
def precision(x):
    rows=[]
    for item in pd.read_csv("r1331/registry.csv").itertuples():
        if item.status!="ok":continue
        z=pd.read_csv(root/item.file,index_col=0,dtype=str)
        for col in z:
            name,stamp=col.split("_")
            axis="credit" if name==types[0] else "risk"
            day=pd.to_datetime(stamp,format="%Y%m%d")
            a=x[axis][day]
            counts=[len(v.partition(".")[2]) for v in z[col].dropna() if v!="."]
            dp=max(counts)
            unit=10.**(-dp)
            for w in [1,4,13]:
                value=round(a.iloc[-1]-a.iloc[-1-w],10)
                assert abs(value/unit-round(value/unit))<1.e-6
                rows.append(dict(axis=axis,day=day,end=a.index[-1],w=w,dp=dp,grid=unit,change=value,
                                 positive=value>0,tie=value==0,uncertain=value-unit<=1e-10 and value+unit>1e-10))
    v=pd.DataFrame(rows)
    out(v,"r1346/precision.csv")
    out(v.groupby(["axis","w","dp"]).agg(n=("day","size"),ties=("tie","sum"),uncertain=("uncertain","sum"),positive=("positive","sum"),
       first=("day","min"),last=("day","max")).reset_index(),"r1346/summary.csv")
def attribution():
    x=pd.read_csv("r1334/labels.csv").query("status=='ok' & h<w").copy()
    assert x[["known_part","movement","revision"]].notna().all().all()
    time=x.known_part;N=x.movement;R=x.revision
    assert (time+N+R-x.value).abs().max()<1e-9
    x["k"]=time.gt(1e-10).astype(int)
    x["kr"]=(time+R).gt(1e-10).astype(int)
    x["kn"]=(time+N).gt(1e-10).astype(int)
    x["changed"]=x.k.ne(x.y)
    x["case"]=np.select([x.changed&x.kr.ne(x.k)&x.kn.ne(x.k),x.changed&x.kr.ne(x.k),x.changed&x.kn.ne(x.k),
                      x.changed,(x.kr.ne(x.k)|x.kn.ne(x.k))],["either","revision","movement","together","offset"],default="stable")
    out(x,"r1347/changes.csv")
    out(x.groupby(["w","h","case"]).size().rename("n").reset_index(),"r1347/signs.csv")
    p=pd.read_csv("r1345/main.csv").query("sample=='all'")
    g=p[["w","h","origin","E","y","K"]].merge(x,on=["origin","w","h","y"],validate="one_to_one")
    assert len(g)==len(p) and np.allclose(g.K,g.known_part)
    def pieces(k,r,n,both,prefix):
        rev=((r-k)+(both-n))/2;move=((n-k)+(both-r))/2
        assert (both-k-rev-move).abs().max()<1e-9
        g[prefix+"0"]=k;g[prefix+"R"]=rev;g[prefix+"N"]=move;g[prefix+"1"]=both
    pieces(*[(g.E-g[k])**2 for k in ["k","kr","kn","y"]],"brier")
    pieces(0.*g.y,g.revision**2,g.movement**2,(g.revision+g.movement)**2,"squared")
    out(g,"r1348/parts.csv")
    columns=[k for k in g if k.startswith(("brier","squared"))]
    out(g.groupby(["w","h"])[columns].mean().reset_index(),"r1348/average.csv")
def stability(data,dates):
    rows=[]
    for k,by in data.items():
        for i,t in enumerate(dates):
            if t not in by:continue
            a=by[t];e=a.index[-1]
            for w in [4,13]:
                b=e-pd.Timedelta(weeks=w)
                old=round(a[e]-a[b],10)
                for lag in [1,4,13]:
                    info=dict(axis=k,origin=t,end=e,start=b,w=w,lag=lag,original=old)
                    if i+lag>=len(dates):
                        rows.append(dict(**info,status="unmatured"));continue
                    u=dates[i+lag]
                    z=by[u];last=z.index[-1]
                    future=round(z[last]-z[last-pd.Timedelta(weeks=w)],10)
                    info.update(later=u,last=last,elapsed=(last-e).days//7,future=future,
                           later_positive=int(future>0),persisted=int(old>0 and future>0))
                    if b not in z.index or e not in z.index:
                        rows.append(dict(**info,status="outside"));continue
                    new=round(z[e]-z[b],10)
                    rows.append(dict(**info,status="ok",revised=new,changed=int((old>0)!=(new>0)),
                        to_zero=int(old!=0 and new==0),opposite=int(old*new<0),confirmed=int(old>0 and new>0)))
    x=pd.DataFrame(rows)
    out(x,"r1349/paths.csv")
    summary=[]
    for (k,w,l),g in x.groupby(["axis","w","lag"]):
        v=g[g.status=="ok"];m=g[g.future.notna()]
        summary.append(dict(axis=k,w=w,lag=l,n=len(g),unmatured=g.status.eq("unmatured").sum(),
            outside=g.status.eq("outside").sum(),paired=len(v),changed=v.changed.sum(),opposite=v.opposite.sum(),to_zero=v.to_zero.sum(),
            positive_first=v.original.gt(0).sum(),same_endpoint=v.confirmed.sum(),
            current_available=len(m),positive=(m.original>0).sum(),future_positive=m.persisted.sum(),
            ordinary=m.later_positive.mean(),multi=(m.elapsed>l).sum()))
    out(pd.DataFrame(summary),"r1350/comparison.csv")
def run():
    x,dates,_=panel()
    precision(x);attribution();stability(x,dates)
if __name__=="__main__":run()
