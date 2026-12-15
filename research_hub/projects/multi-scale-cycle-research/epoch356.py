from signals21 import pd,np,prices,Path,hashlib,json,write
from update import put,read
from screen import panel
def daily():
    refs={}
    for name in ["btc356.csv","difficulty356.json"]:
        p=Path(".local",name)
        refs[name]=hashlib.sha256(p.read_bytes()).hexdigest()
    path=Path("r356/inputs.json")
    if path.exists():assert read(path)==refs
    else:put(path,refs)
    a=pd.read_csv(".local/btc356.csv",index_col=0,parse_dates=[0])
    h=a.BlkCnt.dropna()
    assert h.index.equals(pd.date_range("2009-01-03",h.index[-1])) and h.ge(0).all() and h.mod(1).eq(0).all()
    x=pd.DataFrame(read(".local/difficulty356.json")["values"])
    x.index=pd.to_datetime(x.x,unit="s")
    assert x.index.is_unique and x.index.equals(x.index.normalize())
    return h.cumsum().astype("int64"),pd.to_datetime(a.AssetEODCompletionTime,unit="s"),x.y.where(x.y>0)
def era():
    h,known,diff=daily()
    ref=pd.DataFrame(index=h.index)
    ref["max_height"]=h
    ref["epoch"]=h//2016
    e=ref[ref.epoch.diff().eq(1)].copy()
    e["length"]=e.index.to_series().diff().dt.days
    e=e.loc[prices["BTCUSDT"].index.min():]
    for n in [-2,-1,0,1,2]:
        e[str(n)]=diff.reindex(e.index+pd.Timedelta(days=n)).values
    e["complete"]=e[["-2","-1","0","1","2"]].notna().all(axis=1)
    e["pre_same"]=(e["-1"]/e["-2"]-1).abs()<1e-8
    e["post_same"]=(e["1"]/e["2"]-1).abs()<1e-8
    e["shift_1"]=np.log(e["0"]/e["-1"]).abs().gt(1e-8)
    e["shift_2"]=np.log(e["1"]/e["0"]).abs().gt(1e-8)
    e["stable"]=e.complete&e.pre_same&e.post_same
    e["retarget"]=np.log(e["1"]/e["-1"]).where(e.stable)
    e["observed"]=known.cummax().reindex(e.index)
    e["decision"]=e.index+pd.Timedelta(days=7)
    e["timely"]=e.observed.lt(e.decision+pd.Timedelta(days=1))
    e["usable"]=e.timely&e.stable&e.retarget.abs().gt(1e-8)
    return e
def frames(e):
    a=e[e.usable].set_index("decision")
    prices["BTCETHUSDT"]=prices["BTCUSDT"]/prices["ETHUSDT"]
    for k in ["BTCUSDT","ETHUSDT","BTCETHUSDT"]:
        z=prices[k]
        f,_=panel(k,z)
        if k=="BTCETHUSDT":f["y"]=z.shift(-7).gt(z).astype(float).where(z.shift(-7).notna())
        v=f.drop(columns="x").join(a[["length","retarget"]],how="inner").dropna()
        yield k,v
if __name__=="__main__":
    for n in [356,357]:Path(f"r{n}").mkdir(exist_ok=True)
    e=era()
    write(e.drop(columns=["max_height","-2","-1","0","1","2","retarget"]).rename_axis("day").reset_index(),"r356/clock.csv")
    rows=[]
    for k,g in frames(e):
        for year,v in [("all",g),*g.groupby(g.index.year)]:
            for side,z in v.groupby(np.sign(v.retarget)):
                rows.append(dict(asset=k,year=year,side=side,n=len(z),events=int(z.y.sum()),days=z.length.mean(),
                    retarget_mean=z.retarget.mean(),price_trend=z.t.mean(),vol=z.v.mean()))
    a=pd.DataFrame(rows)
    write(a,"r357/support.csv")
    v=e[e.usable]
    print(len(e),e.iloc[:,7:].select_dtypes(bool).sum(),v.index.min(),v.index.max(),v.length.corr(v.retarget))
    print(a[a.year=="all"].to_string(index=False))
