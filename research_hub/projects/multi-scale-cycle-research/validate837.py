"""US-RETAIL-FUEL 1.1 simultaneous verification on the fixed first-rate panel."""
from turn422 import Path,pd,np
from validate431 import probabilities
from update import put
import subprocess
discovery="58440f62dfb651db94ad58efd248dc505349abed"
freeze="c5b240708ee0c237c86dda049ade0d58e17b54bc"
def test(z,x,b):
    old=(z.y-z[b]).abs()
    new=(z.y-z[x]).abs()
    d=old**2-new**2
    def gain(m):return float(d[m].sum()/old[m].pow(2).sum())
    def exc(y,h=0):return gain((z.origin.dt.year>y+h)|(z.mature.dt.year<y))
    years=d.groupby(z.origin.dt.year).sum()
    a=d.rolling(12).sum().to_numpy()
    idx=[j for j in range(11,len(z)) if z.origin.iloc[j]-11==z.origin.iloc[j-11]]
    _,i,j=max((a[i]+a[j],i,j) for i in idx for j in idx if j>=i+12)
    keep=np.ones(len(z),dtype=bool)
    keep[i-11:i+1]=False;keep[j-11:j+1]=False
    r=dict(skill=gain(d.notna()),mae_gain=float(1-new.sum()/old.sum()),wins=int((years>0).sum()),years=len(years),
           drop=gain(~d.index.isin(d.nlargest(2).index)),blocks=gain(keep),ending=[str(z.origin.iloc[i]),str(z.origin.iloc[j])],
           year=min(exc(y) for y in range(z.origin.dt.year.min(),z.mature.dt.year.max()+1)),ex=exc(2020,1),
           later=gain(z.origin>=pd.Period("2018-07")))
    for h in (6,12):
        p=probabilities(d.to_numpy(),h)
        r["p"+str(h)]=p;r["adj"+str(h)]=min(1,120*p)
    r["pass"]=bool(r["skill"]>=.01 and r["mae_gain"]>0 and r["wins"]*2>len(years)
       and min(r[k] for k in ["drop","blocks","year","ex","later"])>0 and max(r["adj6"],r["adj12"])<=.05)
    return r
def main():
    for ref,files in [(discovery,["confirm-fuel.md","design823.md","fuel824.py","fuel829.py","validate431.py"]),
                      (freeze,["r825/predictions.csv","r825/scores.csv","freeze837.md","r823/registry.csv"])]:
        for file in files:
            assert subprocess.check_output(["git","show",ref+":./"+file]).replace(b"\r\n",b"\n")==Path(file).read_bytes().replace(b"\r\n",b"\n")
    z=pd.read_csv("r825/predictions.csv")
    z.to_csv(".local/r837.csv",lineterminator="\n",index=False)
    for k in ["origin","mature","last"]:z[k]=pd.PeriodIndex(z[k],freq="M")
    assert z.origin.is_unique and (z.origin+1==z.mature).all() and (z["last"]<z.origin).all() and z.mature.max()<=pd.Period("2026-11")
    groups={"augmented":[],"solo":[]}
    tests={}
    for x,bases in [("Sx",["S","U","hold","zero","solo"]),("Cx",["C","U","hold","zero","solo"]),("solo",["S","C","U","hold","zero"])]:
        for b in bases:
            key=x+"-"+b
            v=tests[key]=test(z,x,b)
            groups["solo" if x=="solo" else "augmented"].append(key)
            print(key,*(round(v[k],6) for k in ["skill","mae_gain","p6","p12","blocks","wins"]),v["pass"])
    enough=len(z)>=120 and z.origin.dt.year.nunique()>=10
    result={}
    for name,items in groups.items():
        failed=[k for k in items if not tests[k]["pass"]]
        result[name]=dict(n=len(z),status="BLOCKED" if not enough else "REJECTED" if failed else "HISTORICAL_LIMITED",
           failed=failed,skill=tests["solo-C" if name=="solo" else "Cx-C"]["skill"])
    Path("r837").mkdir(exist_ok=True)
    put("r837/results.json",dict(n=len(z),tests=tests,groups=result))
if __name__=="__main__":main()
