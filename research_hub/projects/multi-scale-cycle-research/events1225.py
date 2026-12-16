"""RATE-AND-INFORMATION 1.0. Same EURUSD reference calendar, two distinct measurement conventions."""
from policy289 import tables
from euro1220 import pd,np,out,path,source,rates,main
def inputs():
    ea=source();u,_,w=tables()
    frames=[]
    for window,us,idx in [("statement",u,1),("event",w,3)]:
        raw=pd.read_excel(path,sheet_name=idx)
        raw.index=ea[window].index
        region=raw[["OIS_1Y","STOXX50","EURUSD"]].copy()
        region.columns=["rate","equity","fx"]
        amer=us[us.Unscheduled==0][["OIS1Y","SP500","EURUSD"]].copy()
        amer.columns=region.columns;amer["rate"]*=100
        for bank,x in [("ECB",region),("Fed",amer)]:
            a=x.loc["2004-01":"2025-10"].copy()
            a["window"]=window;a["bank"]=bank
            a["stance"]=a.rate*(1 if bank=="ECB" else -1)
            a["side"]=np.sign(a.stance)
            a["class"]=np.select([a[["rate","fx","equity"]].isna().any(axis=1),
                      (a.rate.abs()<1.e-9)|(a.equity.abs()<1.e-9),a.rate*a.equity>0],
                      ["missing","zero","together"],default="opposite")
            a["v1"]=a.stance.where(a["class"]=="together",0.)
            frames.append(a.rename_axis("day").reset_index())
    v=pd.concat(frames,ignore_index=True)
    out(v.groupby(["bank","window","class"]).size().rename("n").reset_index(),"r1224/support.csv")
    joined=v.pivot(index=["bank","day"],columns="window",values="class").reset_index()
    out(joined.groupby(["bank","statement","event"]).size().rename("n").reset_index(),"r1224/switches.csv")
    return v
def run():
    v=inputs()
    px=rates().EURUSD
    series=px.to_numpy()
    daily=np.diff(series)
    def rms(a,b):return np.sqrt((daily[a:b]**2).mean())
    rows=[]
    for (bank,window),g in v.groupby(["bank","window"]):
        other=pd.DatetimeIndex(v[(v.bank!=bank)&(v.window==window)].day)
        for item in g[g["class"]!="missing"].to_dict("records"):
            t=item["day"]
            i=px.index.searchsorted(t,side="left")-1
            j=px.index.searchsorted(t,side="right")
            assert px.index[i]<t<px.index[j]
            common=dict(period=str(t.date()),bank=bank,window=window,kind=item["class"],v1=item["v1"],
                   stance=item["stance"],side=item["side"],fx=item["fx"],equity=item["equity"],
                   gap=series[j]-series[i],near=any(abs((other-t).days)<=2),same=t in other,
                   r21=series[i]-series[i-21],r5=series[i]-series[i-5],r63=series[i]-series[i-63],
                   v21=rms(i-21,i),v5=rms(i-5,i),v63=rms(i-63,i))
            for mode,l in [("base",j),("delay",j+1)]:
                for h in main:
                    end=l+h
                    if end>=len(px):continue
                    stop=px.index[end];mature=stop+pd.Timedelta(days=3)
                    if mature>=pd.Timestamp("2026-12-16"):continue
                    rows.append(dict(**common,h=h,mode=mode,origin=px.index[l],end=stop,mature=mature,
                           y=series[end]-series[l],rms=rms(l,end),more=sum((other>px.index[l])&(other<=stop))
                             if stop<=other.max() else np.nan))
    a=pd.DataFrame(rows)
    assert (a[a.h>=5].rms>0).all() and a.drop(columns="more").notna().all().all()
    out(a,".local/event1225.csv")
    log=[]
    for k,g in a[a["mode"]=="base"].groupby(["bank","window","kind","h"]):
        info=dict(zip(["bank","window","kind","h"],k))
        g=g[g.side!=0]
        if len(g)<3:continue
        log.append(dict(**info,n=len(g),rate_to_fx=g.stance.rank().corr(g.fx.rank()),rate_to_gap=g.stance.rank().corr(g.gap.rank()),
             rate_to_after=g.stance.rank().corr(g.y.rank()),aligned=(g.y*g.side>0).mean(),near=g.near.sum(),
             subsequent=sum(g.more>0),complete=g.more.count()))
    out(pd.DataFrame(log),"r1225/windows.csv")
    print(len(a))
if __name__=="__main__":run()
