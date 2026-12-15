"""US-ROLL-CARRY v1.0. Validate mechanical stage forecasting without the survey."""
from path455 import trajectories,roll,load,survey,np,pd,Path
from turn422 import rolling
from validate431 import test
from update import put
import subprocess
LOCK="5d6036cc97c171b631663581cba9899dccb7afe5"
def controls(s,p,levels,k,h):
    names=list("abcd")
    rows=[]
    for q in p:
        x=400*np.diff(np.log(levels.loc[q-5:q-1,q].values))
        sign=np.sign(s[q])
        event=s.loc[q+1:q+1+h]
        if len(event)!=h+1 or event.isna().any():continue
        y=int((np.sign(event.iloc[:h-1])==sign).all() and (np.sign(event.iloc[h-1:])==-sign).all())
        rows.append(dict(origin=q,mature=q+h+1,M=s[q],D=sign,y=y,**dict(zip(names,x)),**dict(zip([m+"D" for m in names],sign*x))))
    a=pd.DataFrame(rows).set_index("origin")
    b=rolling(a,["M","D"],names+["D"]+[m+"D" for m in names],[],40,True)
    z=roll(s,p,k,h)
    for c in ["origin","last","mature","n_train","y","U"]:assert np.array_equal(b[c],z[c])
    z["B"]=b.S;z["F"]=b.C
    return z[["origin","mature","last","n_train","axis","h","y","sign","U","S","C","B","F"]]
def evaluate(z,method):
    r=dict(n=len(z),events=int(z.y.sum()),prior_positive=int(z.loc[z.sign==1,"y"].sum()),years=z.origin.dt.year.nunique(),tests={})
    eligible=len(z)>=100 and r["events"]>=30 and r["years"]>=20 and min(r["prior_positive"],r["events"]-r["prior_positive"])>=10
    for b in ["B","F","U"]:
        t=test(z,b,method,b!="U")
        if b!="U":
            t["adj4"]=min(t["p4"]*32,1)
            t["adj12"]=min(t["p12"]*32,1)
            for k,sub in [("early",z[z.origin.dt.year<2000]),("recent",z[z.origin.dt.year>=2000])]:
                t[k]=float(1-((sub[method]-sub.y)**2).sum()/((sub[b]-sub.y)**2).sum())
            t["pass"]=bool(t["skill"]>=.01 and t["positive_years"]*2>t["years"] and
                 min(t[v] for v in ["drop","blocks","worst_year","ex2020","early","recent"])>0 and max(t["adj4"],t["adj12"])<=.05)
        r["tests"][b]=t
    r["status"]="BLOCKED" if not eligible else "HISTORICAL_LIMITED" if all(t["pass"] for t in r["tests"].values()) else "REJECTED"
    return r
if __name__=="__main__":
    for name in ["freeze457.md","freeze456.md","path455.py","turn422.py","validate431.py"]:
        assert subprocess.check_output(["git","show",LOCK+":./"+name]).replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
    f=survey()
    rows=[];stats={}
    for key,level in zip("gp",load()):
        s,p=trajectories(f,key,level)
        for h in [1,2]:
            z=controls(s,p,level,key,h)
            rows.append(z)
            for m in ["S","C"]:
                v=evaluate(z,m)
                stats[f"{key}-{h}-{m}"]=v
                print(key,h,m,v["status"],[(k,round(t["skill"],4),t.get("adj4"),t.get("adj12")) for k,t in v["tests"].items()])
    Path("r457").mkdir(exist_ok=True)
    pd.concat(rows,ignore_index=True).to_csv(".local/r457.csv",index=False,lineterminator="\n")
    put("r457/results.json",stats)
