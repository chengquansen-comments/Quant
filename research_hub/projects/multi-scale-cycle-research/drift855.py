"""US-CPI-DRIFT 1.0. Exact XNYS closes and fixed 20:00 UTC marks."""
from turn422 import pd,np,out,corr
from weekly541 import assets
from assets425 import data
import exchange_calendars as xc
def news():
    a=pd.read_csv("r846/clock.csv",index_col="t")
    names=pd.read_csv("r156/releases.csv").query("name=='cpi'").set_index("period")
    assert names.verified.all() and names.day.equals(a.day.reindex(names.index))
    z=a.reindex(sorted(names.index)).query("matched").copy()
    obs=pd.read_csv("r824/first.csv").pivot(index="observation",columns="k",values="first_monthly")
    for k in ["headline","core"]:
        z[k]=obs.loc[z.index,k]-z[k+"_late"]
        assert z[k].notna().all() and (z[k+"_gap"].abs()<.00001).all()
    z["release"]=(pd.to_datetime(z.day+" 08:30").dt.tz_localize("America/New_York").dt.tz_convert("UTC"))
    assert (z.late_date<z.day).all() and len(z)==116
    out(z.reset_index(),"r853/times.csv")
    return z
def windows(k,p,t,coin,ny):
    if coin:
        days=p.index
        close=days.tz_localize("UTC")+pd.Timedelta(hours=20)
    else:
        schedule=ny.schedule.loc["2016-10-01":"2026-12-31"]
        days=schedule.index.tz_localize(None)
        close=pd.DatetimeIndex(schedule.close)
    prices=100*p.reindex(days).to_numpy()
    seam=days.searchsorted(pd.Timestamp("2025-09-04"))
    def valid(i,j):
        return i>=0 and j<len(prices) and np.isfinite(prices[i:j+1]).all() and not (k=="ALT" and i<seam<=j)
    def change(i,j):return prices[j]-prices[i] if valid(i,j) else np.nan
    def risk(i,j):return float(np.sqrt(np.mean(np.diff(prices[i:j+1])**2))) if valid(i,j) else np.nan
    rows=[]
    for month,r in t.iterrows():
        i=close.searchsorted(r.release,side="right")
        if i==0 or i>=len(close):continue
        if not valid(i-1,i):continue
        assert close[i-1]<r.release<close[i]
        tag="all" if k!="ALT" else "two" if i<seam else "three"
        record=dict(t=month,k=k,group=tag,release=r.release,prev=close[i-1],origin=close[i],release_day=r.day,
              postponed=days[i].date()!=pd.Timestamp(r.day).date(),
              event=change(i-1,i),trend5=change(i-6,i-1),trend20=change(i-21,i-1),risk20=risk(i-21,i-1),
              one=change(i,i+1),five=change(i,i+5),later=change(i+1,i+6),future_risk=risk(i,i+5),
              headline=r.headline,core=r.core,headline_base=r.headline_late,core_base=r.core_late)
        if valid(i,i+5):
            record["end"]=close[i+5]
            record["mature"]=close[i+5].normalize()+pd.Timedelta(days=3)
        if k=="ALT" and i-21<seam<=i+6:
            for f in ["event","one","five","later","future_risk"]:record[f]=np.nan
        rows.append(record)
    return pd.DataFrame(rows)
def report(z):
    g=z.groupby(["k","group"])
    out(g.agg(event=("event","count"),postponed=("postponed","sum"),five=("five","count"),
          delayed=("later","count"),first=("origin","min"),last=("origin","max")).reset_index(),"r853/coverage.csv")
    rows=[]
    for (k,tag),f in g:
        for x,other in [("headline","core"),("core","headline")]:
            for y in ["event","one","five","later"]:
                a=f[[x,y,"trend5","risk20",other,"release"]].dropna()
                for sample,v in [("all",a),("post22",a[a.release.dt.year>=2022]),
                         ("omit",a[~a.release.dt.year.isin([2020,2021])]),("trim",a.drop(a[x].abs().nlargest(2).index))]:
                    if not len(v):continue
                    d=v.drop(columns="release")
                    use=len(d)>=12 and d.nunique().min()>=3
                    rows.append(dict(asset=k,group=tag,key=x,window=y,sample=sample,n=len(d),
                      above=(v[x]>0).sum(),positive=v.loc[v[x]>0,y].mean(),negative=v.loc[v[x]<0,y].mean(),
                      raw=corr(d,0) if use else None,partial=corr(d,1) if use else None))
    a=pd.DataFrame(rows)
    out(a[(a["sample"]=="all")&(a.window!="later")],"r854/response.csv")
    out(a,"r855/robust.csv")
def run():
    t=news()
    coins,etfs=assets()
    etfs["IEF"]=data()["IEF"]
    ny=xc.get_calendar("XNYS")
    frames=[]
    for group,coin in [(coins,True),(etfs,False)]:
        for k,p in group.items():
            if k=="BTC_ALT":continue
            frames.append(windows(k,p,t,coin,ny))
    z=pd.concat(frames,ignore_index=True)
    report(z)
    for k in ["SPY","TLT"]:
        anchor=z[z.k==k].set_index("t")
        z[k]=z.t.map(anchor.event)
        z[k+"_time"]=z.t.map(anchor.origin)
    out(z,"r853/panel.csv")
if __name__=="__main__":run()
