"""ACTIVITY-CLOCK 1.0. Price histories are conditional descriptions, not prospective actions."""
from jobs1037 import markets,pd,np,out
from predict956 import nonoverlap
def run():
    a=pd.read_csv("r1248/alerts.csv",parse_dates=["day"])
    records=[]
    for k,p in markets():
        for e in a.itertuples():
            t=e.day
            first=p.index.searchsorted(t,side="right")
            prior=p.index.searchsorted(t,side="left")-1
            assert p.index[prior]<t<p.index[first]
            for h in [1,3,6,12]:
                early=p.index.searchsorted(t-pd.DateOffset(months=h),side="right")-1
                final=p.index.searchsorted((t.to_period("M")+h).end_time,side="right")-1
                if p.index[final].to_period("M")!=t.to_period("M")+h:continue
                for label in ([e.signal] if e.signal!="none" else [])+(["early_recovery"] if e.initial_recovery else []):
                    records.append(dict(asset=k,day=t,signal=label,h=h,start=p.index[early],prior=p.index[prior],origin=p.index[first],
                             end=p.index[final],before=p.iloc[prior]-p.iloc[early],bridge=p.iloc[first]-p.iloc[prior],
                             post=p.iloc[final]-p.iloc[first]))
    z=pd.DataFrame(records)
    out(z,"r1252/changes.csv")
    rows=[]
    for (k,signal,h),v in z.groupby(["asset","signal","h"]):
        keep=v.post.abs().nlargest(1).index
        rows.append(dict(asset=k,signal=signal,h=h,n=len(v),independent=nonoverlap(v).sum(),
            prior=v.before.mean(),post=v.post.mean(),positive=v.post.gt(0).sum(),excluding_peak=v.drop(index=keep).post.mean()))
    out(pd.DataFrame(rows),"r1252/influence.csv")
    e=pd.read_csv("r1232/eligible.csv").tail(1)
    assert e.release_date.iloc[0]=="2026-11-23"
    out(e[["month","release_date","index","ma3","diffusion","positive","negative","improved","deteriorated",
          "indicators_available"]],"r1253/visible.csv")
if __name__=="__main__":run()
