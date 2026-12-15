"""LONG-RELEASE 1.0. Diagnostic projection of date-stamped information, never a trading backtest."""
from predict956 import pd,np,out,fit,groups,Path
from effects959 import indices,variables,key
import gzip
def run():
    a=pd.read_csv(".local/long978.csv")
    for f in ["origin","end","mature","start"]:a[f]=pd.to_datetime(a[f],utc=True,format="mixed")
    # Column slot 4 is the long volatility control in this experiment.
    a["reaction"]=a.risk63
    allrows=[]
    for k,g in a.groupby(groups,sort=False):
        no_risk=k[1]=="DGS2" and k[3]==5
        if no_risk:
            # Invoke the two-response code path (h < 5) and restore the actual end horizon.
            g=g.assign(h=1)
        for which in ["cumulative","segment"]:
            if which=="segment" and k[3]==1:continue
            result=fit(g if which=="cumulative" else g.assign(y=g.increment))
            assert result
            for r in (result if which=="cumulative" else result[:2]):
                r["h"]=k[3];r["kind"]=which
                r["left"]=0 if which=="cumulative" else int(g.left.iloc[0])
                allrows.append(r)
    d=pd.concat(allrows,ignore_index=True)
    assert (d["last"]<d.origin).all() and (d.end<d.mature).all()
    q=key+["kind"]
    later={k:v for k,v in d[d["mode"]=="delay"].groupby(q)}
    primary=d[d["mode"]=="base"]
    years=[];rows=[]
    pivot=pd.Timestamp("2016-10-01",tz="UTC")
    for k,g in primary.groupby(q):
        assert g.period.is_unique and g.origin.is_monotonic_increasing
        info=dict(zip(q,k),left=g.left.iloc[0])
        result=indices(g,later[k])
        rows.append({**info,**result})
        for label,part in [("earlier",g[g.end<pivot]),("recent",g[g.origin>=pivot])]:
            if not len(part):continue
            loss=part[variables].sub(part.truth,axis=0).pow(2).mean()
            years.append(dict(**info,era=label,n=len(part),S_gain=1-loss.Sx/loss.S,C_gain=1-loss.Cx/loss.C,**loss.to_dict()))
    scores=pd.DataFrame(rows)
    shortcuts=[f for f in q if f!="regime"]
    assert not scores.duplicated(q).any()
    scores["both"]=scores.groupby(shortcuts).pass_screen.transform("sum")==2
    for i,which in [(979,"cumulative"),(980,"segment")]:
        v=scores[scores.kind==which]
        out(v,f"r{i}/comparisons.csv")
        x=primary[(primary.kind==which)&(primary.regime=="slow")]
        path=Path(f"r{i}/origins.csv.gz")
        path.write_bytes(gzip.compress(x.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    out(pd.DataFrame(years),"r981/eras.csv")
    out(scores.groupby(["kind","regime","outcome"]).size().rename("n").reset_index(),"r981/inventory.csv")
    print(scores.groupby(["kind","regime","outcome"]).size())
    print(scores[scores.pass_screen][q+["n","S_gain","C_gain","both"]].to_string(index=False))
if __name__=="__main__":run()
