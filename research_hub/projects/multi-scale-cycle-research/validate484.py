"""Calibration history. Base inputs rebuilt by validate457, archived for deterministic replay."""
from challenge483 import calibration,labels
from validate431 import test
from update import put
from pathlib import Path
import pandas as pd
import numpy as np
import subprocess
LOCK="f7ef62d027b3fc76a6f0827abc9311c8504bcef8"
def score(g,k):
    def ll(x):
        p=g[x].clip(1e-8,1-1e-8)
        return -(g.y*np.log(p)+(1-g.y)*np.log(1-p))
    reports={}
    for b in ["S","F","U"]:
        t=test(g,b,k,b!="U")
        t["log_gain"]=float(1-ll(k).mean()/ll(b).mean())
        if b!="U":
            t.update(adj4=min(1,t["p4"]*8),adj12=min(1,t["p12"]*8))
            for name,sub in [("early",g[g.origin.dt.year<2000]),("recent",g[g.origin.dt.year>=2000])]:
                t[name]=float(1-((sub[k]-sub.y)**2).sum()/((sub[b]-sub.y)**2).sum())
            t["pass"]=bool(t["skill"]>=.01 and 2*t["positive_years"]>t["years"] and t["log_gain"]>0 and
                min(t[a] for a in ["drop","blocks","ex2020","worst_year","recent","early"])>0 and
                max(t["adj4"],t["adj12"])<=.05)
        else:t["pass"]=bool(t["skill"]>0 and t["log_gain"]>0)
        reports[b]=t
    supported=len(g)>=100 and g.y.sum()>=30 and g.origin.dt.year.nunique()>=20
    return dict(n=len(g),events=int(g.y.sum()),tests=reports,status="BLOCKED" if not supported else
                "HISTORICAL_LIMITED" if all(t["pass"] for t in reports.values()) else "REJECTED")
if __name__=="__main__":
    for name in ["freeze484.md","challenge483.py","validate457.py","validate431.py"]:
        assert subprocess.check_output(["git","show",LOCK+":./"+name]).replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
    calibration(labels()[3])
    g=pd.read_csv("r482/predictions.csv")
    g.origin=pd.PeriodIndex(g.origin,freq="Q")
    g["mature"]=g.origin+3
    assert (g.mature<=pd.Period("2026Q3")).all() and (pd.PeriodIndex(g["last"],freq="Q")<g.origin).all()
    r={k:score(g,k) for k in ["intercept","scale"]}
    Path("r484").mkdir(exist_ok=True)
    put("r484/results.json",r)
    for k,v in r.items():print(k,v["status"],v["tests"]["S"])
