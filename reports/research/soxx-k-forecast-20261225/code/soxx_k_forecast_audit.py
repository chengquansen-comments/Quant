"""Post-hoc cause checks. Reuse every signal; do not train or retune."""
import csv,json
import numpy as np
from tools.soxs_template import soxx_k_forecast as f
s,core=f.s,f.core
ROOT=f.OUT.with_name("soxx-k-forecast-audit_20261225")
V="1.0.0"
ARMS=["hold","fixed","previous","mean","full","without_R","R","joint","time","risk_R"]
def read(file):
    with (f.OUT/file).open(encoding="utf-8-sig") as fp:
        return list(csv.DictReader(fp))
def run():
    source=[q for q in read("predictions.csv") if q["target"]=="best"]
    schedule={k:{q["month"]:(float(q["up"]),float(q["down"])) for q in source if q["method"]==k} for k in ARMS}
    features=read("features.csv")
    data=s.data()
    m=f.m.month_windows(data)
    start=m["2016-12"][0][0]
    w=s.window(data,start,m["2026-11"][0][-1])
    rows=[]
    checks=[]
    responses=[]
    books={}
    dates=np.array(w[0])
    books["dates"]=dates
    engine=f.prior.monthly_replay()
    with np.load(f.OUT/"daily.npz") as reference:
        for c,(fee,apr) in core.TERMS.items():
            for arm in ARMS:
                original=engine(w,0.,0.,"buys",fee,apr,sched=schedule[arm])
                arr,dead,flat,why=original
                np.testing.assert_array_equal(arr[:,0],reference["recent_"+c+"_"+arm][:,0])
                # A lower cap on new purchases alone cannot prevent losses on old debt.
                # Isolate the no-debt case, all initial holdings and signals unchanged.
                sim=engine(w,0.,0.,"buys",fee,apr,cap=1.,sched=schedule[arm])
                y=sim[0]
                assert sim[1]==0 and y[:,2].min()>=-1.e-9 and y[:,1].max()<=1.+1.e-9
                books[f"{c}_{arm}"]=y[:,0]
                benchmark=w[1]/w[1][0]
                target=y[:-1,1].mean()
                lo,hi=0.,1.
                for j in range(54):
                    x=(lo+hi)*.5
                    if np.mean(x*benchmark[:-1]/(1-x+x*benchmark[:-1]))<target:lo=x
                    else:hi=x
                passive=1-x+x*benchmark
                years=(np.datetime64(dates[-1])-np.datetime64(dates[0])).astype(float)/365.25
                rows.append(dict(arm=arm,scenario=c,version=f"SOXX-KF-CASH-{arm}@{V}",
                            matched_cagr=passive[-1]**(1/years)-1,matched_initial=x,**f.share.summary(w,sim)))
                limit=dead if dead else len(arr)
                hit=f.prior.marks(original)[1]
                first=hit if hit else None
                when=dead-1 if dead else limit-1
                checks.append(dict(arm=arm,scenario=c,first_breach=w[0][hit] if hit else "",
                          first_over_close=next((day for day,r in zip(w[0],arr) if r[1]>3+1.e-9),""),
                          stage=why,zero=w[0][dead] if dead else "",last_live=w[0][when],leverage=arr[when,1],
                          cash=arr[when,2],nav=arr[when,0],last_debt_to_equity=max(-arr[when,2],0.)/arr[when,0],
                          peak_live_close=arr[:limit,1].max(),debt_days=int(sum(arr[:limit,2]<-1e-9))))
    for tag,(i,j) in f.PANELS.items():
        for col in ("A","B","C","R","T","R_change"):
            for high in (0,1):
                selected={q["month"] for q in features[i:j] if (float(q[col])>0)==high}
                base=[q for q in source if q["month"] in selected and q["method"]=="full"]
                responses.append(dict(window=tag,factor=col,positive=high,n=len(base),
                      median_up=np.median([float(q["actual_up"]) for q in base]),
                      median_down=np.median([float(q["actual_down"]) for q in base]),
                      predicted_up=np.median([float(q["up"]) for q in base]),
                      predicted_down=np.median([float(q["down"]) for q in base])))
    for name,values in (("cash.csv",rows),("risk.csv",checks),("conditional.csv",responses)):
        core.writer.save(ROOT,name,values)
    core.writer.store(ROOT/"cash.npz",**books)
    return dict(paths=len(rows),groups=len(responses),risk=len(checks))
def main():
    ROOT.mkdir(exist_ok=True)
    with s.catalog.catalog_lock(ROOT):
        if (ROOT/"results.json").exists():
            print(core.previous.b.audit.verify(ROOT))
            return
        assert not (ROOT/"failed_run.json").exists()
        parent=core.previous.b.audit.verify(f.OUT)
        assert parent=="f29db6411135ed473fe28c2f660a556dbd83400c7c8c96869be16cf653ca045c"
        spec=json.loads((f.OUT/"protocol.json").read_bytes())
        spec.update(strategy_id="SOXX-KF-CASH",parent=parent,code=s.sha(f.Path(__file__)),
          variants=[f"SOXX-KF-CASH-{k}@{V}" for k in ARMS],
          capital=dict(initial=100000,initial_weight=1,cap=1,borrowing=False),
          execution="Same K schedules and next-open terms; no borrowing. Recent 120-month continuous ledger. Same-exposure unlevered passive control calibrated ex post only.",
          scoring="Posthoc diagnostic. No selection, refit or promotion. Compare original accrued debt and first breach to cash-only paths. Descriptive medians by sign of each transformed factor.")
        s.write_frozen(ROOT/"protocol.json",s.clean(spec))
        try:
            result=run()
            core.writer.finish(ROOT,s.clean(result),code=s.sha(f.Path(__file__)))
            print(core.previous.b.audit.verify(ROOT))
        except Exception as exc:
            if not (ROOT/"results.json").exists():
                s.write_frozen(ROOT/"failed_run.json",dict(strategy_id=spec["strategy_id"],strategy_version=V,error=str(exc)[:450]))
            raise
if __name__=="__main__":
    main()
