"""Monthly information contrasts on same-vintage financial conditions. No cryptocurrency screening."""
from financial1275 import pd,np,out,Path,series,names
from turn422 import ridge
from predict956 import nonoverlap
from endpoints1276 import diagnostics
def controls(x):
    snapshots=pd.read_csv("r1004/vintages.csv").query("usable").set_index("quarter")
    stamps=pd.read_csv("r1003/calendar.csv",index_col="quarter")
    dated=snapshots.join(stamps.known).set_index("known")
    dated.index=pd.to_datetime(dated.index,format="mixed")
    dated=dated[["supply","demand"]]
    extra=pd.read_csv("r1099/financial.csv",parse_dates=["day"])
    add=extra[extra.k.isin(["C","demand"])].set_index("k")
    survey=add.loc["C","day"]
    assert survey==add.loc["demand","day"]
    dated.loc[survey+pd.Timedelta(hours=14)]=[add.loc["C","value"],add.loc["demand","value"]]
    dated=dated.dropna().sort_index()
    assert dated.index.is_unique
    moves=pd.read_csv("r690/actions.csv",index_col="date",parse_dates=True).midpoint
    events=[("M",day,q,np.nan) for day,q in pd.read_csv("r690/actions.csv",index_col="date",parse_dates=True).delta.items() if q]
    events+=[("C",day,r.supply,r.demand) for day,r in dated.iterrows()]
    for q in extra[extra.k.eq("M")].itertuples():
        if q.day<=pd.Timestamp("2026-11-30"):
            assert q.delta==0 and q.value==moves.iloc[-1]
            moves.loc[q.day]=q.value
    trend=moves.groupby(moves.index.to_period("M")).last().reindex(pd.period_range("1994-02","2026-11",freq="M")).ffill()
    rows=[]
    for r in x.itertuples():
        t=r.month
        c=dated[dated.index<t.end_time]
        rows.append(dict(month=t,latest_survey=c.index[-1],supply=c.supply.iloc[-1],demand=c.demand.iloc[-1],
             target=trend[t],adjustment=trend[t]-trend[t-3]))
    r=x.merge(pd.DataFrame(rows),on="month",validate="one_to_one")
    out(r,"r1276/financial.csv")
    diagnostics(r,events)
    check=[]
    for span in [4,13]:
        g=r.copy()
        for field in ["credit","risk","leverage","total","adjusted"]:
            a=g[field+str(span)]
            g[field+"_side"]=np.sign(a)
            g[field+"_cross"]=a.gt(0)&a.shift().le(0)&g.month.eq(g.month.shift()+1)
        outcols=["month","end","latest_survey","supply","demand","adjustment","target"]+[k for k in g if k.endswith("_cross") or k.endswith("_side")]
        check.append(g[outcols].assign(weeks=span))
    out(pd.concat(check,ignore_index=True),"r1276/states.csv")
    return r,trend
def dataset():
    x=pd.read_csv("r1274/observed.csv")
    x.month=pd.PeriodIndex(x.month,freq="M")
    r,trend=controls(x)
    features=pd.read_csv("r1190/inputs.csv").rename(columns={"origin":"month","last":"economic"})
    features.month=pd.PeriodIndex(features.month,freq="M")
    a=r.merge(features,on="month",validate="one_to_one")
    targets=pd.read_csv("r1191/outcomes.csv").rename(columns={"target":"k","origin":"month"})
    targets.month=pd.PeriodIndex(targets.month,freq="M")
    records=[]
    for t in a.month:
        for h in [1,3,6,12]:
            if t+h<=pd.Period("2026-08"):
                records.append(dict(month=t,k="M",h=h,mature=str(t+h+1),y=trend[t+h]-trend[t],hold=trend[t]-trend[t-h]))
    y=pd.concat([targets[targets.k.isin(["I","P"])],pd.DataFrame(records)],ignore_index=True)
    z=a.merge(y[["month","k","h","mature","y","hold"]],on="month")
    z.mature=pd.PeriodIndex(z.mature,freq="M")
    return z
