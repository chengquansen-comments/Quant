"""Descriptive calibration and overlap sensitivity. No new fitted predictions."""
from pathlib import Path
import pandas as pd

def report():
    rows=[]
    for s in ("SOXX","SMH","SOXS"):
        r="r08" if s=="SOXS" else "r04"
        z=pd.read_csv(".local/"+r+"-"+s+".csv",parse_dates=[0],index_col=0)
        for yr,g in z.groupby(z.index.year):
            miss=g.y-g.Down
            # An onset is an event-labelled origin after a non-event origin, not a new crash.
            prior=z.y.shift().reindex(g.index)
            first=g.y.eq(1)&prior.eq(0)
            repeated=g.y.eq(1)&prior.eq(1)
            phases=[miss.iloc[j::5].mean() for j in range(5)]
            rows.append(dict(asset=s,year=yr,n=len(g),event_rate=g.y.mean(),mean_forecast=g.Down.mean(),
                gap=miss.mean(),phase_lo=min(phases),phase_hi=max(phases),events=int(g.y.sum()),
                adjacent=int(repeated.sum()),onset=int(first.sum()),left_censored=int((prior.isna()&g.y.eq(1)).sum())))
    out=pd.DataFrame(rows)
    assert (out.events==out.adjacent+out.onset+out.left_censored).all()
    print(out.to_string(index=False))
    out.to_csv("r17/calibration.csv",index=False,float_format="%.9g",lineterminator="\n")
if __name__=="__main__":
    report()
