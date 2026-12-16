"""Reconciliation of archived effects and the complete walk-forward path."""
from project1193 import pd,np
from update import read,put
def run():
    s=pd.read_csv("r1192/coefficients.csv")
    ref=s.query("source=='C' and target=='M' and h==6 and panel=='common' and b=='C'").iloc[0]
    x=pd.read_csv("r1194/paths.csv.gz").query("source=='C' and target=='M' and h==6")
    a=read("r1197/independent.json");y=pd.read_csv("r1197/independent.csv")
    joined=x.merge(y,on=["origin","mature","last","n_train"],validate="one_to_one",suffixes=("","_i"))
    assert len(x)==len(y)==len(joined)==246 and ref.n==a["common_n"]==300
    diff={k:float(abs(joined[k]-joined[k+"_i"]).max()) for k in ["U","hold","S","Sx","C","Cx","y"]}
    slopes=dict(effect=abs(ref.effect-a["effect"]),se9=abs(ref.se-a["se9"]),se15=abs(ref.alternate-a["se15"]),
                interval9=float(max(abs(ref[["family_lo","family_hi"]].values-a["interval9"]))),
                interval15=float(max(abs(ref[["wide_lo","wide_hi"]].values-a["interval15"]))))
    assert max(diff.values())<1.e-7 and max(slopes.values())<1.e-8
    for lab,n in [("mse",2),("mae",1)]:
        loss=x[list(a[lab])].sub(x.y,axis=0).abs().pow(n).mean()
        assert max(abs(loss[k]-v) for k,v in a[lab].items())<1e-8
    row=pd.read_csv("r1195/scores.csv").query("id=='COND-C-M-6'").iloc[0]
    assert row.outcome==a["status"]=="REJECTED"
    put("r1197/results.json",dict(status=a["status"],n=len(x),skill=float(row.C_gain),common_n=300,
         effect=a["effect"],maximum_differences=diff,regression_differences=slopes))
    print(diff,slopes)
if __name__=="__main__":run()
