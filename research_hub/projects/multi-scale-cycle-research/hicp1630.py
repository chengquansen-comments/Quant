"""Eurostat first published HICP by measure, reference month and release type."""
from get1630 import root,pd,Path,hashlib,json,urls
from turn422 import out
from update import read,put
import numpy as np
names=["TOTAL","NRG","FOOD","FOOD_NP","FOOD_P","SERV","IGD_NNRG","TOT_X_NRG","TOT_X_NRG_FOOD","TOT_X_NRG_FOOD_NP"]
core="TOT_X_NRG_FOOD"
def extract(k):
    a=json.loads((root/k).read_bytes())
    dim=a["id"][2]
    assert a["id"]==["freq","unit",dim,"release","geo","time"]
    cats={r:a["dimension"][r]["category"] for r in a["id"]}
    assert list(cats["geo"]["index"])==["EA"]
    rows=[]
    for axis in names:
        symbol="CP00" if axis=="TOTAL" and dim=="coicop" else axis
        for label in ["FIN","FLS"]:
            ix=[0,cats["unit"]["index"]["RCH_A"],cats[dim]["index"][symbol],cats["release"]["index"][label],0,0]
            pos=np.ravel_multi_index(tuple(ix),a["size"])
            for period,j in cats["time"]["index"].items():
                key=str(pos+j)
                if key not in a["value"]:continue
                rows.append(dict(axis=axis,period=period,release=label,value=a["value"][key],flag=a.get("status",{}).get(key,"")))
    return pd.DataFrame(rows)
def run():
    p=Path("r1630");p.mkdir(exist_ok=True)
    files=["prc_hicp_fp.json","prc_hicp_fpd.json","facts.html","schedule.html","calendar.html"]
    sources={k:dict(url=urls[k],sha256=hashlib.sha256((root/k).read_bytes()).hexdigest()) for k in files}
    if (p/"sources.json").exists():assert read(p/"sources.json")==sources
    else:put(p/"sources.json",sources)
    old,new=[extract(k) for k in files[:2]]
    keys=["period","axis","release"]
    x=old.merge(new,on=keys,validate="one_to_one",suffixes=("_old","_new"))
    x["difference"]=(x.value_new-x.value_old).round(5)
    out(x[x.difference.ne(0)],p/"changes.csv")
    out(x.groupby(["axis","release"]).agg(n=("period","size"),different=("difference",lambda v:v.ne(0).sum()),maxgap=("difference",lambda v:v.abs().max())).reset_index(),p/"overlap.csv")
    z=pd.concat([old[old.period<"2026-01"],new[new.period>="2026-01"]])
    out(z.groupby(["axis","release","flag"]).agg(n=("period","size"),first=("period","min"),last=("period","max")).reset_index(),p/"flags.csv")
    d=z.pivot(index=["axis","period"],columns="release",values="value").reset_index()
    assert d[d.FLS.notna()].groupby("axis").size().eq(112).all()
    out(d,p/"first.csv")
    print(x.groupby("axis").difference.agg(["size",lambda s:s.ne(0).sum(),"max","min"]))
if __name__=="__main__":run()
