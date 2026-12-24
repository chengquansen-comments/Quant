"""No extra order. Post-hoc 3x exposure eligibility screen on the pure K paths."""
import os,json,struct,subprocess,tempfile
import numpy as np
from pathlib import Path
from tools.soxs_template import soxx_margin_k_replay as replay
core=replay.core
s=core.s
ROOT=s.ROOT.with_name("soxx-3x-observed-cap_20261225")
GO=Path(__file__).with_name("soxx_cap_check")/"main.go"
VER="1.0.0"

def screen(exe,w,pairs,fee=.001,apr=.05):
    ds,c,o,l=w
    gaps=np.diff(np.array(ds,dtype="datetime64[D]")).astype(float)
    bars=np.column_stack([o[1:]/c[:-1],c[1:]/o[1:],l[1:]/o[1:],gaps*apr/365,np.r_[0.,np.diff(c[:-1])/c[1:-1]]])
    packet=struct.pack("<IIdd",len(bars),len(pairs),fee,3.)+bars.astype("<f8").tobytes()+(pairs.astype("<f8")/100).tobytes()
    return np.frombuffer(subprocess.run([str(exe)],input=packet,check=True,stdout=subprocess.PIPE).stdout,dtype="<f8").reshape(-1,6)

def search(exe,w,p):
    v=screen(exe,w,p)
    for step in (5,1):
        pieces=[]
        for mask in (v[:,2]==0,(v[:,2]==0)&(v[:,3]==0),(v[:,2]==0)&(p.min(1)>=0)):
            for _ in range(6):
                i=s.best(p,v[:,0],mask)
                if i is None:break
                pieces.append(p[i]+s.grid(-6,6,1)*step)
                mask=mask&(np.max(abs(p-p[i]),axis=1)>step*4)
        add=np.unique(np.clip(np.vstack(pieces),-10000000,10000000),axis=0)
        p=np.vstack([p,add])
        v=np.vstack([v,screen(exe,w,add)])
    p,take=np.unique(p,axis=0,return_index=True)
    v=v[take]
    safe=v[:,2]==0
    further=screen(exe,w,p,*core.TERMS["stress"])
    candidates={"best":safe,"nonnegative":safe&(p.min(1)>=0),"no_flat":safe&(v[:,3]==0),"eligible_both":safe&(further[:,2]==0)}
    choice={name:s.best(p,v[:,0],ok) for name,ok in candidates.items()}
    return p,v,further,dict(picks=choice,total=len(p),eligible=int(safe.sum()),pairs={k:p[i]/100 for k,i in choice.items()})

def marks(y):
    a=y[0]
    if y[1]:
        return None,y[1]
    pre=(a[1:,18]-a[1:,7])/a[1:,17]
    floor=(a[1:,11]-a[1:,2])/a[1:,11]
    path=np.maximum.reduce((pre,floor,a[1:,14],a[1:,1]))
    bad=np.flatnonzero(path>3.+1.e-9)
    return max(1.,float(path.max())),int(bad[0]+1) if len(bad) else 0

