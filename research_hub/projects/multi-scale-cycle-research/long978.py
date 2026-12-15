"""LONG-RELEASE 1.0. Point-in-time announcement clock, retrospective market history."""
from get976 import industry,sha256,zipfile,io,url
from get498 import p
from windows953 import pd,np,out,main,xc
from release950 import utc
from pathlib import Path
import json
def clock():
    r=[]
    a=pd.read_csv("r289/clock.csv").query("Unscheduled==0")
    b=pd.read_csv("r690/actions.csv").query("unscheduled==0").set_index("date")
    assert set(b.index)<=set(a.Date) and b.index.is_unique
    for e in a.itertuples():
        r.append(["FOMC",e.Date,e.Date,utc(e.date_time),b.delta.get(e.Date,0)*100,0])
    m=pd.read_csv("r776/first.csv")
    assert m.query("release.str.len()!=10",engine="python").t.tolist()==["2010-01"]
    for e in m[m.release.str.len()==10].itertuples():
        assert e.status=="OK" and e.release.startswith(e.t)
        for k,v,w in [("MBOS",e.NOC,e.NOold),("PAID",e.PPC,e.PPold)]:
            r.append([k,e.t,e.release,utc(pd.Timestamp(e.release)+pd.Timedelta(days=1)),v,round(v-w,4)])
    x=pd.DataFrame(r,columns=["event","period","date","ready","v1","v2"])
    x["side"]=np.sign(x.v1).astype(int)
    assert not x.isna().any().any() and not x.duplicated(["event","period"]).any()
    out(x,"r976/clock.csv")
    out(x.groupby(["event","side"]).size().rename("count").reset_index(),"r976/support.csv")
    return x
def load(path,header):
    with zipfile.ZipFile(path) as z:
        raw=z.read(z.namelist()[0]).replace(b"\r",b"")
    data=raw[raw.index(header):].split(b"\n\n",1)[0]
    f=pd.read_csv(io.BytesIO(data),index_col=0)
    f.index=pd.to_datetime(f.index.astype(str),format="%Y%m%d")
    return f.loc["1992":"2026-10"].copy()
def prices():
    inputs=json.loads(Path("r498/inputs.json").read_text())
    inputs[industry.name]="40f34cf571d1f6ae4aed9474ef4445adfdd06a34f6bd826b5830853d50d68353"
    for f in [p,industry,Path(".local/DGS10186.csv"),Path(".local/DGS2186.csv")]:
        assert sha256(f.read_bytes()).hexdigest()==inputs[f.name]
    f=load(p,b",Mkt-RF")
    g=load(industry,b",Agric,")[["Chips","Banks","Oil"]]
    ny=xc.get_calendar("XNYS",start="1992-01-01",end="2026-11-01").schedule
    assert f.index.equals(g.index)
    assert f.index.equals(ny.index),(f.index.difference(ny.index),ny.index.difference(f.index))
    g["Market"]=f["Mkt-RF"]+f.RF
    assert g.min().min()>-99 and g.notna().all().all()
    values=np.log1p(g/100)*100
    for k in ["Chips","Banks","Oil"]:values[k+"_rel"]=values[k]-values.Market
    rates=pd.concat([pd.read_csv(f".local/DGS{key}186.csv",index_col=0,parse_dates=True) for key in [2,10]],axis=1,sort=True)
    rates=rates.loc["1992":"2026-10"].dropna()
    assert rates.index.is_monotonic_increasing and rates.index.is_unique
    inputs.update(industry_url=url,equity_days=len(g),yield_days=len(rates),last_equity=str(g.index[-1]),last_yield=str(rates.index[-1]))
    Path("r977").mkdir(exist_ok=True)
    Path("r977/inputs.json").write_text(json.dumps(inputs,indent=2)+"\n")
    days=rates.index.tz_localize("America/New_York")+pd.Timedelta(hours=23)
    return [(values.cumsum(),pd.DatetimeIndex(ny.close),False),(-100*rates,days.tz_convert("UTC"),True)]
def run():
    a=clock()
    rows=[];log=[]
    for values,times,bond in prices():
        dates=values.index
        data=values.to_numpy()
        for e in a.itertuples():
            date=pd.Timestamp(e.date)
            i=dates.searchsorted(date,side="right") if bond else times.searchsorted(e.ready,side="right")
            if i>=len(dates):continue
            assert times[i]>e.ready
            for regime,lag in [("slow",93),("fast",1)]:
                k=dates.searchsorted(date-pd.Timedelta(days=lag),side="right")-1
                assert 63<=k<i and times[k]<e.ready
                feat={}
                for h in [5,21,63]:
                    feat["prior"+str(h)]=data[k]-data[k-h]
                    feat["risk"+str(h)]=np.sqrt((np.diff(data[k-h:k+1],axis=0)**2).mean(axis=0))
                assert min(feat["risk21"])>0
                for mode,j in [("base",i),("delay",i+1)]:
                    if j>=len(dates):continue
                    log.append(dict(event=e.event,period=e.period,regime=regime,mode=mode,market="rates" if bond else "stocks",
                              ready=e.ready,control=times[k],origin=times[j]))
                    for left,h in zip([0]+main,main):
                        stop=j+h
                        if stop>=len(data):break
                        mature=times[stop].normalize()+pd.Timedelta(days=94)
                        if mature>=pd.Timestamp("2026-12-15",tz="UTC"):break
                        change=data[stop]-data[j];inc=data[stop]-data[j+left]
                        risk=np.sqrt((np.diff(data[j:stop+1],axis=0)**2).mean(axis=0))
                        for u,name in enumerate(values.columns):
                            rows.append(dict(event=e.event,asset=name,period=e.period,regime=regime,mode=mode,origin=times[j],
                                      side=e.side,v1=e.v1,v2=e.v2,h=h,left=left,start=times[j+left],end=times[stop],
                                      mature=mature,y=round(change[u],10),increment=round(inc[u],10),
                                      rms=risk[u],**{n:v[u] for n,v in feat.items()}))
    d=pd.DataFrame(rows)
    zero=d[(d.h>=5)&(d.rms==0)]
    print(zero.groupby(["event","asset","h"]).size())
    out(zero[["event","asset","period","mode","h","regime"]],"r978/zero.csv")
    out(pd.DataFrame(log),"r977/start.csv")
    out(d.groupby(["event","asset","regime","mode","h"]).size().rename("count").reset_index(),"r978/support.csv")
    out(d,".local/long978.csv")
    print(len(d),a.groupby(["event","side"]).size())
if __name__=="__main__":run()
