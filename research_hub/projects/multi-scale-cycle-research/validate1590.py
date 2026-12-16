"""ECB-ENERGY-RANK 1.1. Retain order within each target-year cluster, including partial years."""
from wedge1589 import pd,np,out,nonoverlap
from update import put
fields=["clock","period"]
times=["origin","mature","target","year","n_train"]
nums=["error","paired","aggregate"]
def run():
    u=pd.read_csv("r1586/paths.csv.gz",parse_dates=["origin","mature"]).query("axis=='RGDP' & h==2 & version=='paired'")
    targets=pd.read_csv("r1542/measurements.csv").query("axis=='RGDP' & h==2")
    u=u.merge(targets[["period","target"]],on="period",validate="many_to_one")
    out(u[fields+times+nums],"r1590/main.csv")
    rows=[];profile=[]
    for clock,g in u.groupby("clock"):
        for sample,a in [("full",g),("clean",g[~g.year.between(2020,2023)])]:
            v=a.sort_values("origin")
            sep=nonoverlap(v.assign(end=v.mature+pd.Timedelta(days=1)))
            for key in nums[1:]:
                x=v[key].round(9).rank().to_numpy()
                y=v.error.round(5).rank().to_numpy()
                x=x-x.mean();y=y-y.mean()
                denom=np.linalg.norm(x)*np.linalg.norm(y)
                assert v.year.is_monotonic_increasing
                shifts=[]
                for j,t in enumerate(sorted(v.year.unique())):
                    offset=(v.year<t).sum()
                    rho=np.roll(x,-offset)@y/denom
                    profile.append(dict(clock=clock,version=key,sample=sample,first=t,offset=offset,rho=rho))
                    shifts.append(rho)
                p=np.mean(np.array(shifts)>=shifts[0]-1e-12)
                rows.append(dict(clock=clock,version=key,sample=sample,n=len(x),rho=shifts[0],groups=len(shifts),
                         p=p,adjusted=min(1.,96*p),independent=sep.sum()))
    out(pd.DataFrame(rows),"r1590/tests.csv")
    out(pd.DataFrame(profile),"r1590/rotations.csv")
    print(pd.DataFrame(rows).round(5).to_string(index=False))
def match():
    checks={}
    for name,other,k,e,v in [("main","independent",fields,times,nums),("tests","independent_tests",["clock","version","sample"],["n","groups"],["rho","p"])]:
        def get(f):return pd.read_csv("r1590/"+f+".csv").set_index(k).sort_index()
        a=get(name);b=get(other)
        assert a.index.equals(b.index) and a.index.is_unique and a[e].eq(b[e]).all().all()
        gap=(a[v]-b[v]).abs().max()
        assert gap.max()<1.e-8,gap
        checks[name]=dict(n=len(a),maxdiff=gap.to_dict())
    put("r1590/pairs.json",checks)
    print(checks)
if __name__=="__main__":run();match()
