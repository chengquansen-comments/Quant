"""Read-only conditional diagnostics. Never provides inputs to a strategy."""
from tools.soxs_template.fh_k_inventory import OUT,r,BOOKS,COSTS,ID
from pathlib import Path
from tools.soxs_template.z6_k_rules_r2 import clone
import numpy as np
from collections import Counter

PUBLIC=Path("reports/research/fh-k-inventory-20261222")
save=clone(r.write_csv,ROOT=PUBLIC)

def main():
    PUBLIC.mkdir(exist_ok=True,parents=True)
    fingerprint=r.parent.verify(OUT)
    assert fingerprint=="45635bbc7ea9b2d3330207a5e8ef962a21d59bab6e69d9180595efc532e31b7c"
    m=r.sources()["SOXS"]
    changes=np.diff(np.log(m.price))
    def semivar(t,n,sign):
        return np.mean(np.maximum(changes[t-n-1:t-1]*sign,0.)**2)
    def slope(t,sign):
        return semivar(t,5,sign)/semivar(t,63,sign)
    records=[]
    stats={}
    events=[]
    for b in BOOKS:
        for c in COSTS:
            rows=r.short.read(OUT/f"{b}_{c}_ledger.csv")
            for q in rows:
                k=q["arm"]
                is_s=b=="S117"
                # Derived daily returns only. No market quotes, fills or holdings.
                row=dict(book=b,cost=c,arm=k,signal=q["signal"],day=q["execution" if is_s else "day"])
                for f in (("price_pnl","fee","borrow","fund","L","A","C","Q","g","delta_action") if is_s
                              else ("metal","core","fee","SLV_held","tilt","released")):
                    row[f]=q.get(f,"")
                records.append(row)
            if b!="S117":
                continue
            keep=[]
            for q in rows:
                if q["arm"]!="parent" or float(q["L"])<=1.e-10:
                    continue
                i=m.days.index(q["signal"])
                if i+6>=len(m.days):
                    continue
                # End of interval can be the beginning of the next one.
                selected=not keep or i>=keep[-1]+5
                if selected:
                    keep.append(i)
                up=slope(i,1)
                down=slope(i,-1)
                assert abs(up-float(q["short_long"]))<1.e-10
                growth=up-slope(i-5,1)
                row=dict(cost=c,signal=q["signal"],entry=m.days[i+1],exit=m.days[i+6],nonoverlap=int(selected),
                    up5_63=up,down5_63=down,up_change=growth,down_change=down-slope(i-5,-1),
                    room=float(q["room"]),k0=float(q["k0"]),proposal=float(q["proposal"]),retain=float(q["L"]),
                    gross=1-m.opening[i+6]/m.opening[i+1])
                events.append(row)
            chosen=[z for z in events if z["cost"]==c and z["nonoverlap"]]
            stats[c]={}
            for key,at in [("up5_63",1),("down5_63",1),("up_change",0),("down_change",0),("room",.5)]:
                for side in (0,1):
                    group=[z for z in chosen if (z[key]>=at)==side]
                    values=np.array([z["gross"] for z in group])
                    stats[c][key+(">=" if side else "<")+str(at)]=dict(n=len(values),positive=int((values>0).sum()),
                        avg=float(values.mean()),median=float(np.median(values)),
                        without_best=float(np.sort(values)[:-1].mean()) if len(values)>1 else None,
                        years=dict(Counter(z["signal"][:4] for z in group))) if group else dict(n=0)
    save("conditional.csv",events)
    save("reconciliation.csv",records)
    r.write_frozen(PUBLIC/"diagnosis.json",stats)
    print(len(records),len(events),stats["main"])
if __name__=="__main__":
    main()
