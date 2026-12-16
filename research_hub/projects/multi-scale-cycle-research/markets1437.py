"""CLAIMS-ASSET-HORIZONS 1.0. Dated labor ranks computed before the first price interval."""
from assets1399 import pd,np,markets,out,Path
from claims1422 import root
def pct(x):
    z=x.to_numpy()
    data=np.lib.stride_tricks.sliding_window_view(z,105)
    diff=data[:,:-1]-data[:,[-1]]
    return np.r_[np.full(104,np.nan),((diff<0).sum(axis=1)+.5*(diff==0).sum(axis=1))/104]
def releases():
    p=pd.read_csv("r1424/panel.csv",parse_dates=["day"])
    x=pd.read_csv("r1423/issues.csv",parse_dates=["day"])
    g=x.pivot(index="day",columns="axis",values="added").reset_index()
    v=p[p.same_day&p.valid&p.ICSA_age.le(14)&p.CCSA_age.le(21)].merge(g,on="day",validate="one_to_one")
    v=v[(v.ICSA>0)|(v.CCSA>0)].sort_values("day").copy()
    assert v.day.is_unique
    v["quarter"]=v.day.dt.to_period("Q")
    v["regular"]=v.ICSA.eq(1)&v.CCSA.eq(1)
    v["prior_day"]=v.day.shift()
    rows=[]
    for span in ["current","common"]:
        b=v[["day","quarter","prior_day","regular","ICSA_last","CCSA_last","end","ICSA","CCSA"]].copy()
        b["span"]=span
        for name,field in [("initial","ICSA_"+span+"_near"),("season","ICSA_"+span+"_quarter"),("continuing","CCSA_"+span+"_near")]:
            b[name+"_raw"]=v[field]
            b[name]=pct(v[field])
        b["previous"]=b.continuing.shift()
        rows.append(b)
    links=pd.concat(rows,ignore_index=True)
    out(links,"r1436/releases.csv")
    ready=links.dropna(subset=["previous","initial","season","continuing"])
    assert len(ready)==2*ready.day.nunique() and (ready.prior_day<ready.day).all()
    return pd.DatetimeIndex(sorted(ready.day.unique()))
def run():
    markets(releases(),"r1437/clocks.csv","r1437/coverage.csv",root/"assets.csv.gz")
if __name__=="__main__":run()
