"""US-SPF-WIDTH v1.1. Full reconstruction of both axes, loss concentration and circular blocks."""
from dispersion449 import panel,test,Path,out,pd,np,put
from validate431 import probabilities
from turn422 import ridge
import subprocess
LOCK="0f6d2d120dfda8137977e96be248a03cffec20c5"
def check():
    for file in ["design444.md","freeze451.md","dispersion449.py","expect429.py","turn422.py","validate431.py",
        "r444/inputs.json","r426/inputs.json","r414/inputs.json"]:
        b=subprocess.check_output(["git","show",LOCK+":./"+file])
        assert b.replace(b"\r\n",b"\n")==Path(file).read_bytes().replace(b"\r\n",b"\n")
def forecasts(f,k):
    a=f.copy()
    a["y"]=np.log1p(abs(a[k+"first"].shift(-1)-a[k+"next"]))
    a["past"]=a.y.shift(2)
    a["past4"]=a.past.rolling(4).mean()
    c=["past","past4",k+"now",k+"next",k]
    w=[k+"width"]
    z=test(a,["past"],c,w)
    b=a.dropna(subset=c+w+["y"])
    others=[]
    for r in z.itertuples():
        tr=b[b.mature<r.origin]
        assert len(tr)==r.n_train and tr.mature.max()==r.last and r.mature<=pd.Period("2026Q3")
        others.append(ridge(tr[w].to_numpy(),tr.y.to_numpy(),a.loc[r.origin,w].to_numpy(float)))
    z["W"]=others
    z["A"]=a.past4.loc[z.origin].values
    return z.assign(axis=k)
def evaluate(z,k):
    loss=z[["U","S","C","Sx","Cx","W","A"]].sub(z.y,axis=0).abs()
    scores=dict(n=len(z),years=z.origin.dt.year.nunique(),mse=loss.pow(2).mean().to_dict(),mae=loss.mean().to_dict(),tests={})
    for b in ["S","C"]:
        u=loss[b]**2
        v=loss[b+"x"]**2
        delta=u-v
        def gain(mask):
            if not mask.any():return None
            return float(delta[mask].sum()/u[mask].sum())
        def ex(y1,y2):return gain((z.mature.dt.year<y1)|(z.origin.dt.year>y2))
        m=delta.rolling(4).sum().values
        _,i,j=max((m[i]+m[j],i,j) for i in range(3,len(z)-4) for j in range(i+4,len(z)))
        keep=np.ones(len(z),dtype=bool)
        keep[i-3:i+1]=False;keep[j-3:j+1]=False
        yr=delta.groupby(z.origin.dt.year).sum()
        top=delta.nlargest(2).index
        r=dict(skill=gain(z.y.notna()),abs_gain=float(1-loss[b+"x"].sum()/loss[b].sum()),
               positive_years=int(yr.gt(0).sum()),drop=gain(~z.index.isin(top)),peak=list(map(str,z.origin.loc[top])),
               peak_fraction=float(delta.loc[top].sum()/delta.sum()),blocks=gain(keep),block_end=list(map(str,z.origin.iloc[[i,j]])),
               early=gain(z.origin.dt.year<2000),recent=gain(z.origin.dt.year>=2000),ex_shock=ex(2020,2021),
               worst_year=min(ex(y,y) for y in range(z.origin.min().year,z.mature.max().year+1)))
        for L in [4,12]:
            p=probabilities(delta.to_numpy(),L)
            r["p"+str(L)]=p
            r["adjusted"+str(L)]=min(1,p*92)
        r["pass"]=bool(r["skill"]>=.01 and r["abs_gain"]>0 and
            all(scores[name][b+"x"]<scores[name]["U"] for name in ["mse","mae"]) and
            2*r["positive_years"]>scores["years"] and min(r[c] for c in ["blocks","drop","ex_shock","worst_year"])>0 and
            max(r["adjusted4"],r["adjusted12"])<=.05)
        scores["tests"][b]=r
    scores["status"]="BLOCKED" if len(z)<100 or scores["years"]<20 else (
             "HISTORICAL_LIMITED" if all(r["pass"] for r in scores["tests"].values()) else "REJECTED")
    return scores
if __name__=="__main__":
    check()
    f=panel()
    Path("r451").mkdir(exist_ok=True)
    groups={k:forecasts(f,k) for k in "gp"}
    a=pd.concat(groups.values(),ignore_index=True)
    a.to_csv(".local/r451.csv",index=False,lineterminator="\n")
    stats={k:evaluate(z,k) for k,z in groups.items()}
    put("r451/results.json",stats)
    for k,r in stats.items():print(k,r["status"],r["tests"]["C"],r["mse"])
