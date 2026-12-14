from screen import np,pd,panel,prices,Path,hashlib
from signals21 import write
HAR=["today","mean7","mean30"]
C=HAR+["t","dd","v","down","ew"]
def data(k):
    p=Path(".local/range.csv")
    assert hashlib.sha256(p.read_bytes()).hexdigest()==Path("range.sha256").read_text().strip()
    g=pd.read_csv(p,parse_dates=["day"])
    g=g[g.symbol==k].set_index("day").reindex(prices[k].index)
    assert g.high.dropna().gt(g.low.dropna()).all()
    r=np.log(np.log(g.high/g.low))
    f,_=panel(k,r)
    f["today"]=r
    f["mean7"]=r.rolling(7).mean()
    f["mean30"]=r.rolling(30).mean()
    f["ema"]=r.ewm(alpha=.06,adjust=False).mean()
    f["end"]=r.index.to_series().shift(-1)
    f["weekend"]=(f.end.dt.dayofweek>=5).astype(float)
    f["y"]=r.shift(-1)
    return f.dropna()
def ridge(tr,te,cols):
    a=tr[cols].values
    mu,sd=a.mean(0),a.std(0)
    def scale(m):
        return np.clip((m-mu)/sd,-5,5)
    z=scale(a)
    m=z.mean(0)
    beta=np.linalg.solve((z-m).T@(z-m)+10*np.eye(len(cols)),(z-m).T@(tr.y.values-tr.y.mean()))
    return tr.y.mean()+(scale(te[cols].values)-m)@beta
def predict(f,start,stop):
    parts=[]
    for q,g in f[(f.index>=start)&(f.end<stop)].groupby(lambda t:t.to_period("Q")):
        tr=f[f.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["y","end","weekend","today","mean7","ema"]].copy()
        z["U"]=tr.y.mean()
        for model,cols in [("HAR",HAR),("Hplus",HAR+["weekend"]),("C",C),("X",C+["weekend"])]:
            z[model]=ridge(tr,g,cols)
        parts.append(z)
    return pd.concat(parts)
def stats(z):
    a=z.drop(columns=["y","end","weekend"]).sub(z.y,axis=0).pow(2)
    result=dict(n=len(z),weekend_n=int(z.weekend.sum()),first=str(z.index[0].date()),last=str(z.index[-1].date()),**a.mean().to_dict())
    passed=min(result["weekend_n"],len(z)-result["weekend_n"])>=150
    for base,x in [("C","X"),("HAR","Hplus")]:
        def skill(b):
            return 1-b[x]/b[base]
        s=a.sum()
        y=a.groupby(a.index.year).sum()
        annual=skill(y)
        by_type=skill(a.groupby(z.weekend).sum())
        worst_year=skill(y.rsub(s,axis=1)).min()
        worst_block=skill(a.rolling("28D").sum().rsub(s,axis=1)).min()
        passed=passed and skill(s)>=.01 and len(y)>=3 and (annual>0).mean()>.5 and worst_year>0 and worst_block>0 and by_type.min()>=-.01
        result[base+"_skill"]=skill(s)
        result[base+"_min_year"]=worst_year
        result[base+"_min28"]=worst_block
        result[base+"_weekday"]=by_type[0.]
        result[base+"_weekend"]=by_type[1.]
        result.update({base+"_"+str(i):v for i,v in annual.items()})
    result["pass_screen"]=bool(passed and result["X"]<a.drop(columns=["X","Hplus"]).mean().min())
    return result
if __name__=="__main__":
    Path("r28").mkdir(exist_ok=True)
    rows=[]
    for k in ["BTCUSDT","ETHUSDT"]:
        z=predict(data(k),"2017","2024")
        z.to_csv(".local/r28-"+k+".csv",lineterminator="\n")
        res=stats(z)
        rows.append(dict(id=k,asset=k,skill=res["C_skill"],**res))
        print(k,{key:round(v,5) for key,v in res.items() if key.startswith(("C_","HAR_","pass"))})
    write(pd.DataFrame(rows),"r28/scores.csv")
