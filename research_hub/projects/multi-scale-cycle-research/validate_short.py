from confirm import bootstrap,subprocess,rms
from direct import *
for file in ["direct.py","freeze08.md","soxs.sha256","soxs.py"]:
    assert subprocess.check_output(["git","show","e6983c865b29cd8956885299773ced239f858aad:./"+file]).replace(b"\r\n",b"\n")==Path(file).read_bytes().replace(b"\r\n",b"\n")

def score():
    y,f=direct()
    a=pd.read_csv(".local/soxs.csv",index_col=0,parse_dates=[0])
    df,_=panel("inverse",f["excursion"])
    df["y"]=y
    z=walk(df,"2023","2027")
    assert z.index.equals(a.loc["2023":].index[:-5])
    summary,yr=metrics(z)
    summary.update(bootstrap(((z.y-z.B)**2-(z.y-z.X)**2).to_numpy()))
    summary.update(annual={str(k):float(v) for k,v in yr.items()},
                   bonferroni=min(1,3*summary["p"]),event_rate=z.y.mean(),mean_p=z.X.mean(),
                   last_input=str(a.index.max().date()),last_reading=f["excursion"].iloc[-1])
    for k,s in {"B5":rms("SOXS"),"short":np.log(a.high/a.close).rolling(16).mean(),
                "long":np.log(a.high/a.close).rolling(26).mean()}.items():
        q=walk(df.assign(x=s),"2023","2027")
        assert z.index.equals(q.index) and np.allclose(q.B,z.B)
        z[k]=q.X
        mse=((q.X-z.y)**2).mean()
        summary[k]=mse if k=="B5" else 1-mse/summary["B"]
    for r in [0,.10]:
        cost=(a.close.shift()*a.index.to_series().diff().dt.days*r/365).fillna(0).cumsum()
        high=(a.high*1.00036+cost).rolling(5).max().shift(-5)
        alt=(high-cost>=a.close*1.15).astype(float).where(high.notna())
        q=walk(df.assign(y=alt),"2023","2027")
        assert z.index.equals(q.index)
        summary["borrow"+str(int(r*100))]=metrics(q)[0]["skill"]
    z["stress"]=False
    for period,g in z.groupby(z.index.to_period("Q")):
        tr=df[df.end<period.start_time].dropna()
        z.loc[g.index,"stress"]=df.loc[g.index,"v"]>tr.v.quantile(.75)
    for k,g in [("stress",z[z.stress]),("normal",z[~z.stress])]:
        summary[k]=1-((g.y-g.X)**2).sum()/((g.y-g.B)**2).sum()
        summary[k+"_n"]=len(g)
    z.to_csv(".local/r08-SOXS.csv",lineterminator="\n")
    checks={"economic":summary["skill"]>=.01,"comparators":all(summary["X"]<summary[k] for k in ["U","T","TD","TDV","EWMA","Down","B5"]),
        "years":sum(yr>0)>=3 and summary["min_leave_year_out"]>0,"stat":summary["bonferroni"]<=.05,
        "neighbors":min(summary["short"],summary["long"])>0,"regimes":min(summary["stress"],summary["normal"])>=-.01,
        "borrow":min(summary["borrow0"],summary["borrow10"])>0}
    summary["failed"]=[k for k,v in checks.items() if not v]
    summary["status"]="BLOCKED" if summary["separated"]<100 or summary["events"]<30 else ("REJECTED" if summary["failed"] else "CONFIRMED_HISTORICAL_ONLY")
    return summary

if __name__=="__main__":
    report=json.dumps(score(),indent=2,allow_nan=False)
    print(report)
    Path("r08").mkdir(exist_ok=True)
    Path("r08/results.json").write_text(report+"\n")
