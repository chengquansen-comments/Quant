"""HICP-BEFORE-FLASH 1.0. As-of prior releases. Actual December 2026 flash is deliberately absent."""
from eurofx1510 import rates,ridge,pd,np,out,store
from pathlib import Path
from update import read,put
import hashlib
day=pd.Timedelta(days=1)
keys=["cut","wait"]
clocks=[0,8,15,25]
forecast_cols=["zero","U","inverse","S","C","Sx","Cx"]
def inputs():
    oil=pd.read_csv("r1611/states.csv",parse_dates=["day","start","end"]).query("span==4").copy()
    fx=rates().EURUSD
    oil["eur"]=oil.signal.to_numpy()-fx.asof(pd.DatetimeIndex(oil.end)).to_numpy()+fx.asof(pd.DatetimeIndex(oil.start)).to_numpy()
    assert oil.eur.notna().all() and (oil.end<=oil.day).all()
    a=pd.read_csv("r1637/earlier.csv",parse_dates=["day"])
    b=pd.read_csv("r1631/published.csv",parse_dates=["day"])
    d=pd.concat([a[a.period<="2017-07"],b[b.period>"2017-07"]]).sort_values("day")
    d=d[d.period<"2026-12"]
    assert not d.duplicated(["period","release"]).any()
    flash=d[d.release=="FLS"].set_index("period")
    assert flash.index.max()=="2026-11"
    g=pd.read_csv("r1652/production.csv",parse_dates=["day"])
    m=pd.read_csv("r1696/long.csv",parse_dates=["day"]).pivot(index="day",columns="axis",values="current")
    bad=["2026-01","2026-02","2026-03"]
    rows=[]
    for q in pd.period_range("2012-07","2026-12",freq="M"):
        month=str(q);future=month=="2026-12"
        announced=pd.NaT if future else flash.loc[month,"day"]
        y=np.nan if future else flash.loc[month,"value"]
        for cut in clocks:
            t=q.start_time+day*(cut-1)
            if t>=pd.Timestamp("2026-12-16"):continue
            assert future or t<announced
            seen=d[d.day<=t].drop_duplicates("period",keep="last").set_index("period")
            anchor=pd.Period(seen.index[-1],freq="M")
            assert anchor<q
            recent=seen.iloc[-1]
            latest=recent.value
            prev=seen.loc[str(anchor-3),"value"]
            previous_year=seen.loc[str(q-12),"value"]-seen.loc[str(anchor-12),"value"]
            real=g[g.day<=t].iloc[-1];money=m[m.index<=t].iloc[-1]
            for wait in (0,7):
                end=t-day*wait
                now=oil[oil.day<end].iloc[-1];old=oil[oil.day<end-pd.DateOffset(years=1)].iloc[-1]
                assert now.day<t and old.day<now.day and (now.end<t)
                rows.append(dict(target=month,cut=cut,wait=wait,origin=t,year=q.year,economic_start=q.start_time,
                    mature=announced,actual=y,truth=y-latest,latest=latest,reference=str(anchor),release=recent.day,
                    pending=int(recent.release=="FLS"),distance=q.ordinal-anchor.ordinal,trend=round(latest-prev,5),
                    inverse=-round(previous_year,5),ip_day=real.day,im=real.rate,iq=real.value,
                    money=money.name,M1=money.M1,M3=money.M3,oil_day=now.day,old_day=old.day,
                    level=now.eur,old=old.eur,change=now.eur-old.eur,eligible=month not in bad,forward=future))
    z=pd.DataFrame(rows)
    assert z.loc[z.forward,"actual"].isna().all() and len(z[z.forward])==6
    assert all((z[f]<=z.origin).all() for f in ["oil_day","money","ip_day","release"])
    out(z,"r1723/origins.csv")
    return z
def fit(g):
    v=g[g.eligible].sort_values("origin").reset_index(drop=True)
    history=v[~v.forward]
    assert history.mature.is_monotonic_increasing and history.target.is_unique
    n=np.searchsorted(history.mature.values,v.origin.values,side="left")
    ix=np.flatnonzero(n>=36)
    a=v.iloc[ix].copy()
    a["last"]=history.mature.iloc[n[ix]-1].array;a["n_train"]=n[ix]
    assert (a["last"]<a.origin).all()
    s=["latest","trend","pending","distance"]
    c=s+["im","iq","M1","M3","inverse"]
    y=history.truth.to_numpy()
    a["zero"]=0.
    a["U"]=[y[:n[i]].mean() for i in ix]
    for k,f in [("S",s),("C",c),("Sx",s+["change"]),("Cx",c+["change"])]:
        x=v[f].to_numpy(float)
        assert np.isfinite(x).all()
        a[k]=[ridge(x[:n[i]],y[:n[i]],x[i]) for i in ix]
    return a
def run():
    for n in [1723,1724,1725]:Path("r"+str(n)).mkdir(exist_ok=True)
    z=inputs()
    a=pd.concat([fit(g) for _,g in z.groupby(keys)],ignore_index=True)
    b=a[a.forward].copy()
    b[forecast_cols]=b[forecast_cols].add(b.latest,axis=0)
    keep=["target","cut","wait","origin","reference","release","ip_day","oil_day","old_day","money","latest","n_train","last"]+forecast_cols
    f=Path("r1725/frozen.csv")
    out(b[keep],f)
    digest=hashlib.sha256(f.read_text(encoding="utf-8-sig").replace("\r\n","\n").encode()).hexdigest()
    lock=dict(locked_on="2026-12-16",time_zone="Asia/Shanghai",status="UNSCORED",target="2026-12",measure="EA HICP flash YoY percent",
              sha256_lf=digest,observations=1,forecasts=len(b),primary="Cx",primary_cut=15,primary_wait=0)
    p=Path("r1725/lock.json")
    if p.exists():assert read(p)==lock
    else:put(p,lock)
    store(a[~a.forward],"r1724/history.csv.gz")
    print(b[["cut","wait","latest","change","S","C","Sx","Cx"]].round(4).to_string(index=False))
if __name__=="__main__":run()
