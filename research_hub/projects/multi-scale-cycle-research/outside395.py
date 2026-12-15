from extend393 import extract,pd,np,Path,write,hashlib
from barrier388 import sample,erfc
from morning101 import inputs,fit,B
from opening29 import touch
from screen import panel,prices
from update import read,put
limit=pd.Timestamp("2026-10-21")
def assemble():
    d,_,_=extract()
    old=sample()
    data=pd.DataFrame(index=d.index)
    hashes={}
    for k,tag in [("VXSMH","sector"),("VXN","tech")]:
        p=Path(".local/"+k+".csv")
        hashes[k]=hashlib.sha256(p.read_bytes()).hexdigest()
        a=pd.read_csv(p,parse_dates=[0],index_col=0).iloc[:,-1]
        assert a.index.is_unique
        data[tag]=.03*a.reindex(d.index).shift(2)
    if Path("r394/inputs.json").exists():assert hashes==read("r394/inputs.json")
    else:put("r394/inputs.json",hashes)
    data["realized"]=np.log(d.close).diff().rolling(21).std()*np.sqrt(252)
    data["future"]=data.realized.shift(-21)
    data["end21"]=d.index.to_series().shift(-21)
    data["end5"]=d.index.to_series().shift(-5)
    data["next"]=d.index.to_series().shift(-1)
    t=touch(d,.05)
    data["y"]=t["first"].gt(0).astype(float)
    hit=d.index.to_series().iloc[:-5].copy()
    hit[:]=d.index[np.arange(len(hit))+t["first"].values]
    data["hit"]=hit.where(t["first"]>0)
    for k in ["realized","sector","tech","y"]:
        assert abs(data.loc[old.anchor,k].values-old[k].values).max()<1e-12
    m=old.dropna(subset=["future"])
    assert len(m)==254 and abs(data.loc[m.anchor,"future"].values-m.future.values).max()<1e-12
    g=inputs().dropna(subset=B+["risk","end_risk","g","range_day","activity","x"])
    tr=g[g.end_risk<"2026-10-01"]
    prices["new_inverse"]=1/d.close
    f=panel("new_inverse",d.close)[0]
    for k,cols in [("Down",["down"]),("B",B)]:
        j=data.index[data.next.ge("2026-10-01")]
        data.loc[j,k]=fit(tr[cols].values,tr.risk.values,f.loc[j,cols].values)
        q=old.loc["2026-10":]
        assert np.max(abs(data.loc[q.anchor,k].values-q[k].values))<1e-12
        data.loc[old.anchor,k]=old[k].values
    return data
def scale(d):
    rows=[]
    recent=d[d.end21>limit]
    assert recent[["realized","sector","tech","future"]].notna().all(axis=None)
    for name,g in [("extension",recent),("old_anchors",recent[recent.index<="2026-10-14"]),
                   ("later_anchors",recent[recent.index>"2026-10-14"]),("new_path",recent[recent.index>=limit])]:
        for k in ["sector","tech","realized"]:
            err=np.log(g[k]/g.future)
            ref=np.log(g.realized/g.future)
            rows.append(dict(scope=name,input=k,n=len(g),first=g.index.min().date(),last=g.index.max().date(),
                disjoint=len(g.iloc[::21]),mse=err.pow(2).mean(),gain=1-err.pow(2).sum()/ref.pow(2).sum(),
                mae=err.abs().mean(),mae_gain=1-err.abs().sum()/ref.abs().sum(),median_ratio=np.exp(err.median())))
    return pd.DataFrame(rows)
def risk(d):
    rows=[]
    z=d[d.end5>limit].copy()
    assert z[["sector","tech","realized","Down","B"]].notna().all(axis=None)
    distance=np.log((1.15-.05*7/365)/1.00036)
    for k in ["sector","tech","realized"]:
        z[k+"_p"]=(distance/z[k]/np.sqrt(10/252)).map(erfc)
    for name,g in [("extension",z),("cross",z[z.index<limit]),("new_path",z[z.index>=limit])]:
        days=g.hit.dropna().unique()
        ids=d.index.get_indexer(sorted(days))
        groups=int((np.diff(ids,prepend=-10)>5).sum())
        for m in ["Down","B"]:
            base=(g[m]-g.y)**2
            for k in ["sector","tech","realized"]:
                x=.5*(g[m]+g[k+"_p"])
                e=(x-g.y)**2
                best=(base-e).groupby(g.hit).sum().nlargest(2).index
                keep=~g.hit.isin(best)
                rows.append(dict(scope=name,n=len(g),first=g.index.min().date(),last=g.index.max().date(),
                    disjoint=len(g.iloc[::5]),events=g.y.sum(),dates=len(ids),episodes=groups,
                    model=m,add=k,rate=g.y.mean(),prior=g[m].mean(),pred=x.mean(),base=base.mean(),Brier=e.mean(),
                    gain=1-e.sum()/base.sum(),omit2=1-e[keep].sum()/base[keep].sum()))
    write(z.groupby("hit").size().rename("origins").reset_index(),"r395/touches.csv")
    return pd.DataFrame(rows)
if __name__=="__main__":
    for n in (394,395):Path(f"r{n}").mkdir(exist_ok=True)
    d=assemble()
    a=scale(d)
    b=risk(d)
    write(a,"r394/scales.csv")
    write(b,"r395/risk.csv")
    print(a[a.input=="sector"].round(5).to_string(index=False))
    print(b[b.scope=="extension"].round(5).to_string(index=False))
