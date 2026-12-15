"""Append independent audits to the R719 receipt, without relabelling old decisions."""
from update import put,read
import json,subprocess
from collections import Counter
from turn422 import pd,np,out
lock="6922f316cd4f09e3d01f0291edc7916080000dae"
def scoped(rows):
    return [x for x in rows if 418<=int(x["path"].split("/")[0][1:])<=822]
def audit():
    ledger=scoped(json.loads(subprocess.check_output(["git","show",lock+":./ledger.json"])))
    assert ledger==scoped(read("ledger.json"))
    base=read("r719/status.json")
    count=Counter(r["stage"]+" "+r["outcome"] for r in ledger)
    old=pd.read_csv("r719/tests.csv")
    assert len(old)==base["raw_tests"]==154
    extra=[];n=0
    for j,blocks in [(768,[6,12]),(803,[3,6])]:
        first=read(f"r{j}/results.json")
        other=read(f"r{j}/independent.json")
        pairs=read(f"r{j}/pairs.json")
        assert first["n"]==other["n"]==pairs["n"] and pairs["clock_mismatches"]==0
        assert len(pd.read_csv(f".local/r{j}.csv"))==pairs["n"]
        assert max(pairs["maximum_differences"].values())<1.e-9
        n+=pairs["n"]
        for key,v in first["tests"].items():
            for h in blocks:
                p=v[f"p{h}"]
                assert other["tests"][key][f"p{h}"]==p
                assert min(8*p,1)==v[f"adj{h}"]
                extra.append(dict(round=j,model=str(j),base=key,block=h,p=p,registered_size=8,
                           registered_adj=min(1.,8*p),status=first["status"]))
    z=pd.concat([old,pd.DataFrame(extra)],ignore_index=True)
    z["all_actual_sensitivity"]=(len(z)*z.p).clip(upper=1.)
    z["conservative_union"]=z[["registered_adj","all_actual_sensitivity"]].max(axis=1)
    out(z,"audit822-tests.csv")
    result=dict(first=418,last=822,commit=lock,rounds=405,ledger_rows=len(ledger),counts=dict(count),
       pairs=base["compared"]+n,previous_audit="r719/status.json",additional_rows=n,
       event_checks=base["event_checks"],synthetic_checks=base["synthetic_checked"],
       tests=len(z),max_adjusted_carry=float(z.query("round==457 and model=='g-2-S'",engine="python").all_actual_sensitivity.max()))
    assert sum(v for k,v in count.items() if k.startswith("L2 "))==36
    put("audit822.json",result)
if __name__=="__main__":audit()
