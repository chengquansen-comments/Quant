"""Reconcile R902-R1099 decisions against frozen history. Overlap is never extra support."""
from scope822 import read,put,out,pd,np,subprocess,json,Counter
from pathlib import Path
lock="e829fa26bd6565ab738a7ce08722dc679ce3ffa3"
def scope(rows,start=418):
    return [r for r in rows if start<=int(r["path"].split("/")[0][1:])<=1099]
def main():
    prior=read("audit901.json")
    ledger=scope(json.loads(subprocess.check_output(["git","show",lock+":./ledger.json"])))
    assert ledger==scope(read("ledger.json"))
    new=scope(ledger,902)
    assert len(new)==7943 and len(ledger)-len(new)==prior["ledger_rows"]
    assert len(set(r["path"].split("/")[0] for r in ledger))==682
    assert len({r["id"] for r in ledger})==len(ledger)
    for t in ledger:
        assert Path(t["path"]).exists()
        if t.get("skill") is not None:assert np.isfinite(t["skill"])
    l2=[z for z in new if z["stage"]=="L2"]
    assert len(l2)==7 and all(z["outcome"] in ["BLOCKED","REJECTED"] for z in l2)
    def counts(table):return dict(Counter(r["stage"]+" "+r["outcome"] for r in table))
    archive=pd.read_csv("audit901-tests.csv")
    assert len(archive)==prior["tests"]
    more=[]
    for r in read("r961/resolution.json")["tests"]:
        item,model,ref=r["key"].split("-")
        assert min(1,r["p"]*47520)==r["adjusted"]
        more.append(dict(round=961,model=item+"-"+model,base=ref,block=r["h"],p=r["p"],registered_size=47520,
                registered_adj=r["adjusted"],status="REJECTED"))
    for n in [981,1060]:
        report=read(f"r{n}/results.json")
        b=read(f"r{n}/independent.json")
        def index(obj):
            return {tuple(t.get(k,"") for k in ["asset","regime","model","control","L"]):t["p"] for t in obj["tests"]}
        assert index(report)==index(b)
        for z in report["tests"]:
            assert min(1,z["p"]*report["family"])==z["adjusted"]
            name="-".join(z[k] for k in ["asset","regime","model"] if k in z)
            more.append(dict(round=n,model=name,base=z["control"],block=z["L"],p=z["p"],registered_size=report["family"],
                 registered_adj=z["adjusted"],status="REJECTED"))
    assert len(more)==84
    z=pd.concat([archive,pd.DataFrame(more)],ignore_index=True)
    z["all_actual_sensitivity"]=np.minimum(1,len(z)*z.p)
    z["conservative_union"]=np.maximum(z.all_actual_sensitivity,z.registered_adj)
    out(z,"audit1099-tests.csv")
    p961=read("r961/pairs.json");p981=read("r981/pairs.json");p1033=read("r1033/results.json")
    p1060=read("r1060/pairs.json");p1085=read("r1085/pairs.json")
    pairs=dict(post_close=p961["n"],annual_risk=p981["n"],turn_dates=p1033["rows"],
          employment_nowcast=p1060["n"],price_origins=p1085["n"],price_predictions_included=p1085["scored"])
    assert list(pairs.values())==[1107,792,145,659,312,243]
    put("audit1099.json",dict(first=418,last=1099,source=lock,rounds=682,ledger_rows=len(ledger),counts=counts(ledger),
       extra=counts(new),previous="audit901.json",paired_records=pairs,tests=len(z),additions=len(more),
       minimum_additional_adjusted=min(row["registered_adj"] for row in more),
       carry_max=float(z[(z["round"]==457)&(z.model=="g-2-S")].all_actual_sensitivity.max())))
if __name__=="__main__":main()
