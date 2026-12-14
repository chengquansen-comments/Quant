from confirm import bootstrap
from screen import *
import gzip

def transfer(src):
    raw=gzip.decompress(Path(src).read_bytes())
    assert hashlib.sha256(raw).hexdigest()=="0f2e83b91ce6621d1b6ff97112bdbb5cad48be0ba756a113590ccd8622b61f89"
    a=json.loads(raw)["chart"]["result"][0]
    dates=pd.to_datetime(a["timestamp"],unit="s").normalize()
    prices0=a["indicators"]
    series={"split":prices0["quote"][0]["close"],"adjusted":prices0["adjclose"][0]["adjclose"]}
    def test(name):
        c=ordered(pd.Series(series[name],index=dates)).loc[:"2016-10-12"]
        assert c.index.min()==pd.Timestamp("2001-07-13") and (c>0).all()
        prices["legacy"]=c
        df,_=panel("legacy",c)
        df.x=df.down
        z=walk(df,start="2001",stop="2016-10-13")
        for k in [21,42]:
            q=df.copy()
            q.x=np.log(c).diff().clip(upper=0).pow(2).rolling(k).mean().pow(.5)
            z[str(k)]=walk(q,start="2001",stop="2016-10-13").X
        z.drop(columns="X").to_csv(".local/r10-"+name+".csv",lineterminator="\n")
        return z,c
    z,c=test("split")
    adj,_=test("adjusted")
    assert z.index.equals(adj.index) and z.index.min()==pd.Timestamp("2004-01-02") and z.n_train.iloc[0]==552
    def skill(g,k="Down"):
        return 1-((g.y-g[k])**2).sum()/((g.y-g.B)**2).sum()
    scores=z[["U","T","TD","TDV","EWMA","Down","B"]].sub(z.y,axis=0).pow(2).mean()
    report=scores.to_dict()
    report.update(bootstrap(((z.y-z.B)**2-(z.y-z.Down)**2).to_numpy()))
    yrs={str(k):float(skill(g)) for k,g in z.groupby(z.index.year)}
    report.update(n=len(z),events=int(z.y.sum()),separated=len(z.iloc[::5]),first=str(z.index.min().date()),last=str(z.index.max().date()),
        annual=yrs,skill=skill(z),min_leave_year_out=min(skill(z[z.index.year!=int(k)]) for k in yrs),
        crisis=skill(z[z.index.year==2008]),rest=skill(z[z.index.year!=2008]),adjusted=skill(adj),
        down21=skill(z,"21"),down42=skill(z,"42"),bonferroni=min(1,report["p"]*3),
        last_input=str(c.index.max().date()),last_reading=float(np.sqrt(np.mean(np.minimum(np.diff(np.log(c.iloc[-31:])),0)**2))))
    checks={"economic":report["skill"]>=.01,"comparators":scores.Down<scores.drop(["Down","B"]).min(),
            "years":report["min_leave_year_out"]>0 and sum(v>0 for v in yrs.values())>len(yrs)/2,
            "regimes":min(report["crisis"],report["rest"])>=-.01,"neighbors":min(report["down21"],report["down42"])>0,
            "adj":report["adjusted"]>0,"stat":report["bonferroni"]<=.05}
    report["failed"]=[k for k,v in checks.items() if not v]
    report["status"]="BLOCKED" if report["separated"]<300 or report["events"]<100 else ("REJECTED" if report["failed"] else "CONFIRMED_HISTORICAL_ONLY")
    return report

if __name__=="__main__":
    out=json.dumps(transfer(sys.argv[1]),indent=2,allow_nan=False)
    Path("r10").mkdir(exist_ok=True)
    Path("r10/results.json").write_text(out+"\n")
    print(out)


