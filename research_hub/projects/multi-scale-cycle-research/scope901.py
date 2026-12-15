"""Audit only paired L2 results through R901 against a pinned ancestor."""
from scope822 import read,put,out,pd,np,subprocess,json,Counter
lock="33aaf0778171006b19433b375ddef153048fb019"
def scoped(rows):
    return [r for r in rows if 418<=int(r["path"].split("/")[0][1:])<=901]
def main():
    a=read("audit822.json")
    old=pd.read_csv("audit822-tests.csv")
    assert len(old)==a["tests"]
    rows=scoped(json.loads(subprocess.check_output(["git","show",lock+":./ledger.json"])))
    assert rows==scoped(read("ledger.json"))
    assert len({r["path"].split("/")[0] for r in rows})==484
    counts=Counter(r["stage"]+" "+r["outcome"] for r in rows)
    result=read("r837/results.json");audit=read("r837/independent.json");pairs=read("r837/pairs.json")
    assert result["n"]==audit["n"]==pairs["n"]==136 and max(pairs["maximum_differences"].values())<1e-9
    records=[]
    for term,t in result["tests"].items():
        for h in [6,12]:
            p=t[f"p{h}"]
            assert p==audit["tests"][term][f"p{h}"] and min(1,120*p)==t[f"adj{h}"]
            records.append(dict(round=837,model=term.partition("-")[0],base=term.partition("-")[2],
                        block=h,p=p,registered_size=120,registered_adj=t[f"adj{h}"],status="REJECTED"))
    assert len(records)==pairs["bootstrap_checks"]
    z=pd.concat([old,pd.DataFrame(records)],ignore_index=True)
    z["all_actual_sensitivity"]=np.minimum(1,len(z)*z.p)
    z["conservative_union"]=np.maximum(z.all_actual_sensitivity,z.registered_adj)
    out(z,"audit901-tests.csv")
    put("audit901.json",dict(first=418,last=901,source=lock,rounds=484,ledger_rows=len(rows),counts=dict(counts),
        pairs=a["pairs"]+pairs["n"],event_checks=a["event_checks"],synthetic_checks=a["synthetic_checks"],
        previous="audit822.json",additional_paired_months=pairs["n"],tests=len(z),
        carry_max=float(z[(z["round"]==457)&(z.model=="g-2-S")].all_actual_sensitivity.max())))
if __name__=="__main__":main()
