from signals21 import cboe,lock,pd,np,Path,write,prices,panel
from calendar28 import data,C,HAR,ridge
from clock51 import matrix
from validate30 import paired

def us_options():
    a=cboe()
    lock(a,"r21/input.json")
    v=pd.DataFrame(dict(common=np.log(a.VIX),industry=np.log(a.VXN/a.VIX),
        term=np.log(a.VIX9D/a.VIX3M),observed=a.index.to_series().shift(2)))
    v.index+=pd.Timedelta(days=1)
    return v
def own(k):
    if k!="Z2ALTUSDT":
        return data(k)
    c=prices[k]
    r=np.log(c).diff().abs()
    f=panel(k,r)[0]
    return f.assign(today=r,mean7=r.rolling(7).mean(),mean30=r.rolling(30).mean(),y=r.shift(-1),
        end=c.index.to_series().shift(-1),weekend=(c.index.to_series().shift(-1).dt.dayofweek>=5).astype(float)).dropna()
def estimate(k,v):
    f=own(k)
    stop="2025-09-05" if k=="Z2ALTUSDT" else "2024"
    f=f[f.end<stop]
    a=v.reindex(f.index,method="ffill",tolerance=pd.Timedelta(days=3))
    lag=(a.index-a.observed).dt.days
    assert lag.dropna().min()>=3
    coverage=dict(asset=k,n=len(f),valid=a.observed.count(),age_min=lag.min(),age_max=lag.max(),age_median=lag.median(),
        weekend=int((a.observed.notna()&f.weekend.eq(1)).sum()))
    f=f.join(a).dropna()
    days=pd.get_dummies(f.end.dt.dayofweek,prefix="d",dtype=float)
    f=f.join(days)
    parts=[]
    for q,g in f.groupby(f.index.to_period("Q")):
        tr=f[f.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["end","y","weekend"]].copy()
        z["last_train_end"]=tr.end.max()
        for b,c in [("C",C),("HAR",HAR)]:
            for label,cols in [("",[]),("market",["common"]),("term",["common","term"]),("sector",["common","industry"])]:
                z[b+label]=ridge(tr,g,c+days.columns.tolist()+cols)
        parts.append(z)
    return pd.concat(parts),coverage
def measure(k,z):
    a=z.drop(columns=["end","y","last_train_end","weekend"]).sub(z.y,axis=0).pow(2)
    years=a.groupby(a.index.year).sum()
    parts=a.groupby(z.weekend).sum()
    out=dict(id=k,asset=k,n=len(a),**a.mean().to_dict())
    enough=len(years)>=3 and len(a)>=500
    good=True
    for b in ["C","HAR"]:
        raw=b+"market"
        x=b+"sector"
        def gain(g):
            return 1-g[x]/g[raw]
        yearly=gain(years)
        group=gain(parts)
        omit=gain(years.rsub(a.sum(),axis=1)).min()
        p=paired(a[raw],a[x])
        skill=gain(a.sum())
        good=good and skill>=.01 and min(out[b],out[b+"term"])>out[x] and (yearly>0).mean()>.5 and group.min()>=-.01 and min(omit,p["omit2"])>0
        out.update({b+"_gain":skill,b+"_min_year":omit,b+"_omit2":p["omit2"],b+"_weekday":group[0.],b+"_weekend":group[1.],
                    **{b+str(i):v for i,v in yearly.items()}})
    out.update(skill=out["C_gain"],pass_screen=bool(good and enough),outcome="BLOCKED" if not enough else ("EXPLORATORY" if good else "REJECTED"))
    return out
if __name__=="__main__":
    for folder in ["r171","r172"]:
        Path(folder).mkdir(exist_ok=True)
    matrix()
    v=us_options()
    support=[]
    rows=[]
    for k in ("BTCUSDT","ETHUSDT","Z2ALTUSDT"):
        z,r=estimate(k,v)
        z.to_csv(".local/r172-"+k+".csv",lineterminator="\n")
        support.append(r)
        rows.append(measure(k,z))
    s,b=pd.DataFrame(support),pd.DataFrame(rows)
    write(s,"r171/coverage.csv")
    write(b,"r172/scores.csv")
    print(s.to_string(index=False))
    print(b[["asset","n","C_gain","HAR_gain","C_min_year","C_omit2","outcome"]].to_string(index=False))
