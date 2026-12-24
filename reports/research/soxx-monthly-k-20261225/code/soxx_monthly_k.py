"""Monthly SOXX fixed-K identification. Lab only. Uses the existing observed-cap evaluator."""
import io,csv,json,sys,subprocess,os,tempfile
from pathlib import Path
import numpy as np
from tools.soxs_template import soxx_margin_k_cap as cap
s,core,share=cap.s,cap.core,cap.replay
ROOT=s.ROOT.with_name("soxx-k-monthly_20261225")
VER="1.0.0"
CUTS={"recent":["2016-12","2026-11"],"decade":["2016-01","2025-12"],
      "earlier":["2002-01","2015-12"],"complete":["2002-01","2026-11"]}
SEED=20261225
TAIL=np.array([50,60,75,100,150,200,300,500,750,1000,2500,5000,10000,100000])*100
def save(name,rows):
    buf=io.StringIO(newline="")
    wr=csv.DictWriter(buf,list(dict.fromkeys(k for row in rows for k in row)))
    wr.writeheader()
    wr.writerows(rows)
    s.atomic_write(ROOT/name,buf.getvalue().encode("utf-8-sig"))
def month_windows(m):
    dates=m[0]
    out={}
    for month in sorted({d[:7] for d in dates if d>="2002-01-01"}):
        ix=[i for i,d in enumerate(dates) if d.startswith(month)]
        out[month]=s.window(m,dates[ix[0]-1],dates[ix[-1]])
    assert len(out)==300 and list(out)[-1]=="2026-12"
    return out
def fixed():
    axis=np.r_[-TAIL[::-1],np.arange(-4000,4001,25),TAIL]
    return np.unique(np.vstack([s.grid(-1000,1000,10),np.column_stack([np.repeat(axis,len(axis)),np.tile(axis,len(axis))])]),axis=0)
def common():
    axis=np.r_[np.array([-10000,-5000,-4000,-3000,-2000,-1500]),np.arange(-1000,1001,50),np.array([1500,2000,3000,4000,5000,10000])]
    return np.column_stack([np.repeat(axis,len(axis)),np.tile(axis,len(axis))])
def key(p):
    return p[:,0].astype(np.int64)*30000000+p[:,1]
def freeze(m,months):
    src={d.name:core.previous.b.audit.verify(d) for d in (s.ROOT,core.ROOT,share.OUT,cap.ROOT)}
    assert src[cap.ROOT.name]=="a2ce0b80340adb4d1f6fe4039cab5aef684d410ab3d61ccb2cc9f4f47e4b284d"
    base=json.loads((cap.ROOT/"protocol.json").read_bytes())
    spec=dict(strategy_id="SOXX-K-MONTH",strategy_version=VER,orders_enabled=False,windows=CUTS,
        data_visibility=dict(parents=src,mode="consumed_history",SOXX_raw=m[-1],go=s.sha(cap.GO),runner=s.sha(Path(__file__))),
        baseline=s.BASE,execution=base["execution"],capital=base["capital"],costs=base["costs"],
        variants="SOXX-M3-buys-U{up:+.2f}-D{down:+.2f}@1.0.0 identical to earlier pure K rule. SOXX-PREV-MONTH-{variant}@1.0.0 continuous signal-date rule.",
        parameters=dict(periods={k:[w[0][0],w[0][-1]] for k,w in months.items()},partial="2026-12 excluded from tests",
          support="Prior screening: 120 complete recent months, median 21 bars and 11/9 up/down signal days, min 5/2. 168 complete earlier months. Monthly maximum is a retrospective diagnostic, not live K.",
          grid="Signed [-10,10] by .10 UNION [-40,40] by .25 plus tail coordinates. 3 refinement passes +/-5 ticks around 3 top separated seeds for each of joint, no-flat and bounded, tick drops by 5x with floor .01. No adaptive reruns.",
          tail=TAIL/100,selection="Max net wealth with main costs, no observed breach, reset to inherited 1x position at previous month's last close. First in-month close generates order. Use least L1 |K|, |up|, signed lexicographic on 1e-11 ties. Alternative no complete sale, +/-10, high-cost reoptimization. Fractional shares, zero positive interest, no entry or liquidation fees at endpoints.",
          near="Diagnostic fixed common grid 53x53. Jaccard overlap of feasible terminal returns within 0.5 percentage point of common-grid month winner. Also .25/1 pp. Exact ties and near counts on searched set. Monthly pairs are not stitched to claim profits.",
          placebo="9999 permutations of whole months without replacement, seed 20261225. Adjacent Spearman up/down and mean exposure (two-sided), joint direction match, Jaccard .5pp, eligible transfer beating hold (one-sided). Holm over these six recent tests. Earlier/other windows, within-year reshuffle, lags 2/3/6/12, sensitivity arms descriptive only.",
          controls="Full previous contender x target month matrix pure K independent restarts. Invalid transfer never counted as success. Prev month sign fixed as of first new close. No-reset carry: old close order filled before new close; first excess fails; untraded cash remains. Costs, half, delay. No future re-screen, no promotion.",
          stopping="Fixed family, retain failed gates. Dependence may reflect volatility or liquidation plateaus."),
        scoring="Parameter continuity plus economically usable out-of-month performance, verified separately. No fresh forward evidence.")
    return spec

