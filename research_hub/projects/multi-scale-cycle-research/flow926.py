"""US-LABOR-DURATION. Household survey aggregates, no identification of individual transitions."""
from inventory896 import archives,urls,monthly,Extension,pd,np,out,clock,corr,frame,axes
from sequence518 import confirm
def labor():
    pages=archives()
    for name in urls():
        if "rev" not in name:pages[pd.Period(name[:7],freq="M")]=(Extension(),name,"published")
    checks=pd.read_csv("r437/months.csv").set_index("vintage").sha256
    rows=[]
    cols="CLF16OV CE16OV UEMPLT5 UEMP5TO14 UEMP15OV PAYEMS UNRATE CLAIMSx AWHMAN".split()
    for t in clock:
        v=t-1
        if v not in pages:continue
        f,meta=monthly(v,pages[v],cols)
        assert meta["sha256"]==checks.at[str(v)]
        d=f.reindex(index=[v-i for i in range(1,7)],columns=cols)
        total=d.CLF16OV-d.CE16OV
        short=d.UEMPLT5
        long=d.UEMP5TO14+d.UEMP15OV
        exit_rate=100*(1-(total-short)/total.shift(-1))
        alt=100*(1-long/total.shift(-1))
        arrival=100*short/d.CLF16OV
        def change(s):return s.iloc[0]-s.iloc[3]
        actual=total/d.CLF16OV*100
        def rate(s):return 100*np.log(s.iloc[0]/s.iloc[3]) if s.gt(0).iloc[[0,3]].all() else np.nan
        ready=exit_rate.iloc[:4].between(0,100).all() and arrival.iloc[:4].between(0,100).all()
        rows.append(dict(t=t,asof=t-2,valid=ready,total=total.iloc[0],short=short.iloc[0],adjustment=(short+long-total).iloc[0],
            rate_error=(actual-d.UNRATE).iloc[0],F=exit_rate.iloc[0],N=arrival.iloc[0],alternative=alt.iloc[0],
            F_change=change(exit_rate) if ready else np.nan,N_change=change(arrival) if ready else np.nan,
            other_change=change(alt),unemployment=d.UNRATE.iloc[:3].mean(skipna=False)-d.UNRATE.iloc[3:].mean(skipna=False),
            unrate=round(change(d.UNRATE),8),jobs=rate(d.PAYEMS),claims=rate(d.CLAIMSx),hours=change(d.AWHMAN)))
    a=pd.DataFrame(rows).set_index("t").reindex(clock)
    assert a.claims.abs().max()<700
    a=a.join(frame("r860/panel.csv")[axes+["slope","money","total"]].rename(columns={"total":"loans"}))
    out(a.reset_index(names="t"),"r924/series.csv")
    return a
def dependence(a):
    rows=[]
    for k in ["unemployment","jobs"]+axes:
        for source in ["F_change","N_change"]:
            for h in [0,5]:
                v=pd.DataFrame(dict(source=a[source],target=a[k].shift(-h),old=a[k])).dropna()
                for tag,w in [("all",v),("published",v.loc["2015-02":]),("ex",v[((v.index+h).year<2020)|(v.index.year>2021)])]:
                    rows.append(dict(k=k,indicator=source,shift_by=h,period=tag,n=len(w),rank=corr(w,0),partial=corr(w,1) if h else None))
    out(pd.DataFrame(rows),"r925/associations.csv")
def clocks(x):
    z=x[["unrate","ip"]].copy()
    z["F"]=-x.F_change;z["N"]=x.N_change
    # Neither disagreement nor a zero confirms a favorable or adverse direction.
    z["pair"]=np.sign(z.F).where(z.F*z.N>0,0).where((z.F+z.N).notna())
    s,ev=confirm(z,{k:0. for k in z})
    rows=[];summary=[]
    for src in ["F","N","pair"]:
        for k,sign in [("unrate",1),("ip",-1)]:
            items=[]
            for j in ev[src+"+"]:
                if s[k][j]!=-sign:continue
                window=z[[src,k]].iloc[j+1:j+10]
                ok=len(window)==9 and window.notna().all().all()
                e=next((i for i in ev[k+("+" if sign>0 else "-")] if j<i<=j+9),None) if ok else None
                lead=e-j-3 if e else None
                label="incomplete" if not ok else "absent" if not e else "early" if lead>0 else "same" if lead==0 else "late"
                r=dict(source=src,k=k,t=z.index[j],target=z.index[e] if e else None,economic=z.index[e]-3 if e else None,
                    lead=lead,kind=label,full=bool(lead and lead>2))
                items.append(r);rows.append(r)
            summary.append(dict(source=src,k=k,events=len(ev[src+"+"]),eligible=len(items),
                     **{label:sum(r["kind"]==label for r in items) for label in ["incomplete","absent","late","same","early"]},
                     distinct=len(set(r["economic"] for r in items if r["kind"]=="early")),full=sum(r["full"] for r in items)))
    out(pd.DataFrame(rows),"r926/events.csv")
    out(pd.DataFrame(summary),"r926/results.csv")
if __name__=="__main__":
    f=labor();dependence(f);clocks(f)
