"""Post-run attribution. Six close-to-close periods vs the five open-to-open label."""
from pathlib import Path
import numpy as np
from tools.soxs_template import fh_k_attribution as f

PUB=Path("reports/research/fh-k-attribution-20261222")
save=f.clone(f.r.write_csv,ROOT=PUB)

def main():
    assert f.r.parent.verify(f.OUT)=="e4a97220211862780846724f90f7b6f4f7a8856836c7125959283ccd78f9b027"
    sig=f.prepare()
    m=sig[1]
    PUB.mkdir(exist_ok=True,parents=True)
    ev=f.r.short.read(f.OUT/"events.csv")
    out=[]
    for c in f.COSTS:
        for w,period in (("all","early"),("test","primary")):
            a=f.simulate(f.BOOK,"parent",c,sig,w,trace=True)
            first=len(m.days)-len(a["nav"])
            for row in ev:
                if row["cost"]!=c or row["period"]!=period:
                    continue
                t=int(row["origin"])
                j=t-first
                b=f.simulate(f.BOOK,"flat",c,sig,w,trace=True,pulse=j)
                scale=a["nav"][j]
                order=float(row["L"])/6
                prior=0.
                for n in range(1,7):
                    i=j+n-1
                    u,v=[z["trace"][i] for z in (a,b)]
                    assert u["signal"]==v["signal"]==m.days[t+n-1]
                    r0,r1=[z["nav"][i]/scale for z in (a,b)]
                    qty=(u["held"]-v["held"])/scale
                    old=m.price[t+n-1]
                    close=m.price[t+n]
                    opening=m.opening[t+n]
                    overnight=prior*(old-opening)
                    intraday=qty*(opening-close)
                    fees=u["fee"]*r0-v["fee"]*r1
                    borrow=u["borrow"]*r0-v["borrow"]*r1
                    diff=(b["nav"][i+1]-a["nav"][i+1])/scale
                    np.testing.assert_allclose(diff,r1-r0+overnight+intraday+fees+borrow,atol=1.e-11)
                    if n==1:
                        np.testing.assert_allclose(qty*old,order,atol=1.e-10)
                    prior=qty
                    out.append(dict(cost=c,period=period,signal=row["signal"],step=n,date=u["execution"],
                        ref=u["reason"],pulse=v["reason"],base_k=u["k0"],pulse_k=v["k0"],
                        base_target=u["actual"],pulse_target=v["actual"],base_pending=(u["queue"]*old/a["nav"][i])*3,
                        pulse_pending=(v["queue"]*old/b["nav"][i])*3,
                        extra_notional=qty*opening,overnight_bp=overnight*1e4,intraday_bp=intraday*1e4,
                        fees_bp=fees*1e4,borrow_bp=borrow*1e4,nav_gap_bp=diff*1e4,
                        log_gap_bp=1e4*np.log(b["nav"][i+1]/a["nav"][i+1])))
                assert abs(float(row["pulse6"])-out[-1]["log_gap_bp"])<1.e-8
    save("pulse.csv",out)
    print("reconciled",len(out))
if __name__=="__main__":
    main()
