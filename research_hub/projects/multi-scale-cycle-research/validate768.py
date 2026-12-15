"""US-SPF-TURN-TIMING 1.1. Locked historical falsification."""
from turn422 import pd,np,Path
from validate431 import probabilities
from update import put
import subprocess
ref="1fe3f4bc524ff18e386eeb010fb4984dcb892b9b"
def score(x,b):
    loss=(x.y-x[b])**2
    d=loss-(x.y-x[b+"x"])**2
    def gain(mask):return float(d[mask].sum()/loss[mask].sum())
    h=d.rolling(6).sum().to_numpy()
    _,i,j=max((h[i]+h[j],i,j) for i in range(5,len(h)-6) for j in range(i+6,len(h)))
    keep=np.ones(len(h),dtype=bool)
    keep[i-5:i+1]=False;keep[j-5:j+1]=False
    r=dict(skill=gain(x.y.notna()),blocks=gain(keep),pre=gain(x.origin<"1999Q2"),post=gain(x.origin>="1999Q2"),
        block_end=x.origin.iloc[[i,j]].tolist(),wins=int((d.groupby(x.origin.str[:4]).sum()>0).sum()))
    for length in [6,12]:
        p=probabilities(d.values,length)
        r["p"+str(length)]=p
        r["adj"+str(length)]=min(1,8*p)
    return r
if __name__=="__main__":
    for f in ["freeze768.md","design762.md","timing764.py","timing767.py","r765/predictions.csv","r765/scores.csv"]:
        assert subprocess.check_output(["git","show",ref+":./"+f]).replace(b"\r\n",b"\n")==Path(f).read_bytes().replace(b"\r\n",b"\n")
    x=pd.read_csv("r765/predictions.csv").query("id=='g'").reset_index(drop=True)
    x.to_csv(".local/r768.csv",index=False,lineterminator="\n")
    assert (x["last"]<x.origin).all() and (pd.PeriodIndex(x.origin,freq="Q")+6==pd.PeriodIndex(x.mature,freq="Q")).all()
    tests={b:score(x,b) for b in ["S","C"]}
    old=pd.read_csv("r765/scores.csv").set_index("id").loc["g"]
    for k,t in tests.items():
        assert abs(t["skill"]-old[k+"_gain"])<1e-9 and abs(t["blocks"]-old[k+"blocks"])<1e-9
    assert old.outcome=="REJECTED" and tests["C"]["blocks"]<0 and tests["C"]["pre"]<0
    Path("r768").mkdir(exist_ok=True)
    put("r768/results.json",dict(n=len(x),status="REJECTED",tests=tests))
