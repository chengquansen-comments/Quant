"""US-CPI-ASSETS: strictly matured five-close forecasts. Announcement outcomes never in inputs."""
from turn422 import rolling,metrics,valid,pd,np,out
def score(g,k,region,i):
    f=g.set_index("t")
    f=f[f.mature<=pd.Period("2026-11")].copy()
    f["y"]=f.forward if i==843 else f.forward_risk
    f["benchmark"]=0. if i==843 else f.risk
    f["innovation"]=f["update"] if i==843 else f["update"].abs()
    s=["past","risk"]
    c=s+["past20","C","hold"]
    z=rolling(f,s,c,["innovation"],36,False)
    if not len(z):return None
    assert (z["last"]<z.origin).all() and (z.origin+2==z.mature).all()
    z["other"]=f.benchmark.loc[z.origin].to_numpy()
    ok=True;stats={}
    for power in [2,1]:
        r=metrics(z,power)
        r["other"]=abs(z.y-z.other).pow(power).mean()
        ok &= valid(r) and max(r["Sx"],r["Cx"])<r["other"]
        if power==2:ok &= min(r["S_gain"],r["C_gain"])>=.01
        for b in ["S","C"]:
            loss=abs(z.y-z[b])**power
            delta=loss-abs(z.y-z[b+"x"])**power
            end=delta.rolling(3).sum().to_numpy()
            ix=[j for j in range(2,len(z)) if z.origin.iloc[j-2]+2==z.origin.iloc[j]]
            choices=[(end[i]+end[j],i,j) for i in ix for j in ix if i+3<=j]
            if choices:
                _,a,t=max(choices)
                keep=np.ones(len(z),dtype=bool);keep[a-2:a+1]=False;keep[t-2:t+1]=False
                r[b+"blocks"]=delta[keep].sum()/loss[keep].sum()
                ok &= r[b+"blocks"]>0
            else:ok=False
        if power==2:stats.update(r)
        else:stats.update({"mae_"+k:v for k,v in r.items() if k not in ["first","final","years"]})
    enough=len(z)>=60 and stats["years"]>=8
    return dict(id=k+"-"+region,asset=k,n=len(z),skill=stats["C_gain"],pass_screen=bool(ok and enough),
              outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED",**stats),z.assign(asset=k,regime=region)
def run():
    d=pd.read_csv("r840/markets.csv")
    for col in ("t","mature"):d[col]=pd.PeriodIndex(d[col],freq="M")
    a=d.dropna(subset=["past","past20","risk","forward","forward_risk"])
    result=[]
    for i in [843,844]:
        rows=[];forecasts=[]
        for (key,regime),g in a.groupby(["asset","region"]):
            p=score(g,key,regime,i)
            if p is not None:
                record,z=p
                rows.append(record);forecasts.append(z)
            n=len(z) if p is not None else 0
            result.append(dict(i=i,asset=key,phase=regime,windows=len(g),years=g.t.dt.year.nunique(),scored=n,
                    below_min_train=p is None,first=g.t.min(),last=g.t.max(),overlap=g.overlap.sum(),
                    without_session=g.release_close.isna().sum(),days=(pd.to_datetime(g.day)-pd.to_datetime(g.fifth_return_end,utc=True).dt.tz_localize(None).dt.normalize()).dt.days.min()))
        table=pd.DataFrame(rows)
        out(table,f"r{i}/scores.csv")
        out(pd.concat(forecasts,ignore_index=True),f"r{i}/predictions.csv")
        print(i,table[["id","n","years","S_gain","C_gain","outcome"]].round(4).to_string(index=False))
    out(pd.DataFrame(result),"r845/eligibility.csv")
if __name__=="__main__":run()
