"""US-BEIGE-LEAD 1.0. Keep current-month co-movement separate from genuinely future windows."""
from lead1357 import pd,np,out,macro,Path,store
from predict956 import nonoverlap
from energy1616 import day
def align():
    reports=pd.read_csv("r1807/sources.csv",parse_dates=["day"])
    m=macro()
    a=pd.read_csv("r1807/signals.csv").query("expect==0")
    a=a.pivot(index=["code","mode"],columns="axis",values=["balance","n"])
    a.columns=[x+"_"+k for x,k in a.columns]
    a=a.reset_index().merge(reports[["day","code"]],on="code",validate="many_to_one")
    d=a.rename(columns={"day":"origin"}).sort_values("origin")
    dates=[]
    for k,g in m.groupby("axis"):
        for r in reports.itertuples():
            old=g[g.day<=r.day];later=g[g.day>r.day]
            if not len(old) or not len(later):continue
            b=old.iloc[-1];next_report=later.iloc[0]
            when=g[g.unit==r.day.strftime("%Y-%m")] if k in ("I","P") else None
            same=when.day.iloc[0] if when is not None and len(when) and when.valid.iloc[0] else pd.NaT
            dates.append(dict(axis=k,code=r.code,day=r.day,previous=b.day,age=(r.day-b.day).days,
                      known=b.valid,upcoming=next_report.day,valid=next_report.valid,
                      reference=next_report.unit,interval=(next_report.day-r.day).days,
                      same_month=same,wait=(same-r.day).days))
        d=pd.merge_asof(d,g[["day","valid","initialized","value","phase","warning","age"]].rename(
           columns={u:k+"_"+u for u in ["day","valid","initialized","value","phase","warning","age"]}),left_on="origin",right_on=k+"_day")
        d.loc[~d[k+"_valid"].eq(True),k+"_value"]=np.nan
    out(pd.DataFrame(dates),"r1808/calendar.csv")
    out(d,"r1808/information.csv")
    return d,m
def comparisons(d,m):
    rows=[]
    for k,g in m[m.axis.isin(["I","P"])].groupby("axis"):
        table=g.set_index("unit")
        for r in d.itertuples():
            t=r.origin
            for h in (0,1,3,6,12):
                b=t.to_period("M")+h
                if str(b) not in table.index:continue
                v=table.loc[str(b)]
                if not v.valid or v.day<=t:continue
                assert (b.start_time>t)==(h>0)
                signal=r.balance_activity if k=="I" else r.balance_prices
                field=r.balance_jobs if k=="I" else r.balance_activity
                earlier=table[(table.day>t)&(table.day<=v.day)]
                rows.append(dict(code=r.code,mode=r.mode,origin=t,target=k,h=h,start=b.start_time,mature=v.day,
                       days=(v.day-t).days,earlier=h>0,signal=signal,second=field,truth=v.value,
                       gap=not earlier.valid.all(),current=getattr(r,k+"_value"),phase=getattr(r,k+"_phase")))
    a=pd.DataFrame(rows)
    store(a,"r1809/measurements.csv.gz")
    profile=[]
    for keys,g in a[a.signal.notna()&a.current.notna()&~a.gap].groupby(["mode","target","h"]):
        sep=nonoverlap(g.assign(end=g.mature+day))
        r=g[["signal","second","truth","current"]].rank().corr().truth
        profile.append(dict(zip(["mode","target","h"],keys),n=len(g),independent=sep.sum(),same=(g.signal*g.truth>0).sum(),
                     pos=(g.signal>0).sum(),neg=(g.signal<0).sum(),median=g.days.median(),rho=r.signal,
                     second=r.second,previous=r.current,split=g[sep][["signal","truth"]].rank().corr().iloc[0,1]))
    out(pd.DataFrame(profile),"r1809/summary.csv")
def events(d,m):
    rows=[]
    for k,g in m.groupby("axis"):
        for r in d[d["mode"]=="national"].itertuples():
            t=r.origin
            old=g[g.day<=t];rest=g[g.day>t]
            if not len(old) or not old.iloc[-1].initialized or not old.iloc[-1].valid:continue
            turns=rest[rest.turn]
            for h in (30,90,180,365):
                end=t+h*day
                if end>g.day.max() or not rest[rest.day<=end].valid.all():continue
                event=turns.iloc[0] if len(turns) and turns.day.iloc[0]<=end else None
                hit=event is not None
                rows.append(dict(axis=k,code=r.code,origin=t,h=h,end=end,turn=hit,early=hit and event.low>t,
                   prior=old.phase.iloc[-1],warning=old.warning.iloc[-1],side=event.phase if hit else None,
                   first=event.low if hit else pd.NaT,confirm=event.day if hit else pd.NaT))
    v=pd.DataFrame(rows)
    store(v,"r1810/windows.csv.gz")
    out(v.groupby(["axis","h"]).agg(n=("origin","size"),announced=("turn","sum"),early=("early","sum")).reset_index().merge(
        v[v.early].groupby(["axis","h"]).confirm.nunique().reset_index(name="unique"),on=["axis","h"],how="left").fillna(0),"r1810/cohorts.csv")
if __name__=="__main__":
    for n in range(1808,1811):Path("r"+str(n)).mkdir(exist_ok=True)
    a,b=align();comparisons(a,b);events(a,b)
