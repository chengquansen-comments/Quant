from pathlib import Path
import pandas as pd
import numpy as np
rows=[]
segments=[]
def skill(a):
    return 1-a.new.sum()/a.base.sum()
def calc(s):
    k=s.asset
    stage=30 if k in ("BTCUSDT","ETHUSDT") else 33
    a=pd.read_csv(f".local/r{stage}-{k}.csv",index_col="day",parse_dates=["day"])
    b=pd.read_csv(f".local/r56-{k}.csv",index_col="day",parse_dates=["day"])
    assert len(a)==1024 and len(b)==52
    z=pd.concat([a,b])
    assert z.index.equals(pd.date_range("2024-01-01","2026-12-11"))
    m=pd.DataFrame(dict(base=(z.y-z[s.baseline])**2,new=(z.y-z[s.candidate])**2,e=z.y-z[s.candidate]))
    past=m.iloc[:-52].tail(19*52)
    latest=m.tail(52)
    scores=[]
    for _,g in past.groupby(np.arange(len(past))//52):
        scores.append(skill(g))
        segments.append(dict(asset=k,model=s.model,start=g.index[0].date(),last=g.index[-1].date(),skill=skill(g)))
    assert np.isclose(skill(latest),s.skill,atol=1e-10)
    gain=latest.base-latest.new
    t=gain.rolling(7).sum().idxmin()
    remain=latest[(latest.index>t)|(latest.index<=t-pd.Timedelta(days=7))]
    weekend=(latest.index+pd.Timedelta(days=1)).dayofweek>=5
    assert weekend.sum()==15 and len(remain)==45
    return dict(asset=k,model=s.model,older_positive=sum(v>0 for v in scores),older_min=min(scores),
        older_below_new=sum(v<s.skill for v in scores),recent=s.skill,worst_origin=gain.idxmin().date(),
        omit_worst=skill(latest.drop(gain.idxmin())),worst_week_end=t.date(),omit_worst_week=skill(remain),
        weekend_wins=(gain[weekend]>0).sum(),median_weekend=latest.e[weekend].median(),
        median_other=latest.e[~weekend].median(),q4=skill(m.loc["2026-10-01":]))
for s in pd.read_csv("r56/extension.csv").itertuples():
    rows.append(calc(s))
Path("r57").mkdir(exist_ok=True)
for k,r in [("segments",segments),("summary",rows)]:
    pd.DataFrame(r).to_csv("r57/"+k+".csv",index=False,float_format="%.12g",lineterminator="\n")
print(pd.DataFrame(rows).query("model=='C'").to_string(index=False))
