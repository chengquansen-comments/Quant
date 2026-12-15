"""Reconstruct PCPIX annual-direction probabilities. No later vintage at forecast time."""
from yoy490 import table,trials,Path,np,pd,put
from validate431 import probabilities
import json,subprocess
LOCK="113199d80dda92da8310ce2ff8a83e3f62e26ec3"
def forecast():
    a,meta=table("pcpix")
    assert meta==json.loads(Path("r485/inputs.json").read_bytes())["pcpix"]
    z=trials(a,487).rename(columns={"trend":"T"})
    g=a.dropna()
    out=[]
    for row in z.itertuples():
        tr=g[g.mature<row.origin]
        assert len(tr)==row.n_train and tr.mature.max()==row.last and row.last<row.origin
        score=tr.change-tr["last"]+a.at[row.origin,"last"]
        out.append(((score>1e-10).sum()+.5)/(len(score)+1))
    z["J"]=out
    return z[["origin","mature","last","n_train","y","U","S","C","H","J","T"]]
def compare(z,b):
    base=(z[b]-z.y)**2
    delta=base-(z.H-z.y)**2
    def gain(mask):return float(delta[mask].sum()/base[mask].sum())
    def ex(y,t):return gain((z.mature.dt.year<y)|(z.origin.dt.year>t))
    m=delta.rolling(12).sum().values
    _,i,j=max((m[i]+m[j],i,j) for i in range(11,len(z)-12) for j in range(i+12,len(z)))
    keep=np.ones(len(z),dtype=bool)
    keep[i-11:i+1]=False;keep[j-11:j+1]=False
    yr=delta.groupby(z.origin.dt.year).sum()
    r=dict(skill=gain(z.y.notna()),positive_years=int((yr>0).sum()),
        phases=[gain(z.origin.array.asi8%3==l) for l in range(3)],blocks=gain(keep),block_end=[str(z.origin[i]),str(z.origin[j])],
        drop=gain(~z.index.isin(delta.nlargest(2).index)),ex2020=ex(2020,2021),
        worst_year=min(ex(y,y) for y in range(z.origin.dt.year.min(),z.mature.dt.year.max()+1)))
    for h in [6,12]:
        p=probabilities(delta.values,h)
        r[f"p{h}"]=p;r[f"adj{h}"]=min(1,p*72)
    r["pass"]=bool(r["skill"]>=.01 and r["positive_years"]*2>len(yr) and
        min(r["phases"]+[r["blocks"],r["drop"],r["worst_year"],r["ex2020"]])>0 and max(r["adj6"],r["adj12"])<=.05)
    return r
if __name__=="__main__":
    for name in ["freeze491.md","design485.md","yoy490.py","r485/inputs.json","validate431.py"]:
        assert subprocess.check_output(["git","show",LOCK+":./"+name]).replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
    z=forecast()
    brier=z[["U","T","S","C","J","H"]].sub(z.y,axis=0).pow(2).mean().to_dict()
    tests={k:compare(z,k) for k in ["S","C","J"]}
    counts=np.bincount(z.origin.array.asi8%3).tolist()
    enough=len(z)>=120 and min(counts)>=30 and min(z.y.sum(),len(z)-z.y.sum())>=30 and z.origin.dt.year.nunique()>=10
    ok=all(r["pass"] for r in tests.values()) and brier["H"]<min(brier["U"],brier["T"])
    status="BLOCKED" if not enough else "HISTORICAL_LIMITED" if ok else "REJECTED"
    z.to_csv(".local/r491.csv",index=False,lineterminator="\n")
    Path("r491").mkdir(exist_ok=True)
    put("r491/results.json",dict(n=len(z),positive=int(z.y.sum()),phases=counts,brier=brier,tests=tests,status=status))
    print(status,brier)
    for k,v in tests.items():print(k,v["skill"],v["blocks"],v["adj6"],v["adj12"])
