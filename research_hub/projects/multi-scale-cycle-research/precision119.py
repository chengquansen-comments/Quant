"""Per-window high precision reference. Do not change the frozen prediction model."""
import csv
from datetime import date
from decimal import Decimal as D,localcontext
from pathlib import Path
from update import put

def read(p):
    with open(".local/"+p+".csv",encoding="utf8") as f:
        return list(csv.DictReader(f))
def measure():
    bars=read("soxs")
    dates=[date.fromisoformat(r["day"]) for r in bars]
    main=read("r119")
    independent=read("review119")
    control={}
    with localcontext() as ctx:
        ctx.prec=50
        for j in range(1,len(bars)-4):
            interest=D(0)
            maximum=D(0)
            for t in range(j,j+5):
                interest+=D(bars[t-1]["close"])*D("0.05")*(dates[t]-dates[t-1]).days/365
                maximum=max(maximum,(D(bars[t]["high"])*D("1.00036")+interest)/D(bars[j-1]["close"])-1)
            control[bars[j]["day"]]=maximum
    assert len(main)==len(independent)==950
    errors=[]
    for a,b in zip(main,independent):
        assert a["day"]==b["day"]
        actual=control[a["day"]]
        assert (actual>=D(".15"))==(D(a["y"])>=D(".15"))==(D(b["y"])>=D(".15"))
        errors.append((abs(actual-D(a["y"])),abs(actual-D(b["y"])),a["day"]))
    result=dict(n=len(errors),main_max=float(max(errors)[0]),independent_max=float(max(v[1] for v in errors)),
        worst_main=max(errors)[2],barrier_disagreements=0,reference_digits=50)
    print(result)
    assert result["independent_max"]<1e-13 and result["main_max"]<1e-9
    put("r119/precision.json",result)
if __name__=="__main__":
    measure()
