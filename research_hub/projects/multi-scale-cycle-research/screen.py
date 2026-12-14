"""Daily downside event screens. All inputs and outputs are historical research."""
from pathlib import Path
import hashlib,json,sys
import numpy as np
import pandas as pd

def read(name):
    p=Path(".local",name+".csv")
    assert hashlib.sha256(p.read_bytes()).hexdigest()==json.loads(Path("snapshot.json").read_bytes())["inputs"][name]
    return pd.read_csv(p)

def ordered(s):
    assert s.index.is_monotonic_increasing and s.index.is_unique
    return s

bars=read("bars")
bars["day"]=pd.to_datetime(bars.day)
bars.loc[bars.quality!="PASS","close"]=np.nan
prices={k:ordered(g.set_index("day").close) for k,g in bars.groupby("symbol")}
for k in ["BTCUSDT","ETHUSDT"]:
    assert prices[k].index.equals(pd.date_range(prices[k].index.min(),prices[k].index.max()))
for k in ["SMH","QQQ","SPY","SOXS"]:
    assert prices[k].index.equals(prices["SOXX"].index)
obs=read("obs")
obs["dt"]=pd.to_datetime(obs.observation_time,unit="ms").dt.normalize()
day=pd.Timedelta(days=1)

def series(k):
    return obs[obs.series==k].copy()

def first_release(k,lag=1):
    g=series(k).drop_duplicates("dt").set_index("dt")
    g["known"]=pd.to_datetime(g.vintage_start)+lag*day
    assert (g.known>g.index).all()
    return g

def align(s,ix,days=7):
    return ordered(s.dropna()).reindex(ix,method="ffill",tolerance=days*day)

def rel(a,b,n=21):
    return np.log(prices[a]/prices[b]).diff(n)

def one():
    f=series("funding_rate").groupby("dt").value.agg(["sum","count"])
    f=f.reindex(prices["BTCUSDT"].index)
    rate=f["sum"].where(f["count"]==3).rolling(7).sum()
    v=series("VIX").set_index("dt").value
    v.index+=day
    dg=first_release("DGS2")
    dg["delta"]=dg.value.diff(21)
    dg["known"]=dg.known.cummax()
    us=prices["SOXX"].index
    return {"fund7":("BTCUSDT",rate),"ethbtc":("ETHUSDT",rel("ETHUSDT","BTCUSDT")),
            "vix":("SOXX",np.log(align(v,us))),"relative":("SOXX",rel("SOXX","QQQ")),
            "dgs2":("SOXX",align(dg.drop_duplicates("known",keep="last").set_index("known").delta,us))}

def panel(asset,x):
    c=prices[asset]
    h,cut=(7,.07) if asset.endswith("USDT") else (5,.05)
    r=np.log(c).diff()
    low=c.rolling(h).min().shift(-h)
    y=(low/c<=1-cut).astype(float).where(low.notna() & c.notna())
    df=pd.DataFrame(dict(t=np.log(c).diff(21),dd=np.log(c/c.rolling(63).max()),v=r.rolling(21).std(),
        down=r.clip(upper=0).pow(2).rolling(30).mean().pow(.5),
        ew=r.pow(2).ewm(alpha=.06,adjust=False,min_periods=30).mean().pow(.5),
        x=ordered(x),y=y,end=c.index.to_series().shift(-h)),index=c.index)
    return df,h

def fit(a,y,b):
    if a.shape[1]==0:
        return np.repeat(y.mean(),len(b))
    mu=a.mean(0)
    sd=np.maximum(a.std(0),1e-10)
    def design(z):
        return np.column_stack([np.ones(len(z)),np.clip((z-mu)/sd,-5,5)])
    m=design(a)
    w=np.zeros(m.shape[1])
    reg=10*np.eye(len(w))
    reg[0,0]=0
    sigmoid=lambda u:1/(1+np.exp(-np.clip(u,-35,35)))
    for _ in range(60):
        p=sigmoid(m@w)
        step=np.linalg.solve((m.T*(p*(1-p)))@m+reg,m.T@(p-y)+reg@w)
        w-=step
        if abs(step).max()<1e-9:
            break
    else:
        raise ArithmeticError("did not converge")
    return sigmoid(design(b)@w)

def walk(df,start="2016",stop="2024",minimum=500):
    raw=df[df.end<pd.Timestamp(stop)].dropna()
    out=[]
    for period,test in raw[raw.index>=pd.Timestamp(start)].groupby(lambda d:d.to_period("Q")):
        train=raw[raw.end<period.start_time]
        if len(train)<minimum or train.y.nunique()<2:
            continue
        assert train.end.max()<test.index.min()
        z=test[["y","end"]].copy()
        z["last_train_end"]=train.end.max()
        z["n_train"]=len(train)
        for name,cols in {"U":[],"T":["t"],"TD":["t","dd"],"TDV":["t","dd","v"],
                          "Down":["down"],"EWMA":["ew"],"B":["t","dd","v","down","ew"],
                          "X":["t","dd","v","down","ew","x"]}.items():
            z[name]=fit(train[cols].to_numpy(),train.y.to_numpy(),test[cols].to_numpy())
        out.append(z)
    return pd.concat(out) if out else pd.DataFrame()

def metrics(z):
    losses=z[["U","T","TD","TDV","Down","EWMA","B","X"]].sub(z.y,axis=0)**2
    score=losses.mean()
    annual=losses.groupby(z.index.year).mean()
    byyear=1-annual.X/annual.B
    omit=[1-g.X.mean()/g.B.mean() for yr in byyear.index if len(g:=losses[z.index.year!=yr])]
    skill=1-score.X/score.B
    good=bool(skill>=.01 and len(byyear)>=3 and (byyear>0).mean()>.5 and min(omit)>0 and score.X<score.TDV)
    separated=0
    limit=pd.Timestamp.min
    for dt,end in z.end.items():
        if dt>=limit:
            separated+=1
            limit=end
    return dict(n=len(z),events=int(z.y.sum()),separated=separated,first=str(z.index.min().date()),
        last=str(z.index.max().date()),skill=skill,min_leave_year_out=min(omit,default=None),
        pass_screen=good,**score.to_dict()),byyear

def run(factors,folder,start="2016",stop="2024",minimum=500):
    dst=Path(folder)
    dst.mkdir(exist_ok=True)
    rows,years=[],[]
    for key,(symbol,x) in factors.items():
        df,h=panel(symbol,x)
        z=walk(df,start,stop,minimum)
        if z.empty:
            print(key,"insufficient")
            continue
        z.to_csv(".local/"+folder+"-"+key+".csv",lineterminator="\n")
        summary,yr=metrics(z)
        rows.append(dict(id=key,asset=symbol,h=h,**summary))
        years.append(yr.rename(key))
    for name,data in [("scores",pd.DataFrame(rows)),("annual",pd.DataFrame(years).rename_axis("id").reset_index())]:
        print(data.to_string(index=False))
        data.to_csv(dst/(name+".csv"),index=False,float_format="%.10g",lineterminator="\n")

if __name__=="__main__":
    run(one(),"r01")
