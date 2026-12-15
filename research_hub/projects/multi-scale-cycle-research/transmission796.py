"""CN-NBS-HISTORY 1.0. Separate reference, publication and genuinely future outcomes."""
from nbs791 import pd,np,out,cut
from fx727 import frame
from long436 import assets
def clock():
    x=pd.read_csv("r791/facts.csv",parse_dates=["known"])
    x.month=pd.PeriodIndex(x.month,freq="M")
    x["usable"]=x.known.dt.to_period("M")
    x["lag"]=x.usable.array.asi8-x.month.array.asi8
    x["orders_gap"]=x.orders-x.finished
    x["input_gap"]=x.inputs-x.factory
    r=[]
    for k,b in x.groupby("kind"):
        d=b[b.timely]
        r.append(dict(k=k,n=len(b),joint=b.joint.sum(),timely=len(d),same=(d.lag==0).sum(),one=(d.lag==1).sum(),
                slower=(d.lag>1).sum(),latest=d.month.max(),eligible=d.known.max()))
    out(pd.DataFrame(r),"r792/coverage.csv")
    w=x[x.timely&~x.joint].copy()
    w["key"]=w.kind
    return {k:z.set_index("month").sort_index() for k,z in w.groupby("key")}
def compare(d):
    pairs=[];rows=[];checks=[]
    for a,k,b in [("PMI","orders_gap","IP"),("PMI","production","IP"),("PMI","inputs","PPI"),
                  ("PMI","factory","PPI"),("PPI","mom","CPI")]:
        source=d[a].dropna(subset=[k])
        output=d[b].dropna(subset=["mom"])
        for label in ["coincident","next_economic","after_known"]:
            records=[]
            for t,z in source.iterrows():
                e=t if label=="coincident" else t+1 if label=="next_economic" else z.usable+1
                if e not in output.index:continue
                v=output.loc[e]
                if label=="after_known":assert z.known<e.start_time and z.known<v.known
                records.append(dict(source=a,series=k,target=b,clock=label,observed=t,known=z.known.date(),
                      economic=e,target_known=v.known.date(),strict=z.known<e.start_time,input=z[k],result=v.mom))
            if not records:continue
            f=pd.DataFrame(records)
            f["latest"]=~f.duplicated("economic",keep="last")
            pairs.append(f)
            # Last available release in the usable month, never choose based on target value.
            g=f[f.latest].copy()
            delta=50 if k in ["production","inputs","factory"] else 0
            r=np.sign(g.input-delta)*np.sign(g.result)
            def rank(v):return v.input.rank().corr(v.result.rank()) if len(v)>2 else None
            rows.append(dict(source=a,series=k,target=b,clock=label,n=len(f),distinct=len(g),strict=g.strict.sum(),
               positive=(r>0).sum(),negative=(r<0).sum(),ties=(r==0).sum(),rank=rank(g),
               low=min(rank(g[g.economic.dt.year!=yr]) for yr in g.economic.dt.year.unique()) if len(g)>5 else None,
               high=max(rank(g[g.economic.dt.year!=yr]) for yr in g.economic.dt.year.unique()) if len(g)>5 else None))
            if label=="after_known":
                s=np.sign(g.set_index("economic").result)
                full=s.reindex(pd.period_range(s.index.min(),s.index.max(),freq="M"))
                up=((full>0)&(full.shift()<0)).sum()
                down=((full<0)&(full.shift()>0)).sum()
                checks.append(dict(key=k,target=b,n=len(g),up=up,down=down,
                        status="BLOCKED" if len(g)<60 or up+down<10 else "L1_FEASIBLE"))
    out(pd.concat(pairs,ignore_index=True),"r793/pairs.csv")
    out(pd.DataFrame(rows),"r793/lead.csv")
    out(pd.DataFrame(checks),"r796/support.csv")
def monetary(d):
    x=pd.read_csv("r545/credit.csv",parse_dates=["known"])
    x.month=pd.PeriodIndex(x.month,freq="M")
    m=x.set_index("month")[["m2_change","m2_yoy","residual_yoy","known"]].copy()
    rows=m.index[m.m2_change.notna()]
    assert np.allclose(m.m2_change.loc[rows],m.m2_yoy.loc[rows].values-m.m2_yoy.loc[rows-1].values)
    m["credit"]=m.residual_yoy
    m=m.rename(columns={"known":"money_credit_at"}).join(d["PMI"][["orders","known"]].rename(columns={"known":"growth_at"}))
    m=m.join(d["PPI"][["mom","known"]].rename(columns={"known":"price_at"}))
    ok=m[["m2_change","credit","orders","mom","money_credit_at","growth_at","price_at"]].notna().all(axis=1)
    m["usable"]=m[["money_credit_at","growth_at","price_at"]].max(axis=1).where(ok)
    m["breadth"]=((m.m2_change>0).astype(int)+(m.credit>0).astype(int)+(m.orders>50).astype(int)+(m.mom>0).astype(int)).where(ok)
    out(m.reset_index(),"r794/joined.csv")
def pricing(d):
    x=frame("r722/outcomes.csv")[["USD4"]]
    r=assets()
    for k in ["Chips","Oil"]:x[k]=r[k].rolling(3).sum().shift(-3)*100
    source=d["PMI"].dropna(subset=["orders_gap"]).drop_duplicates("usable",keep="last")
    z=source[["usable","known","orders_gap","production","inputs","factory"]].reset_index().set_index("usable").join(x).dropna()
    out(z.reset_index(),"r795/origins.csv")
    rows=[]
    for signal in ["orders_gap","production","inputs","factory"]:
        for k in x.columns:
            for sign,sub in z.groupby(np.sign(z[signal]-(0 if signal=="orders_gap" else 50))):
                selected=[]
                for t in sub.index:
                    if not selected or selected[-1]+3<=t:selected.append(t)
                rows.append(dict(signal=signal,k=k,sign=sign,n=len(sub),separate=len(selected),
                         up=sub[k].gt(0).sum(),med=sub[k].median(),avg=sub[k].mean()))
    out(pd.DataFrame(rows),"r795/summary.csv")
if __name__=="__main__":
    d=clock()
    compare(d)
    monetary(d)
    pricing(d)
