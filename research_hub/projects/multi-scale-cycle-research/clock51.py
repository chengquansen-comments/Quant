from validate30 import C,HAR,paired,Path,json,pd,np,write,ridge
from screen import panel,prices,hashlib
def matrix():
    path=Path(".local/basket.csv")
    assert hashlib.sha256(path.read_bytes()).hexdigest()==json.loads(Path("basket.json").read_bytes())["panel_sha"]
    a=pd.read_csv(path,index_col=0,parse_dates=[0])
    assert a.index.equals(pd.date_range("2021-09-01","2026-12-04"))
    prices.update(BTC20USDT=a.btc,Z2ALTUSDT=a.basket,RATIOUSDT=a.btc/a.basket)
def predict(k):
    c=prices[k]
    r=np.log(c).diff().abs()
    f,_=panel(k,r)
    f["today"]=r
    f["mean7"]=r.rolling(7).mean()
    f["mean30"]=r.rolling(30).mean()
    f["end"]=c.index.to_series().shift(-1)
    f["y"]=r.shift(-1)
    f=f.dropna()
    f["dow"]=f.end.dt.dayofweek
    f["weekend"]=f.dow.ge(5).astype(float)
    d=pd.get_dummies(f.dow,prefix="d",dtype=float)
    f=f.join(d)
    result=[]
    for q,g in f[f.end<="2025-09-04"].groupby(lambda t:t.to_period("Q")):
        tr=f[f.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["y","end"]].copy()
        z["U"]=tr.y.mean()
        z["type"]=g.dow.map(tr.groupby("dow").y.mean())
        for b,cols in [("C",C),("HAR",HAR)]:
            z[b]=ridge(tr,g,cols)
            z[b+"weekend"]=ridge(tr,g,cols+["weekend"])
            z[b+"full"]=ridge(tr,g,cols+d.columns.tolist())
        result.append(z)
    return pd.concat(result)
def score(z,k):
    a=z.drop(columns=["y","end"]).sub(z.y,axis=0).pow(2)
    y=a.groupby(a.index.year).sum()
    res=dict(id=k,asset=k,n=len(z),last_end=z.end.max().date(),**a.mean().to_dict())
    good=len(y)>=3
    for base in ("C","HAR"):
        x=base+"full"
        res[base+"_weekend_gain"]=1-res[base+"weekend"]/res[base]
        good=good and res[x]<min(res["U"],res["type"])
        for c in (base,base+"weekend"):
            p=paired(a[c],a[x])
            gain=1-res[x]/res[c]
            annual=1-y[x]/y[c]
            omit=(1-(a[x].sum()-y[x])/(a[c].sum()-y[c])).min()
            res.update({c+"_gain":gain,c+"_minyear":omit,c+"_omit2":p["omit2"]})
            res.update({c+str(yr):v for yr,v in annual.items()})
            good=good and gain>=.01 and min(omit,p["omit2"])>0 and (annual>0).mean()>.5
    res.update(skill=res["Cweekend_gain"],pass_screen=bool(good))
    return res
if __name__=="__main__":
    matrix()
    Path("r51").mkdir(exist_ok=True)
    rows=[]
    for k in ["BTC20USDT","Z2ALTUSDT","RATIOUSDT"]:
        z=predict(k)
        z.to_csv(".local/r51-"+k+".csv",lineterminator="\n")
        rows.append(score(z,k))
    a=pd.DataFrame(rows)
    write(a,"r51/scores.csv")
    print(a[["id","n","C_weekend_gain","C_gain","Cweekend_gain","Cweekend_minyear","HARweekend_gain","pass_screen"]].to_string(index=False))
