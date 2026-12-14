from morning101 import B,inputs,fit,evaluate
from signals21 import pd,np,prices,cboe,lock,Path,write
import urllib.request

def inputs_option():
    p=Path(".local/SKEW.csv")
    if not p.exists():
        p.write_bytes(urllib.request.urlopen("https://cdn.cboe.com/api/global/us_indices/daily_prices/SKEW_History.csv",timeout=20).read())
    s=pd.read_csv(p,parse_dates=["DATE"],index_col="DATE").SKEW
    assert s.index.is_unique and s.index.is_monotonic_increasing
    v=cboe()
    lock(v,"r21/input.json")
    a=pd.DataFrame(dict(skew=s.reindex(v.index).shift(2),vix=np.log(v.VIX),vxn=np.log(v.VXN))).loc[:"2025-06-30"]
    lock(a,"r167/inputs.json")
    rows=[]
    for year,g in a.groupby(a.index.year):
        rows.append(dict(year=year,sessions=len(g),valid=g.dropna().shape[0],min_skew=g["skew"].min(),
            max_skew=g["skew"].max(),corr_vix=g["skew"].corr(g.vix)))
    write(pd.DataFrame(rows),"r167/coverage.csv")
    print("missing sources",list(s.reindex(v.index).loc[:"2025-06-30"].loc[lambda x:x.isna()].index))
    return a
def frames(a):
    from direct import direct,panel
    y,_=direct()
    h=panel("inverse",y)[0][B]
    h["y"]=y
    h["end"]=h.index.to_series().shift(-5)
    close=h.join(a,how="inner").dropna()
    # The same original loss line and option observation are used at both clocks.
    pre=inputs()[B+["g","risk","end_risk"]].rename(columns={"risk":"y","end_risk":"end"})
    pre=pre.join(a.shift(),how="inner").dropna()
    assert pre.y.eq(y.shift().reindex(pre.index)).all()
    return {"close":close,"premarket":pre}
def predict(f,k,start="2017",stop="2023"):
    a=f[f.end<stop]
    extra=["g"] if k=="premarket" else []
    s=["down","vix"]+extra
    c=B+["vix"]+extra
    out=[]
    for q,g in a[a.index>=start].groupby(lambda d:d.to_period("Q")):
        tr=a[a.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["y","end"]].copy()
        z["n_train"]=len(tr)
        z["last_label"]=tr.end.max()
        z["g"]=g.g if extra else 0.
        # evaluate() counts the first session of a path inclusively.
        if k=="close":
            z["end"]=z.end-pd.Timedelta(days=1)
        for model,cols in dict(U=[],Down=["down"],B=B,S=s,C=c,Sn=s+["vxn"],Cn=c+["vxn"],
                Splus=s+["skew"],Cplus=c+["skew"]).items():
            z[model]=fit(tr[cols].values,tr.y.values,g[cols].values)
        out.append(z)
    return pd.concat(out)
if __name__=="__main__":
    for n in ("r167","r168"):
        Path(n).mkdir(exist_ok=True)
    a=inputs_option()
    rows=[]
    for k,f in frames(a).items():
        z=predict(f,k)
        r=evaluate(z,"risk")
        if k=="close":
            z["end"]+=pd.Timedelta(days=1)
        z.to_csv(".local/r168-"+k+".csv",lineterminator="\n")
        r.update(id=k)
        rows.append(r)
    out=pd.DataFrame(rows).rename(columns={"Sn":"S_VXN","Cn":"C_VXN"})
    write(out,"r168/scores.csv")
    print(out[["id","n","separated_events","C_gain","S_gain","C_min_year","C_omit2","outcome"]].to_string(index=False))
