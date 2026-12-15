"""Reconcile pre-registered cases to immutable publication forecast outputs."""
from turn422 import pd,np,Path
from validate431 import probabilities
from update import put
from hashlib import sha256
import subprocess
lock="aaf0f94e0595b8dde3b63253c6235a6d6071de6c"
def check():
    for file in ["design949.md","freeze961.md","release950.py","windows953.py","predict956.py","effects959.py","r957/comparisons.csv"]:
        a=subprocess.check_output(["git","show",lock+":./"+file])
        assert a.replace(b"\r\n",b"\n")==Path(file).read_bytes().replace(b"\r\n",b"\n")
def bootstrap(f,asset):
    res={}
    for name,base in [("Sx","S"),("Sx","U"),("Sx","hold"),("Cx","C"),("Cx","U"),("Cx","hold")]:
        delta=(f.truth-f[base])**2-(f.truth-f[name])**2
        info={"skill":1-f.truth.sub(f[name]).pow(2).sum()/f.truth.sub(f[base]).pow(2).sum()}
        for h in [3,6]:
            p=probabilities(delta.values,h)
            info[f"p{h}"]=p
            info[f"adj{h}"]=min(47520*p,1.)
        res[asset+"-"+name+"-"+base]=info
    return res
if __name__=="__main__":
    check()
    data=pd.read_csv(".local/path956.csv").query("mode=='base'")
    test=data.query("(event=='US_CPI' and asset=='SOXX_SPY' and measure!='risk') or (event=='US_CPI' and asset=='GLD' and measure=='direction' and h==63) or (event=='MBOS' and asset=='HYG' and measure=='risk' and h==5)").copy()
    test.to_csv(".local/r961.csv",index=False,lineterminator="\n")
    summary=pd.read_csv("r957/comparisons.csv")
    tags=["event","asset","h","measure"]
    results=[];stats={}
    for (event,asset,h,measure),g in test.groupby(tags):
        row=summary.query("event==@event and asset==@asset and h==@h and measure==@measure").iloc[0]
        fields=tags+["n","independent","S","C","Sx","Cx","U","hold","S_gain","C_gain"]
        if measure=="direction":fields.append("Cx_accuracy")
        results.append(row[fields].to_dict())
        assert len(g)==row.n and g.separate.sum()==row.independent
        assert np.max(abs(g.truth-g.Cx))>=0 and abs((g.truth-g.Cx).pow(2).mean()-row.Cx)<1e-8
        if asset!="SOXX_SPY":stats.update(bootstrap(g,asset))
    assert len(results)==14 and len(stats)==12
    Path("r961").mkdir(exist_ok=True)
    put("r961/results.json",dict(n=len(test),status="REJECTED",summaries=results,tests=stats))