def fit_month(exe,w,grid,panel_ix):
    p=grid
    v=cap.screen(exe,w,p)
    panel=v[panel_ix,0].copy()
    more=[]
    for level in range(1,4):
        if not level>1:
            radius=np.max(abs(p),axis=1)
        pieces=[]
        valid=v[:,2]==0
        for eligible in (valid,valid&(v[:,3]==0),valid&(radius<=1000)):
            for _ in range(3):
                j=s.best(p,v[:,0],eligible)
                if j is None:break
                center=p[j]
                scale=np.maximum(25,np.ceil((abs(center)-3000)/3)).astype(int)
                step=np.maximum(1,np.ceil(scale/(5**level))).astype(int)
                pieces.append(center+s.grid(-5,5,1)*step)
                eligible=eligible&(np.max(abs(p-center)/scale,axis=1)>1)
        extra=np.unique(np.clip(np.vstack(pieces),-10000000,10000000),axis=0)
        more.append(extra)
        p=np.vstack((p,extra))
        radius=np.r_[radius,abs(extra).max(1)]
        v=np.vstack([v,cap.screen(exe,w,extra)])
    extra=np.unique(np.vstack(more),axis=0)
    extra=extra[~np.isin(key(extra),key(grid))]
    p=np.vstack([grid,extra])
    v=np.vstack([v[:len(grid)],cap.screen(exe,w,extra)])
    stress=cap.screen(exe,w,p,*core.TERMS["stress"])
    valid=v[:,2]==0
    masks={"best":valid,"no_flat":valid&(v[:,3]==0),"bound10":valid&(abs(p).max(1)<=1000),"stress":stress[:,2]==0}
    results={}
    for name,eligible in masks.items():
        vals=stress if name=="stress" else v
        j=s.best(p,vals[:,0],eligible)
        u,d=p[j]/100.
        fees=core.TERMS["stress" if name=="stress" else "main"]
        result=share.run(w,u,d,"buys",*fees)
        peak,breach=cap.marks(result)
        assert not breach and not result[1]
        stats=share.summary(w,result)
        np.testing.assert_allclose([stats["ending"],stats["drawdown"],peak,result[2]],vals[j,[0,1,4,3]],atol=1.e-9,rtol=1.e-7)
        equal=eligible&(abs(vals[:,0]-vals[j,0])<=1.e-11)
        close=eligible&(vals[:,0]>=vals[j,0]-.005-1.e-11)
        results[name]=dict(ku=u,kd=d,version=core.label(u,d,"buys"),peak_multiple=peak,grid=len(p),eligible=int(eligible.sum()),
                    ties=int(equal.sum()),near=int(close.sum()),near_u_min=p[close,0].min()/100,near_u_max=p[close,0].max()/100,
                    near_d_min=p[close,1].min()/100,near_d_max=p[close,1].max()/100,**stats)
    return results,extra,panel

def run():
    ROOT.mkdir(exist_ok=True)
    with s.catalog.catalog_lock(ROOT):
        if (ROOT/"results.json").exists():
            print(core.previous.b.audit.verify(ROOT))
            return
        assert not (ROOT/"failed_run.json").exists()
        m=s.data()
        months=month_windows(m)
        spec=freeze(m,months)
        panel=common()
        grid=fixed()
        ix=np.searchsorted(key(grid),key(panel))
        np.testing.assert_array_equal(grid[ix],panel)
        assert len(panel)==53**2
        s.write_frozen(ROOT/"protocol.json",s.clean(spec))
        print("frozen",s.sha(ROOT/"protocol.json"),len(grid),flush=True)
        try:
            results=[]
            ref={}
            values=[]
            with tempfile.TemporaryDirectory() as tmp:
                exe=Path(tmp)/("screen.exe" if os.name=="nt" else "screen")
                subprocess.run(["go","build","-o",str(exe),str(cap.GO)],check=True,env=dict(os.environ,GOPROXY="off",GOSUMDB="off"))
                for name,w in months.items():
                    ds,c,o,l=w
                    r=np.diff(c)/c[:-1]
                    y,add,sample=fit_month(exe,w,grid,ix)
                    ref[name]=add.astype(np.int32)
                    values.append(sample)
                    stock=share.summary(w,share.run(w,0.,0.,"buys"))
                    for arm,v in y.items():
                        results.append(dict(month=name,arm=arm,start=ds[0],end=ds[-1],signals_up=int(sum(r[:-1]>0)),signals_down=int(sum(r[:-1]<0)),
                            hold=stock["total"],hold_dd=stock["drawdown"],**v))
                    if name[-2:]=="12":print(name,flush=True)
                months_all=list(months)
                pairs=np.rint(np.array([[q["ku"],q["kd"]] for q in results if q["arm"]=="best"])*100).astype(int)
                matrix=np.stack([cap.screen(exe,w,pairs) for w in months.values()])
            core.writer.save(ROOT,"monthly.csv",results)
            core.writer.store(ROOT/"panels.npz",grid=grid.astype(np.int32),panel=panel.astype(np.int32),months=np.array(months_all),
                        transfer=matrix,values=np.array(values),**ref)
            core.writer.finish(ROOT,dict(months=len(months),pairs=sum(q["grid"] for q in results if q["arm"]=="best"),
                              panel=len(panel),alternatives=len(results)),code=s.sha(Path(__file__)))
            print(core.previous.b.audit.verify(ROOT))
        except Exception as exc:
            if not (ROOT/"results.json").exists():
                s.write_frozen(ROOT/"failed_run.json",dict(strategy_id=spec["strategy_id"],strategy_version=VER,error=str(exc)[:550]))
            raise
if __name__=="__main__":
    run()
