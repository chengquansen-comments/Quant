from signals21 import connect,lock,write,prices,panel
from calendar28 import data,C,HAR,ridge,pd,np,Path
def schedule():
    s=pd.read_csv("r34/tentative.csv",parse_dates=["scheduled","published"])
    assert len(s)==88 and s.scheduled.is_unique and s.scheduled.is_monotonic_increasing
    assert s.groupby(s.scheduled.dt.year).size().eq(8).all()
    assert (s.scheduled.dt.year>s.published.dt.year).all()
    assert s.scheduled.dt.dayofweek.isin([2,3]).all()
    print("minimum calendar notice",(s.scheduled-s.published).dt.days.min())
    return pd.DatetimeIndex(s.scheduled)
def matrix(k):
    if k!="SOXS":
        return data(k)
    d=connect("bars")
    a=d.sql("""select session,high,low,close from bars where market='us_equity' and source='alpaca'
     and symbol='SOXS' and adjustment='split' and interval='1d' and quality='PASS' order by session""").df().drop_duplicates()
    a["day"]=pd.to_datetime(a.pop("session"))
    a=a.set_index("day")
    assert a.index.equals(prices[k].index) and a.close.equals(prices[k]) and a.high.gt(a.low).all()
    lock(a,"r34/soxs.json")
    r=np.log(np.log(a.high/a.low))
    f,_=panel(k,r)
    f["today"]=r
    f["mean7"]=r.rolling(7).mean()
    f["mean30"]=r.rolling(30).mean()
    f["end"]=r.index.to_series().shift(-1)
    f["y"]=r.shift(-1)
    return f.dropna()
def predict(k,dates):
    f=matrix(k)
    days=pd.get_dummies(f.end.dt.dayofweek,prefix="d",dtype=float)
    f=f.join(days)
    f["scheduled"]=f.end.isin(dates).astype(float)
    assert f.end.is_monotonic_increasing
    parts=[]
    for q,g in f[f.end<"2024"].groupby(lambda t:t.to_period("Q")):
        tr=f[f.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["end","scheduled","y"]].copy()
        for base,cols in [("C",C),("HAR",HAR)]:
            features=cols+list(days.columns)
            z[base]=ridge(tr,g,features)
            z[base+"plus"]=ridge(tr,g,features+["scheduled"])
        parts.append(z)
    return pd.concat(parts)
def results(k,z):
    out=dict(id=k,asset=k,n=len(z),meetings=int(z.scheduled.sum()),first=str(z.index[0].date()),last=str(z.index[-1].date()))
    enough=out["meetings"]>=30 and len(set(z.index[z.scheduled>0].year))>=3
    passed=True
    a=z[["C","Cplus","HAR","HARplus"]].sub(z.y,axis=0).pow(2)
    out.update(a.mean().to_dict())
    yrs=a.groupby(a.index.year).sum()
    sub=z.scheduled>0
    for name in ("C","HAR"):
        x=name+"plus"
        def skill(b):
            return 1-b[x]/b[name]
        gain=(a[name]-a[x])[sub]
        r=dict(skill=skill(a.sum()),on=skill(a[sub].sum()),off=skill(a[~sub].sum()),
            min_year=skill(yrs.rsub(a.sum(),axis=1)).min(),omit2=skill(a.drop(gain.nlargest(2).index).sum()))
        passed=passed and r["skill"]>=.01 and r["on"]>0 and r["off"]>=-.01 and min(r["min_year"],r["omit2"])>0 and (skill(yrs)>0).mean()>.5
        out.update({name+"_"+key:v for key,v in r.items()})
        out.update({name+"_"+str(y):v for y,v in skill(yrs).items()})
    out.update(skill=out["C_skill"],pass_screen=bool(enough and passed),outcome="BLOCKED" if not enough else ("EXPLORATORY" if passed else "REJECTED"))
    return out
if __name__=="__main__":
    dates=schedule()
    Path("r35").mkdir(exist_ok=True)
    scores=[]
    support=[]
    for asset in ["SOXS","SOXX","BTCUSDT","ETHUSDT"]:
        z=predict(asset,dates)
        z.to_csv(".local/r35-"+asset+".csv",lineterminator="\n")
        for yr,g in z.groupby(z.index.year):
            event=g.end[g.scheduled>0]
            support.append(dict(asset=asset,year=yr,n=len(g),meetings=len(event),ordinary=len(g)-len(event),
                preceding=(event-pd.Timedelta(days=1)).isin(z.end).sum(),
                following=(event+pd.Timedelta(days=1)).isin(z.end).sum()))
        scores.append(results(asset,z))
    write(pd.DataFrame(support),"r34/support.csv")
    a=pd.DataFrame(scores)
    write(a,"r35/scores.csv")
    print(a[["asset","n","meetings","C_skill","C_on","C_off","C_min_year","C_omit2","HAR_skill","outcome"]].to_string(index=False))
