"""Transfer annual and quarterly short-end spreads to the monthly price cohorts."""
from asset443 import sample,data,rolling,metrics,valid,out,pd
from curve475 import series,front
from monthly441 import axes
def main():
    f=series()
    f["p"]=f.infl-f.infl_old
    stocks=data()
    samples={k:sample(ts,f).join(f[front].shift(1)) for k,ts in stocks.items()}
    for i in [476,477]:
        target="gain" if i==476 else "vol"
        rows=[];pred=[];annual=[]
        for k,t in samples.items():
            s=["trend" if i==476 else "risk"]+axes
            c=["trend","risk","annual","longrisk","slope"]+axes
            z=rolling(t.assign(y=t[target]),s,c,front,36,False)
            assert len(z) and (z["last"]<z.origin).all()
            r=metrics(z)
            m=metrics(z,1)
            ok=valid(r) and valid(m)
            support=len(z)>=48 and r["years"]>=5
            rows.append(dict(id=k,asset=k,n=len(z),skill=r["C_gain"],pass_screen=bool(ok and support),
                outcome="BLOCKED" if not support else "EXPLORATORY" if ok else "REJECTED",**r,
                **{"mae_"+v:x for v,x in m.items() if v not in ["first","final","years"]}))
            pred.append(z.assign(asset=k))
            for y,g in z.groupby(z.origin.dt.year):
                losses=g[["S","C","U","Sx","Cx"]].sub(g.y,axis=0).pow(2)
                annual.append(dict(asset=k,year=y,n=len(g),**losses.mean().to_dict()))
        a=pd.DataFrame(rows)
        out(a,f"r{i}/scores.csv")
        out(pd.DataFrame(annual),f"r{i}/years.csv")
        out(pd.concat(pred,ignore_index=True),f".local/r{i}.csv")
        print(i,a[["id","n","S_gain","C_gain","C_trim","C_ex","outcome"]].round(3).to_string(index=False))
if __name__=="__main__":main()
