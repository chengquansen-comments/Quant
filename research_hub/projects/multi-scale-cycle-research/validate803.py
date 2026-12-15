"""CN-PRICE-RELEASE 1.1. Replication statistics with a hard insufficient-sample gate."""
from validate431 import probabilities
from turn422 import pd,np,Path
from update import put
import subprocess
commit="18ff813c9e4635fdc660136ddb9a4d771467dc03"
def test(z,b):
    baseline=abs(z.y-z[b])
    extended=abs(z.y-z[b+"x"])
    delta=baseline**2-extended**2
    def gain(mask):return float(delta[mask].sum()/(baseline[mask]**2).sum())
    t=pd.PeriodIndex(z.month,freq="M")
    j=max((i for i in range(2,len(t)) if t[i]==t[i-2]+2),key=lambda i:delta.iloc[i-2:i+1].sum())
    origin=pd.DatetimeIndex(z.origin)
    mature=pd.DatetimeIndex(z.mature)
    years=[gain((mature.year<y)|(origin.year>y)) for y in range(origin.year.min(),mature.year.max()+1)]
    r=dict(skill=gain(z.y.notna()),mae_gain=float(1-extended.sum()/baseline.sum()),
         drop=gain(~z.index.isin(delta.nlargest(2).index)),block=gain(~z.index.isin(range(j-2,j+1))),
         year=min(years),end=str(t[j]))
    for h in [3,6]:
        p=probabilities(delta.to_numpy(),h)
        r["p"+str(h)]=p
        r["adj"+str(h)]=min(1.,8*p)
    return r
if __name__=="__main__":
    for f in ["freeze803.md","r790/clock.csv","r791/facts.csv","now802.py","r799/predictions.csv","r800/sensitivity.csv"]:
        assert subprocess.check_output(["git","show",commit+":./"+f]).replace(b"\r\n",b"\n")==Path(f).read_bytes().replace(b"\r\n",b"\n")
    z=pd.read_csv("r799/predictions.csv").query("k=='PPI'").reset_index(drop=True)
    assert (z["last"]<z.origin).all() and (z.origin<z.mature).all() and len(z)<60
    z.to_csv(".local/r803.csv",index=False,lineterminator="\n")
    results={b:test(z,b) for b in "SC"}
    reference=pd.read_csv("r800/sensitivity.csv").query("k=='PPI' and power==2").set_index("base")
    for b in "SC":
        for k in ["drop","block","year","skill"]:assert abs(reference.loc[b,"gain" if k=="skill" else k]-results[b][k])<1e-9
    Path("r803").mkdir(exist_ok=True)
    put("r803/results.json",dict(n=len(z),status="BLOCKED",tests=results))
