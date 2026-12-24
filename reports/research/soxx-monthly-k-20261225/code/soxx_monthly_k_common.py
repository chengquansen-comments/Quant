"""One common support audit triggered by better solutions found in the transfer matrix."""
from pathlib import Path
import os,tempfile,subprocess,json,csv
import numpy as np
from tools.soxs_template import soxx_monthly_k_review as a

m,s,c=a.m,a.s,a.core
ROOT=m.ROOT.with_name("soxx-k-monthly-support_20261225")
VER="1.0.0"

def calc(exe):
    windows=m.month_windows(s.data())
    grid=m.fixed()
    with np.load(m.ROOT/"panels.npz") as z:
        extras=np.unique(np.vstack([z[k] for k in windows]),axis=0)
        assert not np.any(np.isin(m.key(extras),m.key(grid)))
        np.testing.assert_array_equal(grid,z["grid"])
    winner=[q for q in csv.DictReader((m.ROOT/"monthly.csv").open(encoding="utf-8-sig")) if q["arm"]=="best"]
    reports=[]
    rows=[]
    extra_picks={}
    for (name,w),q in zip(windows.items(),winner,strict=True):
        original=np.rint(np.array([float(q["ku"]),float(q["kd"])])*100).astype(int)
        old=m.cap.screen(exe,w,original[None,:])[0]
        np.testing.assert_allclose(old[0],float(q["ending"]),rtol=1.e-8)
        options=m.cap.screen(exe,w,extras)
        trial=np.vstack([original,extras])
        result=np.vstack([old,options])
        i=s.best(trial,result[:,0],result[:,2]==0)
        up,down=trial[i]/100.
        sim=m.share.run(w,up,down,"buys")
        peak,bad=m.cap.marks(sim)
        assert not bad and not sim[1]
        stats=m.share.summary(w,sim)
        np.testing.assert_allclose([stats["ending"],stats["drawdown"]],result[i,:2],rtol=1.e-8,atol=1.e-9)
        gain=stats["ending"]-old[0]
        # Numerical ties use the same minimum-norm preference. No fresh optimization.
        rows.append(dict(month=name,ku=up,kd=down,version=c.label(up,down,"buys"),peak_multiple=peak,
                     old_up=q["ku"],old_down=q["kd"],old_return=q["total"],gain=gain,improved=int(gain>1.e-11),
                     tie_change=int(gain<=1.e-11 and np.any(trial[i]!=original)),hold=q["hold"],**stats))
        extra_picks[name]=int(i)
        if name.endswith("-12"):print(name,len(extras),flush=True)
    for name,(left,right) in m.CUTS.items():
        data=[q for q in rows if left<=q["month"]<=right]
        u,d,e=[np.array([q[key] for q in data]) for key in ("ku","kd","exposure")]
        reports.append(dict(window=name,months=len(data),up=a.rho(u[:-1],u[1:]),down=a.rho(d[:-1],d[1:]),
                        exposure=a.rho(e[:-1],e[1:]),improved=sum(q["improved"] for q in data),
                        ties=sum(q["tie_change"] for q in data),
                        same_sign=np.mean((np.sign(u[:-1])==np.sign(u[1:]))&(np.sign(d[:-1])==np.sign(d[1:])))))
    c.writer.save(ROOT,"common.csv",rows)
    return dict(fixed=len(grid),pooled=len(extras),months=len(windows),picks=extra_picks,summary=reports)
def main():
    ROOT.mkdir(exist_ok=True)
    with s.catalog.catalog_lock(ROOT):
        if (ROOT/"results.json").exists():
            print(c.previous.b.audit.verify(ROOT))
            return
        assert not (ROOT/"failed_run.json").exists()
        src=[c.previous.b.audit.verify(p) for p in (m.ROOT,a.R)]
        spec=json.loads((m.ROOT/"protocol.json").read_bytes())
        spec.update(strategy_id="SOXX-K-MONTH-COMMON",parents=src,source=s.sha(Path(__file__)),
            diagnostic="Posthoc only: union all original candidate coordinates, one pass, no more zoom. Transfer matrix revealed 8 months with superior coordinates sampled elsewhere. Compare lag-one parameter ranks, retain prior frozen search for all forward-transfer tests. No deployment.")
        s.write_frozen(ROOT/"protocol.json",s.clean(spec))
        try:
            with tempfile.TemporaryDirectory() as tmp:
                exe=Path(tmp)/("cap.exe" if os.name=="nt" else "cap")
                subprocess.run(["go","build","-o",str(exe),str(m.cap.GO)],check=True,env=dict(os.environ,GOPROXY="off",GOSUMDB="off"))
                result=calc(exe)
            c.writer.finish(ROOT,s.clean(result),code=s.sha(Path(__file__)))
            print(c.previous.b.audit.verify(ROOT))
        except Exception as err:
            if not (ROOT/"results.json").exists():
                s.write_frozen(ROOT/"failed_run.json",dict(strategy_id=spec["strategy_id"],strategy_version=VER,error=str(err)[:400]))
            raise
if __name__=="__main__":
    main()
