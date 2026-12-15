from minutes377 import times,run,pd,write,Path,assess
from update import put
if __name__=="__main__":
    Path("r378").mkdir(exist_ok=True)
    _,c=times()
    x=pd.read_csv(".local/time377-SOXS.csv",index_col=0,parse_dates=[0])
    assert x.index.equals(c.index)
    a=run(c,x,"report",True,"2025","2027")
    b=run(c,x,"report",False,"2025","2027")
    assert a.index.equals(b.index)
    a.to_csv(".local/r378.csv",index_label="day")
    r=assess(a)
    r["freeze"]="5e10540e50939a518f16e1fb6ff103944dca9efb"
    r["without_fed"]={name:v["skill"] for name,v in assess(b)["tests"].items()}
    assert r["status"]=="BLOCKED"
    put("r378/results.json",r)
    print(r["n"],r["meetings"],r["failure"])
    for k,v in r["tests"].items():print(k,v["skill"],v["adjusted"],r["without_fed"][k])
