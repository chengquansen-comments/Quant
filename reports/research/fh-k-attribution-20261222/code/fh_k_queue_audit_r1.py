"""Post-hoc, paired state transplant. This is not an actionable timing rule."""
from pathlib import Path
from types import SimpleNamespace
import json
import numpy as np
from tools.soxs_template import fh_k_attribution as f
from tools.soxs_template.fh_k_attribution_read import PUB

r,ki,clone=f.r,f.ki,f.clone
OUT=f.OUT.with_name("fh-k-queue-audit-r1_20261222")
VERSION="1.0.1"
ARMS=["parent","half_L","parent_pulse_queue","half_L_parent_queue"]
save=clone(r.write_csv,ROOT=OUT)

def switch(sig,c,w,at,donor,pulse):
    # Set queue only AFTER order calculation. No current fill can change.
    def ledger(data,control,ten,plan,*args,**kwargs):
        i=-1
        def update(state,*inputs):
            nonlocal i
            i+=1
            order=plan(state,*inputs)
            if i==at:
                equity=inputs[4]
                state["pending"]=donor*equity
            return order
        return r.short.ledger(data,control,ten,update,*args,**kwargs)
    short=SimpleNamespace(**(vars(r.short)|dict(ledger=ledger)))
    engine=clone(ki.soxs,r=SimpleNamespace(short=short))
    trial=clone(f.simulate,ki=SimpleNamespace(**(vars(ki)|dict(soxs=engine))))
    return trial(f.BOOK,"flat",c,sig,w,trace=True,pulse=pulse,mode="normal",level=1.,omit=None,against="parent")

def run():
    sig=f.prepare()
    events=r.short.read(f.OUT/"events.csv")
    pulse_data=r.short.read(PUB/"pulse.csv")
    assert len(events)==124 and len(pulse_data)==6*len(events)
    all_rows=[]
    differences=[]
    curves={}
    tapes=[]
    for c in f.COSTS:
        for w,period in [("all","early"),("test","primary")]:
            parent=f.simulate(f.BOOK,"parent",c,sig,w,trace=True)
            offset=len(sig[1].days)-len(parent["nav"])
            end=len(parent["nav"]) if w=="test" else sig[1].days.index(r.START)
            for event in events:
                if event["period"]!=period or event["cost"]!=c:
                    continue
                t=int(event["origin"])-offset
                seq=[q for q in pulse_data if q["cost"]==c and q["signal"]==event["signal"]]
                assert len(seq)==6
                step=next((int(q["step"]) for q in seq if (q["ref"]=="boundary")!=(q["pulse"]=="boundary")),None)
                all_rows.append(dict(cost=c,signal=event["signal"],period=period,divergence=step,pulse6=event["pulse6"]))
                if step is None:
                    continue
                pulse=f.simulate(f.BOOK,"flat",c,sig,w,trace=True,pulse=t)
                at=t+step-1
                p,q=[z["trace"][at]["queue"]/z["nav"][at] for z in (parent,pulse)]
                parent_q=switch(sig,c,w,at,q,-1)
                pulse_p=switch(sig,c,w,at,p,t)
                for before,after,h in [(parent,parent_q,q),(pulse,pulse_p,p)]:
                    np.testing.assert_array_equal(before["nav"][:at+2],after["nav"][:at+2])
                    assert before["trace"][at]["trade"]==after["trace"][at]["trade"]
                    np.testing.assert_allclose(after["trace"][at]["queue"]/after["nav"][at],h,atol=1.e-14)
                    ki.check_tape(f.BOOK,after,sig[1].days[offset:])
                z=np.column_stack([v["nav"][t:end] for v in (parent,pulse,parent_q,pulse_p)])
                gap=np.log(z/z[:,:1])*1.e4
                name=c+"_"+event["signal"]
                curves[name]=z/z[0,0]
                np.testing.assert_allclose(gap[6,1],float(event["pulse6"]),atol=1.e-9)
                for i in range(7):
                    tapes.append(dict(case=name,day=sig[1].days[t+i+offset],step=i,**dict(zip(ARMS,gap[i]))))
                for i,when in [(6,"t6"),(-1,"end")]:
                    _,v,u,w2=gap[i]
                    # Split interaction equally: two allocation orders for the state change.
                    queue=.5*(u+v-w2)
                    differences.append(dict(case=name,horizon=when,cross=seq[step-1]["date"],
                        pulse=v,parent_receives=u,pulse_restored=w2,queue_effect=queue,remainder=v-queue))
    save("screen.csv",all_rows)
    save("transplants.csv",differences)
    save("six_days.csv",tapes)
    r.short.store(OUT/"transplants.npz",**curves)
    return dict(screened=len(events),cases=len(curves),comparisons=differences)

def main():
    OUT.mkdir(exist_ok=True)
    with r.catalog.catalog_lock(OUT):
        if (OUT/"results.json").exists():
            print(r.parent.verify(OUT))
            return
        assert not (OUT/"failed_run.json").exists()
        parent=r.parent.verify(f.OUT)
        assert parent=="e4a97220211862780846724f90f7b6f4f7a8856836c7125959283ccd78f9b027"
        p=json.loads((f.OUT/"protocol.json").read_bytes())
        settings={k:p[k] for k in ("capital","costs","windows","execution")}
        protocol=dict(strategy_id="FH-K-QUEUE-AUDIT",strategy_version=VERSION,orders_enabled=False,
           variants=["FH-KQ-"+k+"@"+VERSION for k in ARMS],baseline=r.short.dynamic,
           data_visibility=dict(mode="consumed_history_posthoc",source=parent,diagnostic=r.parent.sha(PUB/"pulse.csv"),code=r.parent.sha(Path(__file__))),
           parameters=dict(correction="v1.0.0 failed before first exchange because cloned keyword-only defaults were missing. Supply the original defaults explicitly. No research changes.",scope="All 124 cost/event pairs; first asymmetric boundary clip during steps 1..6. No other events or thresholds.",
             intervention="Exchange pending absolute shares scaled by recipient to donor pre-trade equity after fixing order. Keep other state. Half-L pulse only on t. Same engine to early or primary end."),
           scoring="log difference vs parent in bp at t+6 close and period end. Both swap directions, average of orders. Diagnostic only; cannot be deployed. No retuning.",**settings)
        r.write_frozen(OUT/"protocol.json",r.clean(protocol))
        print("frozen",r.parent.sha(OUT/"protocol.json"),flush=True)
        try:
            value=run()
            r.short.finish(OUT,r.clean(value),r.parent.sha(Path(__file__)))
            print(r.parent.verify(OUT))
        except Exception as exc:
            if not (OUT/"results.json").exists():
                r.write_frozen(OUT/"failed_run.json",dict(strategy_id=protocol["strategy_id"],strategy_version=VERSION,error=str(exc)[:400]))
            raise
if __name__=="__main__":
    main()
