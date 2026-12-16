"""EMPLOYMENT-NOWCAST 1.0. Verify temporal precedence relative to actual G.17."""
from jobs1059 import path,pd,np,out,Path
from validate981 import check
from update import put
def run():
    x=pd.read_csv("r1055/labels.csv").query("asset=='ipt' and h==-1")
    calendar=pd.read_csv("g17dates1060.csv",index_col=0)
    d=x.join(calendar,on="origin")
    d["gap"]=(pd.to_datetime(d.actual)-pd.to_datetime(d.day)).dt.days
    out(d[["origin","period","day","actual","gap"]],"r1060/lead.csv")
    assert len(d)==721 and d.gap.gt(0).sum()==720
    d=d[d.gap>0].copy()
    for k in ["origin","start","end","mature"]:d[k]=pd.PeriodIndex(d[k],freq="M")
    z=path(d,True,"all").rename(columns={"last":"last_mature"})
    z=z.merge(d[["origin","gap","actual","day","period"]],on="origin",validate="one_to_one")
    assert z.gap.gt(0).all()
    out(z,"r1060/primary.csv")
    years=z.origin.dt.year.to_numpy()
    end=z.last_mature.dt.year.to_numpy()
    maturity=z.mature.dt.year.to_numpy()
    assert (end<=years).all()
    tests=[];detail=[];success=True
    ok=len(z)>=60 and min(sum(z.side<0),sum(z.side>0))>=10 and len(np.unique(years))>=8
    for b in ["S","C"]:
        for power in [2,1]:
            costs=z[[b,b+"x","U","hold"]].sub(z.y,axis=0).abs().pow(power)
            avg=costs.mean()
            delta=(costs[b]-costs[b+"x"]).to_numpy()
            def gain(mask):
                return float(delta[mask].sum()/costs[b].to_numpy()[mask].sum())
            row=dict(b=b,power=power,gain=gain(np.ones(len(z),bool)),past=gain(maturity<1990),
                  middle=gain((years>=1990)&(maturity<2010)),recent=gain(years>=2010),
                  clean=gain((years>2021)|(maturity<2020)),drop=gain(~np.isin(np.arange(len(z)),np.argsort(-delta)[:2])),
                  year=min(gain((years>t)|(maturity<t)) for t in range(years.min(),maturity.max()+1)),
                  baseline=avg[b],updated=avg[b+"x"],history=avg.U,hold=avg.hold)
            success &= bool(min(row[t] for t in ["past","middle","recent","clean","drop","year","gain"])>0 and
                 (power==1 or row["gain"]>=.01) and avg[b+"x"]<min(avg.U,avg.hold))
            detail.append(row)
            if power==2:
                for other in [b,"U","hold"]:
                    diff=(costs[other]-costs[b+"x"]).to_numpy()
                    for L in [6,12]:
                        p=check(diff,L)
                        tests.append(dict(model=b+"x",control=other,L=L,p=p,adjusted=min(1.,p*864)))
    passed=success and all(x["adjusted"]<=.05 for x in tests)
    status="BLOCKED" if not ok else "CONFIRMED" if passed else "REJECTED"
    put("r1060/results.json",dict(status=status,n=len(z),first=str(z.origin.min()),end=str(z.origin.max()),
          details=detail,tests=tests,raw_success=success,draws=499999,family=864))
    print(status,len(z),success)
    print(pd.DataFrame(detail).round(4).to_string(index=False))
    print(pd.DataFrame(tests).round(6).to_string(index=False))
if __name__=="__main__":run()
