from vintages362 import load,pd,np,write,Path,targets
from volume236 import separate
from screen import prices,panel
def data():
    raw,log=load()
    assert log.sha.tolist()==pd.read_csv("r360/inputs.csv").sha.tolist()
    out={}
    for k,time,p in targets():
        name={"2026-04-19":"old","2026-04-26":"new"}.get(time[:10])
        if name is None:continue
        a=raw[pd.Timestamp(time).tz_localize(None)].copy()
        t=pd.read_csv(p,index_col=0,parse_dates=[0])
        for key in ["TxCnt","volume_reported_spot_usd_1d","FeeTotNtv"]:
            if key in t:a[key]=t[key]
        a["turn"]=a.FlowInExNtv+a.FlowOutExNtv
        b=a.SplyExNtv.shift(7).where(a.SplyExNtv.shift(7)>0)
        for col in ["net","turn"]:
            a[col+"7"]=a[col].rolling(7).sum()/b
        out[name]=a.loc[:"2026-04-18"]
    return out
def features():
    out=data()
    a=pd.concat({k:v[["net7","turn7"]] for k,v in out.items()},axis=1)
    a.columns=["_".join(s) for s in a.columns]
    f=a.shift(freq="7D").dropna()
    return f.loc["2018-01-01":"2026-03-31"]
def merged(k,f):
    prices["BTCETHUSDT"]=prices["BTCUSDT"]/prices["ETHUSDT"]
    c=prices[k]
    t=panel(k,c)[0].drop(columns="x")
    if k=="BTCETHUSDT":t["y"]=c.shift(-7).gt(c).astype(float).where(c.shift(-7).notna())
    return t.join(f,how="inner").dropna()
def fields(out):
    a,b=out["old"],out["new"]
    rows=[]
    assert a.index.equals(b.index)
    for col in a.columns.intersection(b.columns):
        if col=="done":continue
        av,bv=a[col],b[col]
        gap=(bv-av).abs().dropna()
        rows.append(dict(field=col,old_start=av.first_valid_index().date(),new_start=bv.first_valid_index().date(),
            old_n=av.count(),new_n=bv.count(),common=len(gap),lost=(av.notna()&bv.isna()).sum(),
            changed=gap.gt(1e-8).sum(),opposite=(av*bv).lt(0).sum(),largest=gap.max(),worst=gap.idxmax().date() if gap.max()>0 else None))
    return pd.DataFrame(rows)
def examine(k,a):
    rows=[]
    for scope,x in [("all",a),("separated",separate(a))]:
        for year,g in [("all",x),*x.groupby(x.index.year)]:
            diff=(g.old_net7-g.new_net7).abs()
            h=g.drop(diff.nlargest(2).index)
            corr=lambda b,j:b[j].corr(b.y) if b.y.nunique()>1 else None
            rows.append(dict(asset=k,scope=scope,year=year,n=len(g),events=int(g.y.sum()),flips=(g.old_net7*g.new_net7<0).sum(),
                median_change_bp=diff.median()*1e4,old_corr=corr(g,"old_net7"),new_corr=corr(g,"new_net7"),
                old_drop=corr(h,"old_net7"),new_drop=corr(h,"new_net7")))
    return rows
if __name__=="__main__":
    for n in (363,364):Path(f"r{n}").mkdir(exist_ok=True)
    b=fields(data())
    write(b,"r363/fields.csv")
    print(b[["field","old_n","new_n","common","changed","opposite"]].to_string(index=False))
    f=features()
    rows=[]
    for k in ("BTCUSDT","ETHUSDT","BTCETHUSDT"):
        rows+=examine(k,merged(k,f))
    z=pd.DataFrame(rows)
    write(z,"r364/coincidence.csv")
    print(z[z.year.eq("all")].round(5).to_string(index=False))
