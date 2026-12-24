"""SOXX only. Fixed signed K, 100% initial holding, 3x maximum, ruin at zero equity."""
import json,io,csv,tempfile,subprocess,struct,os,sys
from pathlib import Path
import numpy as np
from tools.soxs_template import soxx_fixed_k_audit as previous
from tools.soxs_template import z6_k84_r3 as writer

s=previous.s
ROOT=s.ROOT.with_name("soxx-3x-zero_20261225")
GO=Path(__file__).with_name("soxx_margin_eval")/"main.go"
VER="1.0.0"
CAP=3.
TERMS={"main":(.001,.05),"stress":(.003,.08)}
RULES=["strict","buys"]
def label(u,d,rule):
    return f"SOXX-M3-{rule}-U{u:+.2f}-D{d:+.2f}@{VER}"
def save(file,rows):
    stream=io.StringIO(newline="")
    w=csv.DictWriter(stream,list(dict.fromkeys(k for q in rows for k in q)))
    w.writeheader()
    w.writerows(rows)
    s.atomic_write(ROOT/file,stream.getvalue().encode("utf-8-sig"))
def freeze(m):
    base=s.frozen(m)
    parents=[previous.b.audit.verify(p) for p in (s.ROOT,previous.b.ROOT,previous.OUT)]
    assert parents==["f68fb9edbfaf7a6fca6fe55ddb5596cd26d863fa14959051f0c5bc587feeee87","3b28891c8865aeb2e36bfca3cc03510c2ec580184c19bc845fe5c4fb83d3fcc4","784e70311762856ce6d79d69911841e58f370045fe807875cfcc831b922e5913"]
    return dict(strategy_id="SOXX-M3-ZERO",strategy_version=VER,orders_enabled=False,
         variants={"pair":"SOXX-M3-{strict|buys}-U{up:+.2f}-D{down:+.2f}@1.0.0. Preassigned by signed integer hundredth coordinates. Same ID on rerun.",
                   "walk":"SOXX-M3-{strict|buys}-PREV@1.0.0","matched":"SOXX-M3-{strict|buys}-MATCH-{period}@1.0.0"},
         baseline=[s.BASE,"prior unfinanced period winners"],windows=base["windows"],
         capital=dict(initial=s.CASH,initial_weight=1,cap=CAP,liquidation_equity=0,short=False,positive_cash_interest=0),
         costs=TERMS,execution="Carry shares. Signal at close; next session open. Debit prior close debt ACT/365 before gap check. Zero or negative net worth at open before order or at intraday low after order means terminal ruin and zero remaining equity, no subsequent trades. No margin-ratio liquidation. Post-cost 3x opening cap requires any excess above 3x to be reduced in strict. Buys-only diagnostic permits passive overrun and never increases inventory while above cap.",
         data_visibility=dict(parents=parents,raw=base["data_visibility"]["SOXX_raw"],mode="consumed_history",
            python=s.sha(Path(__file__)),go=s.sha(GO),base=s.sha(Path(s.__file__))),
         hypothesis="Borrowing can restore inventory after a decline but negative drift, interest and leverage can wipe out compounding. Reject a claim of stable improvement if costs, timing, held-out calendar or neighborhood checks fail.",
         parameters=dict(support=base["parameters"]["support"],signal=base["parameters"]["signal"],
            grid="Reuse all historical signed pairs per window. Both rules search same domain. Include 0, unit K, absolute <=10 and <=40, large-response cash-limited tails. Four passes: best and best no-flat per policy and best constrained +/-10 and +/-40; top three separated seeds each, spacing max(.25,(abs(k)-30)/3), local +/-6 steps with step=max(.01,ceil(100*spacing/5^pass)/100). No repeats by design after unique. Budget 15 windows, no subsequent search.",
            selection="Max terminal equity main costs among survivors. Within 1e-11 tie choose smallest L1 then |up| then lexicographic. Also report nonnegative, restricted and no-flat. Absorbing voluntary sale is not liquidation.",
            tests="Both costs, isolated higher financing, extra session, 50% requested fills subject to hard cap, 1x/2x same K, one-side only, matching average exposure ex-post, +/-1% and 5%, annual removal. Locked 2016-20 to 2021+, previous-year next-year transfers and continuous account. Simulated zero threshold check not counted as history."),
         scoring="Historical net CAGR or same-period net return. Exclude ruin and report counts. No claim of global maximum, independent validation or trade authorization.")

def engine(exe,w,pairs,fee=.001,apr=.05,cap=3.):
    ds,c,o,l=w
    delta=np.diff(np.array(ds,dtype="datetime64[D]")).astype(float)
    v=np.column_stack([o[1:]/c[:-1],c[1:]/o[1:],l[1:]/o[1:],delta*apr/365,
                       np.r_[0.,np.diff(c[:-1])/c[1:-1]]])
    payload=struct.pack("<IIdd",len(v),len(pairs),fee,cap)+v.astype("<f8").tobytes()+(np.asarray(pairs,dtype="<f8")/100).tobytes()
    raw=subprocess.run([str(exe)],input=payload,check=True,stdout=subprocess.PIPE).stdout
    a=np.frombuffer(raw,dtype="<f8").reshape(len(pairs),2,6)
    assert np.isfinite(a).all() and a[:,0,4].max()<=cap+1.e-8
    return a
