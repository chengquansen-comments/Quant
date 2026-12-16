"""Reconcile the corrected implementation and keep the original two-month control as a discrepancy record."""
from update import read,put
import pandas as pd
def by_test(report):
    return {tuple(t[k] for k in ["model","control","L"]):(t["p"],t["adjusted"]) for t in report["tests"]}
def run():
    a=pd.read_csv("r1060/primary.csv")
    info={}
    for name in ["initial","independent"]:
        b=pd.read_csv("r1060/"+name+".csv")
        s=a.merge(b,on=["origin","period"],suffixes=("","_2"),validate="one_to_one")
        assert len(s)==len(a)==len(b)==659
        for col in ["gap","last_mature","n_train"]:assert (s[col]==s[col+"_2"]).all()
        diff={k:float(abs(s[k]-s[k+"_2"]).max()) for k in ["y","U","hold","S","C","Sx","Cx"]}
        info[name]=diff
    assert max(info["independent"].values())<1e-8
    assert info["initial"]["S"]>1e-5
    primary=read("r1060/results.json")
    other=read("r1060/independent.json")
    q=by_test(primary);r=by_test(other)
    assert len(q)==len(r)==12 and q==r
    assert primary["status"]==other["status"]
    put("r1060/pairs.json",dict(n=len(a),clock_mismatches=0,differences=info,bootstrap_checks=len(q)))
    print(info)
if __name__=="__main__":run()
