from actions229 import Path,json,hashlib,pd,np,write
from update import read,put
from direct import direct,prices
from get236 import url
def inputs():
    f=Path("H:/Quant/data/local/soxs_template/decade_inputs/20261029T022049_846745Z/manifest.json")
    sha=lambda x:hashlib.sha256(x.read_bytes()).hexdigest()
    assert sha(f)==read("r229/inputs.json")["manifest"]
    d=prices["SOXX"].loc[:"2026-10-14"].index
    t=pd.DataFrame(index=d)
    logs=[]
    splits=[]
    keys=["SOXX","QQQ"]
    raw={k:[] for k in keys}
    for r in read(f)["requests"]:
        if r["kind"] not in ["alpaca_raw","alpaca_actions"]:continue
        p=f.parent/r["path"]
        assert sha(p)==r["sha256"]
        x=read(p)
        if "bars" in x:
            for k in keys:raw[k].extend(x["bars"].get(k,[]))
        else:
            for name,arr in x["corporate_actions"].items():
                if "split" in name:
                    splits.extend([pd.Timestamp(z["ex_date"]) for z in arr if z["symbol"] in keys and pd.Timestamp(z["ex_date"]) in d])
    assert splits==[pd.Timestamp("2024-03-07")]
    hashes={}
    for k in keys:
        c=pd.DataFrame(raw[k])
        c.index=pd.to_datetime(c.t,utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
        assert c.index.is_unique and c.loc[d].v.gt(0).all()
        p=Path(".local/"+k+"236.csv")
        hashes[k]=dict(sha=sha(p),url=url.format(k))
        v=pd.read_csv(p,parse_dates=["Trade Date"])
        assert v.Underlying.eq(k).all() and v.Exchange.isin(["CBOE","EDGX","BATS","C2"]).all()
        assert v["Trade Date"].isin(d).all() and v.Volume.ge(0).all()
        assert not v.duplicated(["Trade Date","Exchange"]).any()
        w=v.pivot(index="Trade Date",columns="Exchange",values="Volume").reindex(d)
        opt=w.sum(axis=1,min_count=1)
        opt=opt.where(opt>0)
        def change(x):
            return np.log(x.rolling(5).mean()/x.shift(5).rolling(60).mean())
        t[k+"_cash"]=change(c.loc[d].v)
        t[k]=change(opt)-t[k+"_cash"]
        for year,a in w.groupby(w.index.year):
            logs.append(dict(symbol=k,year=year,n=len(a),missing=opt[a.index].isna().sum(),
                mean_venues=a.gt(0).sum(axis=1).mean(),**(a.sum()/a.sum().sum()).to_dict()))
    cross=d.to_series().isin(splits).rolling(64,min_periods=1).sum().gt(0)
    t=t.mask(cross,axis=0).shift(2)
    if Path("r236/inputs.json").exists():assert hashes==read("r236/inputs.json")
    return t,hashes,logs
def separate(a):
    end=pd.Timestamp.min
    out=[]
    for dt,r in a.iterrows():
        if dt>=end:
            out.append(dt)
            end=r.end
    return a.loc[out]
if __name__=="__main__":
    t,h,logs=inputs()
    Path("r236").mkdir(exist_ok=True)
    put("r236/inputs.json",h)
    write(pd.DataFrame(logs),"r236/venues.csv")
    t["y"]=direct()[0]
    t["end"]=prices["SOXS"].index.to_series().shift(-5)
    z=t[t.end<pd.Timestamp("2023")].dropna()
    out=[]
    for key,a in [("all",z),("separated",separate(z))]:
        for yr,g in a.groupby(a.index.year):
            for side,s in g.groupby(np.sign(g.SOXX)):
                out.append(dict(sample=key,year=yr,sign=side,n=len(s),events=int(s.y.sum())))
    b=pd.DataFrame(out)
    write(b,"r236/support.csv")
    print(pd.DataFrame(logs).groupby("symbol").missing.sum(),b.groupby(["sample","sign"])[["n","events"]].sum())