def selections(p,z):
    ok=z[:,2]==0
    limits=np.max(abs(p),axis=1)
    return {"best":ok,"surviving_position":ok&(z[:,3]==0),"bound10":ok&(limits<=1000),"bound40":ok&(limits<=4000),"positive":ok&(p.min(1)>=0)}

def search(exe,w,base):
    p=base[:,:2].astype(np.int64)
    v=engine(exe,w,p)
    for ix in range(1,5):
        add=[]
        for j in range(2):
            z=v[:,j,:]
            for name,mask in selections(p,z).items():
                for _ in range(3):
                    i=s.best(p,z[:,0],mask)
                    if i is None:break
                    center=p[i]
                    width=np.maximum(25,np.ceil((abs(center)-3000)/3)).astype(int)
                    jump=np.maximum(1,np.ceil(width/(5**ix)).astype(int))
                    add.append(center+s.grid(-6,6,1)*jump)
                    mask=mask&(np.max(abs(p-center)/width,axis=1)>1.)
        more=np.unique(np.clip(np.vstack(add),-10000000,10000000),axis=0)
        p=np.vstack([p,more])
        v=np.concatenate([v,engine(exe,w,more)])
    p,take=np.unique(p,axis=0,return_index=True)
    v=v[take]
    out={}
    for j,rule in enumerate(RULES):
        z=v[:,j]
        best={name:s.best(p,z[:,0],mask) for name,mask in selections(p,z).items()}
        out[rule]=dict(indices=best,parameters={k:p[i]/100. for k,i in best.items()},total=len(p),ruined=int((z[:,2]>0).sum()),
                      exited=int((z[:,3]>0).sum()),over3=int((z[:,4]>3+1.e-9).sum()))
    return p,v,out

def check_engine(exe,m):
    w=s.window(m,*m[4]["trailing10"])
    anchor=np.array([[0,0],[635,11554],[-2185,-858],[127,1000],[450,900]])
    one=engine(exe,w,anchor,cap=1.)
    for (u,d),y in zip(anchor/100.,one):
        a=s.path(w,u,d,.001)
        np.testing.assert_allclose(y[:,0],a[-1,0],rtol=1.e-9)
    # Deterministic tests: 50% rise -> target at the cap. Then instant 1/3 drawdown.
    ds=["2025-01-0"+str(i) for i in range(1,5)]
    price=np.array([2.,3.,3.,3.])
    def fixture(gap,minimum):
        op=np.array([2.,3.,3.,gap])
        low=np.array([2.,3.,3.,minimum])
        return engine(exe,(ds,price,op,low),np.array([[-600,0]]),0.,0.)[0]
    assert (fixture(2.,2.)[:,2]==3).all()
    assert (fixture(3.,2.)[:,2]==3).all()
    assert (fixture(3.,2.001)[:,2]==0).all()
    assert (fixture(3.,1.9)[:,2]==3).all()
    assert fixture(2.5,2.5)[0,4]<=3. and fixture(2.5,2.5)[1,4]>3.

def main():
    ROOT.mkdir(exist_ok=True)
    with s.catalog.catalog_lock(ROOT):
        if (ROOT/"results.json").exists():
            print(previous.b.audit.verify(ROOT))
            return
        assert not (ROOT/"failed_run.json").exists()
        m=s.data()
        spec=freeze(m)
        with tempfile.TemporaryDirectory() as tmp:
            exe=Path(tmp)/("eval.exe" if os.name=="nt" else "eval")
            subprocess.run(["go","build","-o",str(exe),str(GO)],check=True,env=dict(os.environ,GOPROXY="off",GOSUMDB="off"))
            check_engine(exe,m)
            print("cash and insolvency fixtures pass",flush=True)
            if "--preflight" in sys.argv:return
            s.write_frozen(ROOT/"protocol.json",s.clean(spec))
            print("frozen",s.sha(ROOT/"protocol.json"),flush=True)
            try:
                store={}
                results={}
                with np.load(previous.b.ROOT/"grid.npz") as base:
                    for name,(start,end) in m[4].items():
                        p,z,result=search(exe,s.window(m,start,end),base[name])
                        store[name+"-pairs"]=p.astype(np.int32)
                        store[name+"-results"]=z
                        results[name]=result
                        print(name,len(p),[(key,value["parameters"]["best"].tolist(),value["ruined"]) for key,value in result.items()],flush=True)
                writer.store(ROOT/"grid.npz",**store)
                writer.finish(ROOT,s.clean(results),code=s.sha(Path(__file__)))
                print(previous.b.audit.verify(ROOT))
            except Exception as exc:
                s.write_frozen(ROOT/"failed_run.json",dict(strategy_id=spec["strategy_id"],strategy_version=VER,error=str(exc)[:350]))
                raise
if __name__=="__main__":
    main()
