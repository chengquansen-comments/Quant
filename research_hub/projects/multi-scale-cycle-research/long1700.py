"""EA-MONEY-LONG 1.0. Restore each printed release date, then isolate a common monetary definition."""
from money1687 import pd,np,Path,out,changes,states,match
from euro1654 import state
from predict956 import nonoverlap
day=pd.Timedelta(days=1)
def load():
    d=pd.read_csv("r1695/extraction.csv").set_index("period")
    for k in ["printed","title","m3","m1","m3_prior","m1_prior"]:
        assert d[k].equals(d["alt_"+k])
    corrections=pd.read_csv("first1696.csv").set_index("period")
    for k in ["printed","m3","m1","m3_prior","m1_prior"]:
        assert set(corrections[corrections[k].notna()].index)==set(d[d[k].isna()&(d.index>="1999-09" if k.startswith("m1") else d.index>="1998-11")].index)
        d[k]=d[k].fillna(corrections[k])
    assert d.printed.notna().all() and d.printed.is_unique and d.printed.is_monotonic_increasing
    f=d[d.printed!=d.catalog].reset_index()
    assert f.period.tolist()==["2001-12","2002-09","2002-10"]
    b=pd.read_csv("r1688/values.csv")
    frames=[]
    for k in ["m3","m1"]:
        u=d.reset_index()[["period","catalog","printed",k,k+"_prior"]].copy()
        u.columns=["period","catalog","day","current","prior"]
        u["axis"]=k.upper()
        v=b[b.axis==k.upper()]
        for name in ["current","prior"]:
            assert np.allclose(u.set_index("period").loc[v.period,name].to_numpy(),v[name])
        frames.append(u)
    h=pd.read_csv("r1682/values.csv").query("axis in ['M1','M3']")[["period","day","axis","current","prior"]].copy()
    h["catalog"]=h.day
    t=pd.concat(frames+[h],ignore_index=True)
    for k in ["day","catalog"]:t[k]=pd.to_datetime(t[k])
    t=pd.concat([changes(t[t.current.notna()].copy()),t[t.current.isna()]],ignore_index=True).sort_values(["axis","period"])
    assert len(t)==672 and (t.day>pd.PeriodIndex(t.period,freq="M").end_time.normalize()).all()
    out(t,"r1696/long.csv")
    b=t[(t.period>="2002-01")].copy()
    assert b.current_change.notna().all() and b.apparent.notna().all()
    out(b.groupby("axis").agg(n=("period","size"),revised=("revised","sum"),same=("same","sum"),
          opposite=("opposite","sum"),only_restated=("only_restatement","sum"),only_new=("only_new","sum")).reset_index(),"r1696/revisions.csv")
    return b
def next_turn(a,b):
    rows=[]
    for r in a[a.turn].itertuples():
        prior=b[b.day<=r.day]
        if not len(prior) or not prior.initialized.iloc[-1]:continue
        later=b[(b.day>r.day)&b.turn]
        for h in [30,90,180,365]:
            end=r.day+h*day
            if end>b.day.max():continue
            ok=len(later)>0 and later.day.iloc[0]<=end
            e=later.iloc[0] if ok else None
            rows.append(dict(source=r.axis,target=b.axis.iloc[0],origin=r.day,h=h,through=end,source_period=r.period,sign=r.phase,
                same=prior.day.iloc[-1]==r.day and prior.turn.iloc[-1],observed=ok,early=ok and r.day<e.low,
                confirmed=e.day if ok else pd.NaT,start=e.low if ok else pd.NaT,direction=e.phase if ok else 0))
    return rows
def run():
    for n in range(1696,1701):Path("r"+str(n)).mkdir(exist_ok=True)
    b=load()
    a=pd.concat([states(g,k) for _,g in b.groupby("axis") for k in ["apparent","current_change"]],ignore_index=True)
    out(a,"r1697/states.csv")
    out(match(a),"r1697/matches.csv")
    series={k:v for k,v in a[a.method=="current_change"].groupby("axis")}
    policy=pd.read_csv("r1500/policy.csv",parse_dates=["decision"]).rename(columns={"decision":"day","net":"value"})
    policy["period"]=policy.day.dt.strftime("%Y-%m-%d")
    series["M"]=state("M",policy[policy.value!=0])
    rows=[]
    for k,s in series.items():
        for t,v in series.items():
            if k!=t:rows+=next_turn(s,v)
    d=pd.DataFrame(rows)
    d["common"]=d.groupby(["source","target","origin"]).h.transform("size")==4
    out(d,"r1698/links.csv")
    summary=[]
    for sample,z in [("all",d),("common",d[d.common])]:
        for (k,t,h),g in z.groupby(["source","target","h"]):
            e=g[g.early]
            summary.append(dict(sample=sample,source=k,target=t,h=h,n=len(g),simultaneous=g.same.sum(),observed=g.observed.sum(),
                early=g.early.sum(),distinct=e.confirmed.nunique(),up=e[e.direction>0].confirmed.nunique(),
                down=e[e.direction<0].confirmed.nunique(),independent=nonoverlap(g.assign(end=g.through+day)).sum()))
    s=pd.DataFrame(summary)
    out(s,"r1699/summary.csv")
    q=b[b.catalog!=b.day].copy()
    q["first_policy"]=q.catalog.map(lambda t:policy.day[policy.day>t].min())
    q["intervening_move"]=q.first_policy<=q.day
    out(q,"r1700/dates.csv")
    counts=a[a.turn].copy()
    counts["stage"]=pd.cut(counts.day.dt.year,bins=[2001,2008,2015,2021,2026],labels=["2002-08","2009-15","2016-21","2022-26"])
    out(counts.groupby(["stage","axis","method","phase"],observed=True).size().reset_index(name="n"),"r1700/events.csv")
    print(s.query("sample=='common' & h==180").to_string(index=False))
if __name__=="__main__":run()
