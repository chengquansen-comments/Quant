"""TWO-RELEASE 1.0. Events observed at two distinct dates, reference intervals kept out of features."""
from jobs1037 import pd,np,markets,main,Path,json,out,sha256
from books1034 import read,root
def events():
    m=pd.read_csv("r1060/primary.csv",parse_dates=["day","actual"])
    prior=pd.read_csv("r1054/timing.csv").query("asset=='ipt'")[["period","lag1","lag3","prior"]]
    x=m.merge(prior,on="period",validate="one_to_one")
    name="ipt_first_second_third.xlsx"
    check=json.loads(Path("r485/inputs.json").read_text())["ipt"]
    assert sha256((root/name).read_bytes()).hexdigest()==check["first_sha"]
    t=read(name,"DATA",skiprows=4)
    first=t.set_index(t.Date.str.replace(":","-")).First
    x["rate"]=first.loc[x.period].values
    x["diff"]=100*np.expm1(x.y*12/100)-x.rate
    assert x["diff"].notna().all() and x["diff"].abs().max()<.000051 and len(x)==659
    assert (x.day<x.actual).all() and (x.actual.dt.to_period("M").astype(str)==x.origin).all()
    for k in ["S","C"]:
        x[k+"shift"]=x[k+"x"]-x[k]
        x[k+"error"]=x.y-x[k+"x"]
    out(x[["period","day","actual","gap","rate","diff","Sshift","Cshift","Serror","Cerror"]],"r1061/audit.csv")
    return x
def run():
    a=events()
    ip=pd.read_csv("g17dates1060.csv").actual.dropna().str.split("|",regex=False).explode()
    ip=pd.DatetimeIndex(pd.to_datetime(ip)).sort_values()
    payroll=pd.DatetimeIndex(pd.read_csv("r1034/calendar.csv",parse_dates=["day"]).day.dropna()).sort_values()
    labels=[];timeline=[]
    for asset,x in markets():
        t=x.index
        times=(t+pd.Timedelta(hours=23)).tz_localize("America/New_York").tz_convert("UTC")
        p=x.values;diff=np.diff(p)
        for r in a.itertuples():
            if r.day<t[0] or r.actual>=t[-1]:continue
            f=t.searchsorted(r.day,side="right")
            l=t.searchsorted(r.actual,side="left")-1
            g=t.searchsorted(r.actual,side="right")
            assert t[f]>r.day and t[l]<r.actual<t[g]
            timeline.append(dict(asset=asset,period=r.period,payroll=r.day,output=r.actual,start=t[f],pre=t[l],post=t[g],
                days=l-f,bridge=p[l]-p[f] if l>f else np.nan,arrival=p[g]-p[l]))
            for event,i,date,following in [("payroll",f,r.day,payroll),("output",g,r.actual,ip)]:
                after=following.searchsorted(date,side="right")
                next_day=following[after] if after<len(following) else None
                for regime,lag in [("slow",93),("fast",1)]:
                    k=t.searchsorted(date-pd.Timedelta(days=lag),side="right")-1
                    if k<252:continue
                    assert t[k]<date<t[i]
                    state=dict(event=event,asset=asset,period=r.period,regime=regime,control=times[k],
                       Sshift=r.Sshift,Cshift=r.Cshift,Serror=r.Serror if event=="output" else None,
                       Cerror=r.Cerror if event=="output" else None,lag1=r.lag1,lag3=r.lag3,prior=r.prior)
                    for h in [21,63,252]:
                        state[f"rp{h}"]=p[k]-p[k-h]
                        state[f"rv{h}"]=np.log(np.sqrt(np.mean(diff[k-h:k]**2)))
                    for mode,j in [("base",i),("delay",i+1)]:
                        for h in ([0]+main if event=="payroll" else main):
                            stop=j+h if h else l
                            if stop>=len(t) or stop<=j:continue
                            mature=times[stop].normalize()+pd.Timedelta(days=94)
                            if mature>=pd.Timestamp("2026-12-15",tz="UTC"):continue
                            labels.append(dict(**state,h=h,mode=mode,origin=times[j],end=times[stop],mature=mature,
                                       y=p[stop]-p[j],includes_output=int(t[stop]>=r.actual) if event=="payroll" else None,
                                       next_same=int(t[stop]>=next_day) if next_day is not None else None))
    d=pd.DataFrame(labels)
    assert d[d.event=="payroll"].Serror.isna().all() and d[d.event=="output"].Serror.notna().all()
    out(pd.DataFrame(timeline),"r1061/windows.csv")
    out(d,".local/bridge1062.csv")
    z=d[(d.regime=="slow")&(d["mode"]=="base")]
    out(z.groupby(["event","asset","h"]).agg(n=("period","size"),first=("origin","min"),last=("origin","max"),
                        output=("includes_output","sum"),same=("next_same","sum"),known=("next_same","count")).reset_index(),"r1062/overlap.csv")
    print(len(d))
if __name__=="__main__":run()
