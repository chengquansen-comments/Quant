"""Cumulative audit with pinned ancestors; paired measurements are not independent events."""
from scope1099 import read,put,out,pd,np,subprocess,json,Counter,Path
lock="b6be0e05d5b00a983e5af34fa78a10b7b42f58f3"
def scope(rows,left=418,right=1266):
    return [r for r in rows if left<=int(r["path"].split("/")[0][1:])<=right]
def run():
    old=read("audit1099.json")
    prev=json.loads(subprocess.check_output(["git","show",old["source"]+":./ledger.json"]))
    live=json.loads(subprocess.check_output(["git","show",lock+":./ledger.json"]))
    assert scope(prev)==scope(live,418,1099)==scope(read("ledger.json"),418,1099)
    assert scope(live)==scope(read("ledger.json"))
    new=scope(live,1100)
    assert len({r["path"].split("/")[0] for r in new})==167
    assert all(Path(r["path"]).exists() for r in new)
    assert all(np.isfinite(r["skill"]) for r in new if r.get("skill") is not None)
    l2=[r for r in new if r["stage"]=="L2"]
    assert len(l2)==10 and all(t["outcome"]=="REJECTED" for t in l2)
    def counts(v):return dict(Counter(t["stage"]+" "+t["outcome"] for t in v))
    s=pd.read_csv("audit1099-tests.csv")
    assert len(s)==276
    additions=[]
    for n in [1122,1260]:
        path=f"r{n}/"
        a=read(path+"results.json");b=read(path+"independent.json");r=read(path+"pairs.json")
        def mapping(z):
            return {tuple(t.get(k) for k in ["h","event","asset","minutes","model","control","L"]):t["p"] for t in z["tests"]}
        assert mapping(a)==mapping(b) and len(mapping(a))==r["bootstrap_checks"]
        assert r["n"]==a["n"]==b["n"] and r["clock_mismatches"]==0
        for v in a["tests"]:
            assert min(1,a["family"]*v["p"])==v["adjusted"]
            name="-".join(str(v[k]) for k in ["h","event","asset","minutes","model"] if k in v)
            additions.append(dict(round=n,model=name,base=v["control"],block=v["L"],p=v["p"],
                 registered_size=a["family"],registered_adj=v["adjusted"],status="REJECTED"))
    t=read("r1197/results.json")
    assert t["common_n"]==300 and t["n"]==246 and max(t["regression_differences"].values())<1e-8
    assert len(additions)==100
    v=pd.concat([s,pd.DataFrame(additions)],ignore_index=True)
    v["all_actual_sensitivity"]=np.minimum(1,v.p*len(v))
    v["conservative_union"]=np.maximum(v.all_actual_sensitivity,v.registered_adj)
    out(v,"audit1266-tests.csv")
    put("audit1266.json",dict(first=418,last=1266,source=lock,previous="audit1099.json",rounds=849,ledger_rows=len(scope(live)),
       counts=counts(scope(live)),extra=counts(new),tests=len(v),added_tests=len(additions),
       paired_records=dict(intraday=1158,intraday_dates=164,credit_to_policy=246,volatility=10560,volatility_dates=234),
       carry_max=float(v[(v["round"]==457)&(v.model=="g-2-S")].all_actual_sensitivity.max())))
if __name__=="__main__":run()
