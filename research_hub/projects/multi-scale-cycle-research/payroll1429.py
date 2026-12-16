"""PAYROLL-WEEKLY-CLOCK 1.0. A fixed pre-month baseline and five information dates."""
from turn422 import pd,np,out
stages=["prior_month","day11","day20","month_end","release_eve"]
def run():
    x=pd.read_csv("r1036/events.csv",parse_dates=["day"])
    x.index=pd.PeriodIndex(x.period,freq="M")
    assert x.index.is_unique
    published=x[x.valid&x["first"].notna()&x.day.notna()].sort_values("day")
    a=pd.read_csv("r1190/inputs.csv")
    a.index=pd.PeriodIndex(a.origin,freq="M")
    rows=[];skip=[]
    for t in pd.period_range("2009-10","2026-09",freq="M"):
        r=x.loc[t]
        base=x.reindex(pd.period_range(t-4,t-2,freq="M"))
        anchors=[t.start_time-pd.Timedelta(days=1),t.start_time+pd.Timedelta(days=10),t.start_time+pd.Timedelta(days=19),
                   t.end_time.normalize(),r.day-pd.Timedelta(days=1)]
        for label,origin in zip(stages,anchors):
            for delay in [0,1]:
                item=dict(period=t,release=r.day,stage=label,origin=origin,delay=delay)
                if pd.isna(origin) or pd.isna(r.day) or not r.valid or not np.isfinite(r["first"]):
                    skip.append(dict(**item,why="missing_label"));continue
                cut=origin-pd.Timedelta(days=delay)
                if not base.valid.all() or not base["first"].notna().all() or not base.day.notna().all() or base.day.max()>min(cut,anchors[0]):
                    skip.append(dict(**item,why="fixed_reference_missing"));continue
                ref=base["first"].median()
                known=published[published.day<=cut].tail(3)
                if len(known)!=3 or known.index[-1]!=known.index[0]+2:
                    skip.append(dict(**item,why="recent_reference_gap"));continue
                last_month=cut.to_period("M") if cut.is_month_end else cut.to_period("M")-1
                # Do not bridge missing releases in the monthly panel.
                if last_month not in a.index:
                    skip.append(dict(**item,why="missing_macro_month"));continue
                m=a.loc[last_month,["I","P","M","C","slope"]]
                if m.isna().any():
                    skip.append(dict(**item,why="missing_macro_controls"));continue
                assert known.index[-1]<t and cut<=origin<r.day
                rows.append(dict(**item,cutoff=cut,days=(r.day-origin).days,reference=t.start_time+pd.Timedelta(days=11),
                     last_month=last_month,threshold=ref,threshold_known=base.day.max(),payroll=known.day.iloc[-1],
                     last_report=known.index[-1],age=(cut-known.day.iloc[-1]).days,latest=known["first"].iloc[-1],
                     center=known["first"].median(),dispersion=known["first"].std(ddof=0),**m.to_dict(),
                     growth=r["first"],y=int(r["first"]<ref),decline=int(r["first"]<0)))
    g=pd.DataFrame(rows);s=pd.DataFrame(skip)
    assert len(g)+len(s)==2040
    assert g.groupby("period").y.nunique().max()==1
    out(g,"r1428/origins.csv")
    out(s,"r1428/missing.csv")
    out(g.groupby(["stage","delay"]).agg(n=("period","size"),events=("y","sum"),negative=("decline","sum"),
               last=("release","max"),lead=("days","median"),minimum=("days","min"),maximum=("days","max")).reset_index(),"r1429/support.csv")
    print(s.groupby("why").size())
if __name__=="__main__":run()
