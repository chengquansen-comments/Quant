"""Independent path & contribution checks, Python 3.10+, NumPy only."""
import csv
import io
import json
from datetime import date
from hashlib import sha256
from itertools import permutations
from pathlib import Path
from zipfile import ZipFile
import numpy as np

root=Path(__file__).resolve().parent
def read(file):
    with (root/file).open(encoding="utf-8-sig") as fp:
        return list(csv.DictReader(fp))

def near(x,y):
    np.testing.assert_allclose(x,y,atol=1e-10,rtol=1e-10)

def stats(d,nav):
    years=(date.fromisoformat(d[-1])-date.fromisoformat(d[0])).days/365.25
    assert np.isfinite(nav).all() and min(nav)>0
    rate=(nav[-1]/nav[0])**(1/years)-1
    dd=max(1-nav/np.maximum.accumulate(nav))
    return (rate,dd,rate/dd)

def main():
    manifest=json.loads((root/"manifest.json").read_bytes())
    for k,v in manifest["sha256"].items():
        assert sha256((root/k).read_bytes()).hexdigest()==v,k
    p=json.loads((root/"protocol.json").read_bytes())
    result=json.loads((root/"results.json").read_bytes())
    assert result["protocol_sha256"]==manifest["sha256"]["protocol.json"]
    assert result["artifacts_sha256"]["metrics.csv"]==manifest["sha256"]["metrics.csv"]
    assert result["audit_code"]==manifest["sha256"]["code/fh_k_inventory.py"]
    tape={}
    for q in read("reconciliation.csv"):
        tape.setdefault((q["book"],q["cost"],q["arm"]),[]).append(q)
    rows=read("metrics.csv")
    n=m=checked=0
    with ZipFile(root/"evidence.zip") as z:
        for key in z.namelist():
            assert result["artifacts_sha256"][key]==sha256(z.read(key)).hexdigest()
        for b,ids in p["variants"].items():
            for c in ["main","stress"]:
                data=result["results"]["tests"][b]["by_cost"][c]
                def load(suffix):
                    with np.load(io.BytesIO(z.read(b+"_"+c+suffix+".npz"))) as f:
                        return {k:f[k] for k in f.files}
                values=load("")
                dd=values["test_dates"]
                curves={}
                for row in rows:
                    if (b,c)!=(row["book"],row["cost"]):
                        continue
                    w,k,mode=(row[x] for x in ("window","arm","mode"))
                    idx=ids.index(row["version"])
                    assert row["version"]==f"FH-KI-{b}-{k}@1.0.0"
                    nav=values[w][:,idx,0] if mode=="normal" else values[mode+"_"+k]
                    near([*stats(values[w+"_dates"],nav),nav[-1]],[float(row[key]) for key in ("cagr","drawdown","calmar","ending")])
                    n+=1
                    if w!="test" or mode!="normal":
                        continue
                    curves[k]=nav
                    if (b,c,k) not in tape:
                        continue
                    led=tape[b,c,k]
                    assert [x["signal"] for x in led]==list(dd[:-1]) and [x["day"] for x in led]==list(dd[1:])
                    def col(s):
                        return np.asarray([float(x[s]) for x in led])
                    if b=="S117":
                        near(np.cumprod(1+col("price_pnl")-col("fee")-col("borrow")+col("fund")),nav[1:])
                        if k=="guard":
                            near(col("delta_action"),col("g")*col("L"))
                    else:
                        near(100000+np.cumsum(col("metal")+col("core")),nav[1:])
                    checked+=len(led)
                base=curves["parent"]
                for (i,j) in p["parameters"]["events"]:
                    sample=curves["guard"]/base
                    near(np.log(sample[j]/sample[i]),data["events"][dd[i]])
                for name,nav in load("_omit").items():
                    x=data["omissions"][name]
                    near([*stats(dd,nav),nav[-1]/base[-1]-1],[x[q] for q in ("cagr","drawdown","calmar","relative")])
                    m+=1
                if b=="S117":
                    def terminal(i):
                        return curves[{0:"parent",15:"up_only"}.get(i,f"mix{i:02}")][-1]
                    sums=np.zeros(4)
                    for order in permutations(range(4)):
                        i=0
                        for j in order:
                            nxt=i|(1<<j)
                            sums[j]+=np.log(terminal(nxt)/terminal(i))/24
                            i=nxt
                    near(sums,[data["shapley"][q] for q in "LACQ"])
                else:
                    near(curves["guard"],curves["clock"])
    labels=read("placebo.csv")
    groups=json.loads((root/"placebo.json").read_bytes())
    for key,summary in groups.items():
        w,c,kind=key.split("/")
        g=[x for x in labels if x["cost"]==c and x["subset"]==kind and (x["period"]=="early")==(w=="all")]
        assert all(x["signal"]<x["entry"]<x["exit"] for x in g)
        assert all(x["exit"]<=y["entry"] for x,y in zip(g,g[1:]))
        for var in ("up","down"):
            for flag in (0,1):
                ys=[float(x["gross"]) for x in g if (float(x[var])>=1)==flag]
                row=summary["by"][var+str(flag)]
                assert len(ys)==row["n"]
                if ys:
                    near([np.mean(ys),np.median(ys),sum(y>0 for y in ys)],[row["mean"],row["median"],row["positive"]])
    assert (n,m,checked)==(218,78,31200)
    print("PASS",n,"paths",m,"omissions",checked,"daily reconciliations",len(groups),"conditional panels")
if __name__=="__main__":
    main()