def run():
    ROOT.mkdir(exist_ok=True)
    with s.catalog.catalog_lock(ROOT):
        if (ROOT/"results.json").exists():
            print(core.previous.b.audit.verify(ROOT))
            return
        assert not (ROOT/"failed_run.json").exists()
        source=[core.previous.b.audit.verify(d) for d in (core.ROOT,replay.OUT)]
        assert source==["b9a1895dd24bee80db5f99afe2ad2eb3ad7802c26dc32f2991c1a2297c63846f","6d0d12ce467ac00433d8bcc85314067deeea55e7301934234a6a3287d9b6da1d"]
        m=s.data()
        orig=json.loads((core.ROOT/"protocol.json").read_bytes())
        spec=dict(strategy_id="SOXX-M3-OBSERVED",strategy_version=VER,orders_enabled=False,source=source,
            python=s.sha(Path(__file__)),go=s.sha(GO),variants="SOXX-M3-buys-U{signed .2f}-D{signed .2f}@1.0.0. No new trades. POST-HOC screening only.",
            **{k:orig[k] for k in ("windows","capital","costs","data_visibility","baseline")},
            execution="Only pure K orders, borrowing constrained at opening fill, no forced deleveraging. Screen ex post on every observed pretrade open, posttrade open, daily low and close. Limit 3x plus 1e-9 numerical tolerance. Never feed low or future events into a trading order. Zero-equity stop as before.",
            scoring="After opening drift observed: search prior complete candidate list plus exactly two 13x13 passes .05 and .01 on six separated leaders in full, nonnegative and no-exit subsets. Best main cost terminal wealth passing historical limit; report both-cost eligibility. Stress and prior transfer breaches not corrected or discarded.")
        s.write_frozen(ROOT/"protocol.json",s.clean(spec))
        print("frozen",s.sha(ROOT/"protocol.json"),flush=True)
        try:
            output={}
            arrays={}
            rows=[]
            sensitivity=[]
            def record(method,u,d,case,terms,**args):
                sim=replay.run(w,u,d,"buys",*terms,**args)
                peak,day=marks(sim)
                summary=replay.summary(w,sim)
                rows.append(dict(period=name,arm=method,ku=u,kd=d,scenario=case,
                   version=core.label(u,d,"buys") if "sched" not in args else "SOXX-M3-PREV-OBS@1.0.0",
                   observed_peak=peak,breach=w[0][day] if day else "",**summary))
                arrays[f"{name}-{method}-{case}"]=sim[0][:,[0,1,2,3,4,5,6,7,11,13,14,15,17,18]]
                return peak,day,summary
            with tempfile.TemporaryDirectory() as tmp, np.load(core.ROOT/"grid.npz") as g:
                exe=Path(tmp)/("cap.exe" if os.name=="nt" else "cap")
                subprocess.run(["go","build","-o",str(exe),str(GO)],check=True,env=dict(os.environ,GOPROXY="off",GOSUMDB="off"))
                for name,span in m[4].items():
                    w=s.window(m,*span)
                    p,v,stress,sel=search(exe,w,g[name+"-pairs"].astype(int))
                    output[name]=sel
                    arrays[name+"-pairs"]=p.astype(np.int32)
                    for method,(u,d) in sel["pairs"].items():
                        for c,terms in core.TERMS.items():
                            peak,day,summary=record(method,u,d,c,terms)
                            z=(v if c=="main" else stress)[sel["picks"][method]]
                            if not day:
                                np.testing.assert_allclose([summary["ending"],summary["drawdown"],peak],[z[0],z[1],z[4]],rtol=1.e-7,atol=1.e-8)
                            assert (day==0)==(z[2]==0)
                            if c=="main":assert not day
                    u,d=sel['pairs']['best']
                    print(name,float(u),float(d),round(v[sel['picks']['best'],0],5),sel["eligible"],flush=True)
                    for scenario,extra in (("delay",dict(lag=2)),("half",dict(fraction=.5)),("funding8",{})):
                        record("best",u,d,scenario,(.001,.08) if scenario=="funding8" else core.TERMS["main"],**extra)
                    if name.isdigit() and int(name)>2016:
                        record("previous",*output[str(int(name)-1)]["pairs"]["best"],"main",core.TERMS["main"])
                    if name in ("trailing10","full10"):
                        for change in (-5,-1,1,5):
                            for key,ku,kd in [("up",round(u*(1+change/100),2),d),("down",u,round(d*(1+change/100),2))]:
                                trial=replay.run(w,ku,kd,"buys")
                                peak,day=marks(trial)
                                sensitivity.append(dict(period=name,side=key,percent=change,ku=ku,kd=kd,version=core.label(ku,kd,"buys"),
                                      observed_peak=peak,breach=w[0][day] if day else "",**replay.summary(w,trial)))
                        for year in sorted(set(t[:4] for t in w[0][1:])):
                            record("best",u,d,"omit"+year,core.TERMS["main"],omit=year)
            for name,start in (("walk","2016-12-30"),("locked","2020-12-31")):
                w=s.window(m,start,m[0][-1])
                for c,terms in core.TERMS.items():
                    if name=="locked":
                        record("transfer",*output["train"]["pairs"]["best"],c,terms)
                    else:
                        record("transfer",0.,0.,c,terms,sched={str(y):output[str(y-1)]["pairs"]["best"] for y in range(2017,2027)})
            core.writer.store(ROOT/"cap.npz",**arrays)
            core.writer.save(ROOT,"metrics.csv",rows)
            core.writer.save(ROOT,"sensitivity.csv",sensitivity)
            core.writer.finish(ROOT,s.clean(output),code=s.sha(Path(__file__)))
            print(core.previous.b.audit.verify(ROOT))
        except Exception as exc:
            if not (ROOT/"results.json").exists():
                s.write_frozen(ROOT/"failed_run.json",dict(strategy_id=spec["strategy_id"],strategy_version=VER,error=str(exc)[:350]))
            raise
if __name__=="__main__":
    run()
