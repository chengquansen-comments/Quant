"""US-ENERGY 1.1. Post-screen independent falsification, not a new validation period."""
from validate431 import probabilities
from turn422 import pd,np,Path
from update import put,read
import subprocess
LOCK="ee4221e73d8bb146311ecc5ac9f831dc62b5c38f"
def score(a,b):
    base=(a[b]-a.y).abs()
    ext=(a[b+"x"]-a.y).abs()
    delta=base**2-ext**2
    def gain(v):return float(delta[v].sum()/(base[v]**2).sum())
    def omit(start,end):return gain((a.origin.dt.year>end)|(a.mature.dt.year<start))
    t=delta.rolling(12).sum().to_numpy()
    _,i,j=max((t[i]+t[j],i,j) for i in range(11,len(t)-12) for j in range(i+12,len(t)))
    keep=np.ones(len(t),dtype=bool)
    keep[i-11:i+1]=False;keep[j-11:j+1]=False
    yr=delta.groupby(a.origin.dt.year).sum()
    r=dict(skill=gain(a.y.notna()),mae_gain=float(1-ext.sum()/base.sum()),years=len(yr),
         winning_years=int((yr>0).sum()),omit_year=min(omit(y,y) for y in range(a.origin.dt.year.min(),a.mature.dt.year.max()+1)),
         ex2020=omit(2020,2021),drop=gain(~a.index.isin(delta.nlargest(2).index)),blocks=gain(keep),
         block_end=list(map(str,a.origin.iloc[[i,j]])),phases=[gain(a.origin.array.asi8%3==n) for n in range(3)])
    for L in [6,12]:
        p=probabilities(delta.values,L)
        r["p"+str(L)]=p;r["adj"+str(L)]=min(1,64*p)
    ok=all((ext**p).mean()<((a[k]-a.y).abs()**p).mean() for p in [1,2] for k in ["hold","U"])
    r["pass"]=bool(ok and r["skill"]>=.01 and r["mae_gain"]>0 and 2*r["winning_years"]>len(yr) and
        min([r["omit_year"],r["ex2020"],r["drop"],r["blocks"],*r["phases"]])>0 and max(r["adj6"],r["adj12"])<=.05)
    return r
if __name__=="__main__":
    for name in ["freeze670.md","energy669.py","r667/scores.csv","validate431.py"]:
        assert subprocess.check_output(["git","show",LOCK+":./"+name]).replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
    a=pd.read_csv(".local/energy667.csv").query("series=='Oil'").reset_index(drop=True)
    a.to_csv(".local/r670.csv",index=False,lineterminator="\n")
    for k in ["origin","mature","last"]:a[k]=pd.PeriodIndex(a[k],freq="M")
    assert (a["last"]<a.origin).all() and (a.mature==a.origin+5).all() and a.mature.max()<=pd.Period("2026-11")
    tests={b:score(a,b) for b in "SC"}
    val=pd.read_csv("r667/scores.csv").set_index("id").loc["Oil"]
    for b,t in tests.items():
        assert abs(t["skill"]-val[b+"_gain"])<1e-9
        assert abs(t["blocks"]-val["blocks_"+b])<1e-9
    assert not all(t["pass"] for t in tests.values())
    Path("r670").mkdir(exist_ok=True)
    put("r670/results.json",dict(n=len(a),status="REJECTED",tests=tests))
    print(tests)
