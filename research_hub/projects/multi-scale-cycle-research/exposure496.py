"""Observed joint exposure of matched 12-month horizons; no prediction."""
from rates497 import curve,returns,np,pd,out,survey
from long436 import assets
def main():
    f=survey()
    v=returns(curve(),f.index)
    s=assets().market
    # t is the calendar month following the origin quarter; stock leg runs t+1..t+12.
    dates=f.index.asfreq("M")+13
    f["market"]=s.rolling(12).sum().reindex(dates).values*100
    for key in ["g","p"]:
        f[key+"err"]=f[key+"first"].shift(-1)-f[key+"next"]
    for n in [2,5,10]:f[str(n)]=v[n,"Y"]
    f=f[(f.index+5)<=pd.Period("2026Q3")].dropna(subset=["market","gerr","perr","2","5","10"])
    records=[]
    for name,a in [("all",f),("through1999",f[f.index.year<2000]),("since2000",f[f.index.year>=2000]),
                  ("no2020",f[((f.index+5).year<2020)|(f.index.year>2021)])]:
        X=a[["gnext","pnext","gerr","perr"]].to_numpy(copy=True)
        X-=X.mean(0)
        for key in ["market","2","5","10"]:
            y=a[key]-a[key].mean()
            beta=np.linalg.lstsq(X,y.to_numpy(),rcond=None)[0]
            records.append(dict(sample=name,key=key,n=len(y),first=a.index.min(),last=a.index.max(),
                corr_equity=a[key].corr(a.market),expected_g=beta[0],expected_p=beta[1],unexpected_g=beta[2],
                unexpected_p=beta[3],r2=1-np.sum((y-X@beta)**2)/np.sum(y**2)))
    out(pd.DataFrame(records),"r496/exposure.csv")
if __name__=="__main__":main()
