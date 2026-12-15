"""US-HOUSING 1.2. Recheck H from the locked primary model against growth forecasts."""
from validate431 import probabilities
from turn422 import pd,np,Path
from update import put
import subprocess
LOCK="98bcb48496a289db401ea8f27103f1a7574731a2"
def score(a,b):
    ref=(a[b]-a.y).abs()
    new=(a[b+"x"]-a.y).abs()
    diff=ref**2-new**2
    def gain(mask):return float(diff[mask].sum()/(ref[mask]**2).sum())
    years=a.origin.dt.year
    def omit(y,h):return gain((years>h)|(a.mature.dt.year<y))
    full=diff.rolling(4).sum().to_numpy()
    _,i,j=max((full[i]+full[j],i,j) for i in range(3,len(a)-4) for j in range(i+4,len(a)))
    keep=np.ones(len(a),dtype=bool)
    keep[i-3:i+1]=False
    keep[j-3:j+1]=False
    r=dict(skill=gain(a.y.notna()),mae_gain=float(1-new.sum()/ref.sum()),drop=gain(~a.index.isin(diff.nlargest(2).index)),
           blocks=gain(keep),block_end=list(map(str,a.origin.iloc[[i,j]])),ex=omit(2020,2021),
           worst=min(omit(y,y) for y in range(years.min(),a.mature.dt.year.max()+1)),
           pre=gain(years<2000),post=gain(years>=2000),winning_years=int((diff.groupby(years).sum()>0).sum()),
           years=years.nunique(),phases=[gain(a.origin.array.asi8%3==j) for j in range(3)])
    for h in [4,12]:
        p=probabilities(diff.to_numpy(),h)
        r["p"+str(h)]=p
        r["adj"+str(h)]=min(1,72*p)
    r["alternatives"]=bool(all(new.pow(p).sum()<a[k].sub(a.y).abs().pow(p).sum() for p in [1,2] for k in ["U","extra"]))
    r["pass"]=bool(r["skill"]>=.01 and r["mae_gain"]>0 and r["alternatives"] and r["winning_years"]*2>r["years"]
         and min([r[k] for k in ["pre","post","drop","blocks","worst","ex"]]+r["phases"])>0 and max(r["adj4"],r["adj12"])<=.05)
    return r
if __name__=="__main__":
    for name in ["freeze718.md","housing710.py","mortgage717.py","r715/scores.csv","r715/predictions.csv","validate431.py"]:
        assert subprocess.check_output(["git","show",LOCK+":./"+name]).replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
    a=pd.read_csv("r715/predictions.csv").query("id=='g'").reset_index(drop=True)
    a.to_csv(".local/r718.csv",index=False,lineterminator="\n")
    for k in ["origin","mature","last"]:a[k]=pd.PeriodIndex(a[k],freq="Q")
    assert a.origin.is_unique and (a["last"]<a.origin).all() and (a.mature==a.origin+3).all() and a.mature.max()<=pd.Period("2026Q3")
    tests={b:score(a,b) for b in "SC"}
    score_table=pd.read_csv("r715/scores.csv").set_index("id").loc["g"]
    for b in tests:
        assert abs(tests[b]["skill"]-score_table[b+"_gain"])<1e-9
    assert not all(t["pass"] for t in tests.values()) and len(a)>=100 and a.origin.dt.year.nunique()>=20
    Path("r718").mkdir(exist_ok=True)
    put("r718/results.json",dict(n=len(a),status="REJECTED",tests=tests))
