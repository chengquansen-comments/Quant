"""US-PATH-DISTRIBUTION 1.1. Calendar, numerical gates and paired scores."""
from path455 import trajectories,roll,load,survey,methods,np,pd,Path
from validate431 import test
from update import put
import subprocess
LOCK="fe07b73596eef1f3e87347185ecb18ad4b2cf337"
def check():
    for file in ["design452.md","freeze456.md","path455.py","turn422.py","expect429.py","validate431.py","r414/inputs.json","r426/inputs.json"]:
        assert subprocess.check_output(["git","show",LOCK+":./"+file]).replace(b"\r\n",b"\n")==Path(file).read_bytes().replace(b"\r\n",b"\n")
def evaluate(z):
    r=dict(n=len(z),events=int(z.y.sum()),prior_positive=int(z.loc[z.sign==1,"y"].sum()),years=z.origin.dt.year.nunique(),tests={})
    eligible=len(z)>=100 and r["events"]>=30 and r["years"]>=20 and min(r["prior_positive"],r["events"]-r["prior_positive"])>=10
    for b in ["S","C","U","now"]:
        t=test(z,b,"H",b in ["S","C"])
        if b in ["S","C"]:
            t["adj4"]=min(t["p4"]*16,1)
            t["adj12"]=min(t["p12"]*16,1)
            for k,sub in [("early",z[z.origin.dt.year<2000]),("recent",z[z.origin.dt.year>=2000])]:
                t[k]=float(1-((sub.H-sub.y)**2).sum()/((sub[b]-sub.y)**2).sum())
            t["pass"]=bool(t["skill"]>=.01 and t["positive_years"]*2>t["years"] and
                 min(t[k] for k in ["drop","blocks","worst_year","ex2020","early","recent"])>0 and max(t["adj4"],t["adj12"])<=.05)
        r["tests"][b]=t
    r["status"]="BLOCKED" if not eligible else ("HISTORICAL_LIMITED" if all(r["tests"][b]["pass"] for b in ["S","C","U"]) else "REJECTED")
    return r
def run():
    check()
    f=survey()
    rows=[];stats={}
    for key,levels in zip("gp",load()):
        s,p=trajectories(f,key,levels)
        for h in [1,2]:
            z=roll(s,p,key,h).drop(columns=["Sx","Cx"])
            near=0
            for row in z.itertuples():
                origin=row.origin
                hist=[q for q in p if q+h+1<origin and s.loc[q+1:q+h+1].notna().all()]
                assert len(hist)==row.n_train
                y=np.array([s.loc[q+1:q+h+1].to_numpy() for q in hist])
                for m in methods:
                    x=np.array([p[q][m][:h+1] for q in hist])
                    d=(y-x)+p[origin][m][:h+1]
                    near+=int((abs(d)<1e-10).sum())
                    sign=np.where(abs(d)<1e-10,0,np.sign(d))*row.sign
                    hit=(sign[:,:h-1]==1).all(axis=1)&(sign[:,h-1:]==-1).all(axis=1)
                    prob=(hit.sum()+.5)/(len(hist)+1)
                    assert abs(prob-getattr(row,m))<1e-12
            result=evaluate(z)
            result["near_zero"]=near
            stats[f"{key}-{h}"]=result
            rows.append(z)
            print(key,h,near,result["status"],[(b,round(r["skill"],4),r.get("adj4"),r.get("adj12")) for b,r in result["tests"].items()],flush=True)
    Path("r456").mkdir(exist_ok=True)
    pd.concat(rows,ignore_index=True).to_csv(".local/r456.csv",index=False,lineterminator="\n")
    put("r456/results.json",stats)
if __name__=="__main__":run()
