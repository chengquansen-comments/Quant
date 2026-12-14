from opening29 import bars,direct,write
from calendar28 import prices,panel,ridge,pd,np,Path
from validate30 import paired
def inputs():
    a=bars()
    direct()
    us=a.index
    f=panel("SOXS",a.close)[0][["t","dd","v","down","ew"]]
    for k in ["SOXS","SOXX","QQQ","SPY"]:
        f[k]=np.log(prices[k]).diff()
    f=f.shift()
    f["previous"]=us.to_series().shift()
    f["lag"]=(us.to_series()-f.previous).dt.days
    btc=np.log(prices["BTCUSDT"]).diff()
    btc.index+=pd.Timedelta(days=1)
    f["btc"]=btc.reindex(us)
    f["gap"]=np.log(a.open/a.close.shift())
    f["rise"]=np.log(a.high/a.open)
    f["peak"]=np.log(a.high/a.close.shift())
    f=f.dropna()
    assert np.allclose(f.gap+f.rise,f.peak,rtol=0,atol=1e-14)
    assert f.rise.min()>=0 and (f.previous<f.index).all()
    days=pd.get_dummies(f.index.to_series().dt.dayofweek,prefix="dow",dtype=float)
    return f.join(days),days.columns.tolist()
def run(f,days,target,start="2017",stop="2024"):
    f=f.assign(y=f[target])
    s=["SOXS","v"]+days
    c=s+["t","dd","down","ew","SOXX","QQQ","SPY"]
    parts=[]
    for q,g in f[(f.index>=start)&(f.index<stop)].groupby(lambda t:t.to_period("Q")):
        tr=f[f.index<q.start_time]
        if len(tr)<500:
            continue
        z=g[["y","lag"]].copy()
        z["U"]=tr.y.mean()
        z["zero"]=0
        for name,cols in [("S",s),("C",c)]:
            z[name]=ridge(tr,g,cols)
            z[name+"plus"]=ridge(tr,g,cols+["btc"])
        parts.append(z)
    return pd.concat(parts)
def score(z,target):
    a=z.drop(columns=["y","lag"]).sub(z.y,axis=0).pow(2)
    years=a.groupby(z.index.year).sum()
    row=dict(id=target,n=len(z),asset="SOXS",first=str(z.index[0].date()),last=str(z.index[-1].date()),**a.mean().to_dict())
    passed=len(years)>=3 and len(z)>=100
    for name in ["S","C"]:
        x=name+"plus"
        def skill(v):
            return 1-v[x]/v[name]
        test=paired(a[name],a[x])
        yr=skill(years)
        omit=skill(years.rsub(a.sum(),axis=1)).min()
        overall=skill(a.sum())
        split=skill(a.groupby(z.lag.gt(1)).sum())
        row.update({name+"_skill":overall,name+"_omit2":test["omit2"],name+"_min_year":omit,
            name+"_break":split[True],name+"_regular":split[False]})
        row.update({name+"_"+str(y):v for y,v in yr.items()})
        passed=passed and overall>=.01 and min(omit,test["omit2"])>0 and (yr>0).mean()>.5 and row[x]<min(row["U"],row["zero"])
    row.update(skill=row["C_skill"],pass_screen=bool(passed))
    return row
if __name__=="__main__":
    for folder in ("r37","r38"):
        Path(folder).mkdir(exist_ok=True)
    f,d=inputs()
    a=f[f.index<"2024"]
    out=a.groupby([a.index.year.rename("year"),a.lag.gt(1).rename("break")]).agg(n=("gap","size"),
        sd_gap=("gap","std"),sd_rise=("rise","std"),sd_peak=("peak","std"),max_gap=("gap","max"),max_rise=("rise","max"))
    write(out.reset_index(),"r37/coverage.csv")
    print(a.lag.value_counts(),a["gap"].abs().max(),a.rise.max())
    rows=[]
    for t in ["gap","rise","peak"]:
        z=run(f,d,t)
        z.to_csv(".local/r38-"+t+".csv",lineterminator="\n")
        rows.append(score(z,t))
    b=pd.DataFrame(rows)
    print(b[["id","n","C_skill","C_min_year","C_omit2","C_break","C_regular","S_skill","pass_screen"]].to_string(index=False))
    write(b,"r38/scores.csv")
