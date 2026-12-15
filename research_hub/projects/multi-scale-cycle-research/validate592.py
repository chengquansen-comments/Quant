"""US-COMPONENTS v1.1. Frozen real consumption stage test."""
from component591 import load,annual,evaluate,np,pd,Path,put,read
from validate431 import test
import subprocess
LOCK="feda4e159d97330499414a2a4d5f9e600709e66c"
def run():
    for name in ["component591.py","design584.md","freeze592.md","r584/editions.csv","validate431.py","challenge483.py","carry458.py"]:
        assert subprocess.check_output(["git","show",LOCK+":./"+name]).replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
    x,meta=load("rcon")
    assert pd.read_csv("r584/editions.csv").set_index("id").at["rcon","hash"]==meta["hash"]
    t,r,_=annual(x)
    z=evaluate(t,r,np.random.default_rng(20261216).standard_normal((32768,3)))
    assert (z["last"]<z.origin).all() and (z.mature<=pd.Period("2026Q3")).all()
    result={}
    for name in ["B","F","logistic","gaussian","U"]:
        d=test(z,name,"S",name!="U")
        if name!="U":
            d["adj4"]=min(1,d["p4"]*72);d["adj12"]=min(1,d["p12"]*72)
            for key,idx in [("early",z.origin.dt.year<2000),("recent",z.origin.dt.year>=2000),
                           *[("phase"+str(i),z.origin.array.asi8%3==i) for i in range(3)]]:
                g=z[idx]
                d[key]=float(1-((g.S-g.y)**2).sum()/((g[name]-g.y)**2).sum())
            d["pass"]=bool(d["skill"]>=.01 and 2*d["positive_years"]>d["years"] and
                            max(d["adj4"],d["adj12"])<=.05 and min(d[k] for k in
                             ["early","recent","phase0","phase1","phase2","blocks","drop","worst_year","ex2020"])>0)
        result[name]=d
        print(name,d["skill"],d.get("adj4"),d.get("adj12"),d["pass"])
    hits=int(z.y.sum())
    down=int(z[(z.y==1)&(z.side>0)].shape[0])
    support=len(z)>=100 and z.origin.dt.year.nunique()>=20 and min(hits,len(z)-hits)>=30 and min(down,hits-down)>=10
    status="BLOCKED" if not support else "HISTORICAL_LIMITED" if all(v["pass"] for v in result.values()) else "REJECTED"
    Path("r592").mkdir(exist_ok=True)
    z.to_csv(".local/r592.csv",index=False,lineterminator="\n")
    put("r592/results.json",dict(n=len(z),events=hits,down=down,tests=result,status=status))
if __name__=="__main__":run()
