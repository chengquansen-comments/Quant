"""VINTAGE-PRECISION 1.0. Same-day snapshots, no substitution of values from another edition."""
from get1100 import root,url,file,pd,sha256,Path
from clock1066 import history,out,np
def run():
    ref=pd.read_csv("r1073/states.csv").query("axis=='I' and credit==2 and day>='2017-01-01'").copy()
    ref=pd.concat([ref,pd.DataFrame([dict(day="2026-11-17",valid=True,unit="2026-10")])],ignore_index=True)
    dest=Path("r1100/registry.csv")
    r=pd.read_csv(dest if dest.exists() else root/"progress.csv")
    assert ref.loc[ref.valid,"day"].tolist()==r.day.tolist() and r.day.is_unique
    levels=history("ipt")
    rows=[];details=[]
    for e in ref.itertuples():
        t=e.day
        if not e.valid:
            rows.append(dict(day=t,unit=e.unit,status="calendar_gap"));continue
        q=pd.Period(e.unit)
        assert q+1==pd.Period(t[:7])
        meta=r.set_index("day").loc[t]
        assert meta.url==url(t)
        if meta.status!="ok":
            rows.append(dict(day=t,unit=e.unit,status="unavailable"));continue
        f=file(t)
        assert sha256(f.read_bytes()).hexdigest()==meta.sha256
        d=pd.read_csv(f,index_col=0,parse_dates=True)
        assert d.columns.tolist()==["INDPRO_"+t.replace("-","")]
        a=d.iloc[:,0].dropna();a.index=a.index.to_period("M")
        assert a.index.max()<=q and a.index.is_unique
        ix=pd.period_range(q-3,q,freq="M")
        if a.reindex(ix).isna().any():
            rows.append(dict(day=t,unit=e.unit,status="stale",end=str(a.index.max())));continue
        x=a.reindex(ix).to_numpy()
        v=np.exp(levels[q+1].reindex(ix).to_numpy()/100)
        assert np.isfinite(v).all()
        align=abs(v-x)
        display=abs(v-np.round(v,1)).max()<1e-7
        rounding=display and align.max()<=.05000001
        for m,s,j,b in zip(ix,x,v,align):
            details.append(dict(day=t,month=m,precise=s,published=j,absolute_gap=b,compatible=b<=.05000001))
        exact=100*np.log(x[3]/x[0]);published=100*np.log(v[3]/v[0])
        if pd.notna(e.value):assert abs(e.value-published)<1e-8
        lo=100*np.log((v[3]-.05)/(v[0]+.05))
        hi=100*np.log((v[3]+.05)/(v[0]-.05))
        rows.append(dict(day=t,unit=e.unit,status="ok",exact=exact,rounded=published,grid=display,compatible=rounding,
             unknown=lo<=1e-9 and hi>=-1e-9,lo=lo,hi=hi,gap=align.max(),cut_exact=100*np.log(x[1]/x[3]),
             cut_rounded=100*np.log(v[1]/v[3])))
    out(r,dest);out(pd.DataFrame(details),"r1100/levels.csv")
    comp=pd.DataFrame(rows)
    out(comp,"r1100/comparison.csv")
    audits=[]
    for kind in ["rounded","exact"]:
        for variant in ["warm","reset"]:
            state=last=0
            if variant=="warm":
                anchor=pd.read_csv("r1073/states.csv").query("axis=='I' and credit==2 and day<'2017-01-01'").iloc[-1]
                state=anchor.phase;last=anchor.sign
            for q in comp.itertuples():
                previous=state
                if q.status!="ok":
                    state=last=0;continue
                val=getattr(q,kind)
                sign=int(val>1e-9)-int(val< -1e-9)
                if sign and sign==last:state=sign
                last=sign
                case="turn" if state*previous<0 else "watch" if sign*state<0 else "ordinary" if state else "init"
                audits.append(dict(variant=variant,day=q.day,version=kind,sign=sign,prior=previous,phase=state,case=case))
    z=pd.DataFrame(audits)
    keys=["variant","day"]
    w=z[z.version=="rounded"].merge(z[z.version=="exact"],on=keys,suffixes=("_rounded","_exact"),validate="one_to_one")
    w["sign_diff"]=w.sign_rounded!=w.sign_exact
    w["case_diff"]=w.case_rounded!=w.case_exact
    w["state_diff"]=w.phase_rounded!=w.phase_exact
    out(w,"r1101/trace.csv")
    v=w[w.case_diff|w.sign_diff|w.state_diff]
    out(v,"r1101/changes.csv")
    summaries=[];path=[]
    for variant,g in w.groupby("variant"):
        summaries.append(dict(variant=variant,n=len(g),sign=g.sign_diff.sum(),phase=g.state_diff.sum(),events=g.case_diff.sum(),
              rounded=(g.case_rounded=="turn").sum(),exact=(g.case_exact=="turn").sum(),
              common=((g.case_rounded=="turn")&(g.case_exact=="turn")).sum()))
        for h in [30,90,180,365]:
            span=pd.to_datetime(g.day)
            for t in span:
                end=t+pd.Timedelta(days=h)
                if end>span.max():continue
                gaps=pd.to_datetime(comp.loc[comp.status!="ok","day"])
                if ((gaps>t)&(gaps<=end)).any():continue
                m=g[(span>t)&(span<=end)]
                points=[]
                for name in ["case_rounded","case_exact"]:
                    hits=m[m[name]=="turn"]
                    points.append(hits.day.iloc[0] if len(hits) else "")
                path.append(dict(variant=variant,h=h,day=t,first_rounded=points[0],first_exact=points[1],
                     change=points[0]!=points[1],classification=bool(points[0])!=bool(points[1])))
    out(pd.DataFrame(summaries),"r1102/support.csv")
    out(pd.DataFrame(path),"r1102/timing.csv")
    print(comp.groupby("status").size(),comp[comp.status=="ok"].groupby(["grid","compatible","unknown"]).size())
    print(pd.DataFrame(summaries).to_string(index=False))
if __name__=="__main__":run()
