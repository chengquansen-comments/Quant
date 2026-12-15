"""Offline acceptance of the read-only SOXS calculation. Pass a Quant checkout root."""
import sys,json,hashlib
from datetime import date
from pathlib import Path
from review405 import prepare, splice, paths

def check(checkout):
    src=Path(checkout).resolve()/"us_daily_pipeline"
    sys.path.insert(0,str(src))
    import soxs_monitor_indicators as monitor
    import soxs_forward_bridge as bridge
    assert Path(monitor.__file__).parent==src==Path(bridge.__file__).parent
    old,mid,new,info=prepare()
    assert info["action"]["factor"]==3 and info["action"]["ex_date"]==str(bridge.SOXX_SPLIT)
    for d,p in bridge.SOXX_BOUNDARY.items():assert new["SOXX"][str(d)][3]==p
    actual,proxy=splice(old,mid,new)
    reference=paths(actual,proxy,new["SOXX"])
    bars={date.fromisoformat(d):a for d,a in actual.items()}
    days=list(bars)
    hits=miss=late=0
    error=0.
    for i,row in enumerate(reference):
        w=days[i:i+6]
        r=monitor.observed_short_risk(w,bars)
        assert row["day"]==r["anchor_session"] and not r["orders_enabled"]
        for k,name in [("actual","first_high_hit"),("closing","first_close_hit")]:
            t=row[k]
            assert r[name]==(str(w[t]) if t else None)
        t=row["actual"]
        if t:
            fee=sum(.05*bars[a][3]*(b-a).days/365 for a,b in zip(w[:t],w[1:t+1]))
            assert r["first_hit_at_open"]==(bars[w[t]][0]*1.00036+fee>=bars[w[0]][3]*1.15)
        else:assert r["first_hit_at_open"] is None
        hits+=int(t>0)
        miss+=r["close_only_missed"]
        late+=int(row["closing"]>t)
        error=max(error,abs(r["peak_loss_ratio"]-max(0,row["real_loss"])))
    assert (len(reference),hits,miss,late)==(2551,558,154,111) and error<1e-12
    return dict(windows=len(reference),first=str(days[0]),through=str(days[-1]),hits=hits,
            close_missed=miss,close_later=late,max_abs_error=error,first_day_errors=0,
            sources={p.name:hashlib.sha256(p.read_bytes().replace(b"\r\n",b"\n")).hexdigest()
                for p in [src/"soxs_monitor_indicators.py",src/"soxs_forward_bridge.py"]})

if __name__=="__main__":
    print(json.dumps(check(sys.argv[1]),indent=2))