def path(d,k,h,nweeks,era):
    suffix=str(nweeks)
    small=[k,k+"prior"]
    c=small+[q for q in "IPMC" if q!=k]+["slope","spread","risk"+suffix,"leverage"+suffix]
    extra=["credit"+suffix]
    a=d.dropna(subset=c+extra+["y","hold"]).sort_values("month")
    assert a.mature.is_monotonic_increasing and a.month.is_unique
    n=np.searchsorted(a.mature.array.asi8,a.month.array.asi8,side="left")
    ix=np.flatnonzero(n>=60)
    if not len(ix):return None
    v=a.iloc[ix][["month","k","h","mature","hold","y","latest_survey"]].copy()
    v["era"]=era;v["weeks"]=nweeks;v["n_train"]=n[ix]
    v["last"]=a.mature.iloc[n[ix]-1].values
    v["sign"]=np.sign(a[extra[0]].values[ix])
    assert (v["last"]<v.month).all()
    v["separate"]=nonoverlap(v.assign(origin=(v.month+1).dt.to_timestamp(),end=(v.month+h).dt.to_timestamp(how="end")))
    y=a.y.to_numpy()
    v["U"]=[y[:n[i]].mean() for i in ix]
    v["zero"]=0.
    for label,cols in [("S",small),("C",c),("Sx",small+extra),("Cx",c+extra)]:
        X=a[cols].to_numpy()
        v[label]=[ridge(X[:n[i]],y[:n[i]],X[i]) for i in ix]
    return v
def score(v):
    years=v.month.dt.year;last=v.mature.dt.year
    t=v.month.array.asi8
    i,j=np.where(t[:,None]+int(v.h.iloc[0])<=t[None,:])
    passed=bool(len(i))
    support=len(v)>=60 and years.nunique()>=8 and sum(v.separate)>=20 and min((v.sign>0).sum(),(v.sign<0).sum())>=10
    data=dict(n=len(v),independent=v.separate.sum(),years=years.nunique(),positive=(v.sign>0).sum(),negative=(v.sign<0).sum())
    for power in [2,1]:
        suffix="" if power==2 else "_abs"
        loss=v[["U","zero","hold","S","C","Sx","Cx"]].sub(v.y,axis=0).abs().pow(power)
        avg=loss.mean()
        data.update({k+suffix:q for k,q in avg.items()})
        for ref in ["S","C"]:
            gap=(loss[ref]-loss[ref+"x"]).to_numpy()
            def val(mask):
                den=loss.loc[mask,ref].sum()
                return gap[mask].sum()/den if den else np.nan
            keep=np.ones(len(v),bool)
            if len(i):
                b=np.argmax(gap[i]+gap[j]);keep[[i[b],j[b]]]=False
            diag=dict(gain=1-avg[ref+"x"]/avg[ref],trim=val(keep),separate=val(v.separate),
                clean=val((years>2021)|(last<2020)),omit=min((val((years>y)|(last<y)) for y in range(years.min(),last.max()+1) if ((years>y)|(last<y)).any()),default=np.nan))
            data.update({ref+"_"+a+suffix:r for a,r in diag.items()})
            passed &= (diag["gain"]>=.01 if power==2 else True) and all(w>0 for w in diag.values()) and avg[ref+"x"]<min(avg.U,avg["zero"],avg.hold)
    return dict(**data,support=support,pass_screen=bool(support and passed))
def run():
    a=dataset()
    rows=[];paths=[]
    for (k,h),v in a.groupby(["k","h"]):
        for era,z in [("all",v),("since2018",v[v.month>=pd.Period("2018-01")])]:
            for weeks in [4,13]:
                d=path(z,k,h,weeks,era)
                if d is None:continue
                rows.append(dict(k=k,h=h,era=era,weeks=weeks,**score(d)))
                paths.append(d)
    p=pd.concat(paths,ignore_index=True)
    out(p,"r1277/paths.csv")
    s=pd.DataFrame(rows)
    out(s,"r1277/metrics.csv")
    result=[]
    for (k,h),g in s.groupby(["k","h"]):
        v=g[(g.era=="all")&(g.weeks==13)].iloc[0]
        enough=len(g)==4 and g.support.all()
        good=enough and g.pass_screen.all()
        result.append(dict(id=f"FINANCIAL-{k}-{h}",asset=k,h=h,n=v.n,independent=v.independent,skill=v.C_gain,checks=len(g),
             successes=int(g.pass_screen.sum()),pass_screen=good,outcome="BLOCKED" if not enough else "EXPLORATORY" if good else "REJECTED"))
    f=pd.DataFrame(result)
    out(f,"r1278/scores.csv")
    print(len(p),f.outcome.value_counts())
if __name__=="__main__":run()
