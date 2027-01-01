"""MS275E: reconstruct the 63-observation centre and D06 demand from closed market data."""
from datetime import date, timedelta
import inspect
import numpy as np

from .z8_ms275e_inputs import (rv, reg, check, read_json, digest, write_frozen,
                               market, day_now, reserve, ID)
from . import z8_muq_model as model, z8_jms112_rules as panel_rules, z8_jms117_rules as demand


def compute(day):
    from . import z8_jms117_reduce as j
    from .z8_ms185em_handoff import marks
    from .z8_ms185em_kernel import signals
    # Reuse the BTC and member market replay, including both frozen prefix checks.
    src = inspect.getsource(market.crypto)
    check(src.count("    frames = jf.frames") == 1, "行情接口变更")
    src = src.split("    frames = jf.frames")[0]+"    return tape,floors,members,out\n"
    ns = dict(vars(market))
    exec(src, ns)
    tape, floors, members, raw = ns["crypto"](day)
    daily = market.jf.daily_dir(day)
    goals = read_json(daily/"main.json")["goals"]
    hist = reg.SOURCE/"00-input"
    check(digest(hist/"main.npz") == read_json(hist/"results.json")["artifacts_sha256"]["main.npz"], "申请源不符")
    f = j.load(hist/"main.npz")
    w, unit, stamps = j.context("main")
    np.testing.assert_array_equal(w, f["base"])
    ref, panel, ok = j.panel("main")
    check(j.config("D06") == (0,9,("energy",)), "D06 配置不符")
    frames = market.jf.frames(day)["main"]
    tail = [t for t in frames if t["day"] >= j.dates[-1]]
    check([a["day"] for a in tail] == list(rv.clock.model.x.PH.F.schedule(j.dates[-1],day)), "申请期不连续")
    new, capacity, added = [], [], []
    for frame in tail:
        d = frame["cut"]
        check(d == frame["day"] and d in raw and d in goals, "日切缺口")
        scales = np.array([float(frame["scale"+s]) for s in "BESH"])
        parent = np.array([float(frame["base"+s]) for s in "BESH"])
        g = np.array([goals[d][s] for s in rv.account.ASSETS[:4]])
        check(g.sum() > 0, "需单独核实资金倍率")
        multiple = parent.sum()/g.sum()
        np.testing.assert_allclose(parent, g*multiple, atol=1e-10, rtol=0)
        base = raw[d]*np.r_[scales[0], np.repeat(min(scales[1:]),3)]*multiple
        if d == stamps[-1]:
            np.testing.assert_allclose(base,w[-1],rtol=0,atol=1e-11)
            np.testing.assert_allclose(scales[0]*multiple,unit[-1],rtol=0,atol=1e-11)
        else:
            new.append(base)
            capacity.append(scales[0]*multiple)
            added.append(d)
    check(added[-1] == day, "行情未到日线")
    full = stamps+added
    px = [{t[0]:t[1] for t in group} for group in members]
    signs = panel_rules.indicators(tape,floors,members,j.inputs()[3],day)
    n=64
    r,z,v = panel_rules.panel(full[-n-len(added):],signs)
    for a,b in [(ref,r),(panel,z),(ok,v)]:
        np.testing.assert_allclose(a[-n:],b[:n],rtol=0,atol=1.e-10)
    P = tuple(np.concatenate([a,b[n:]]) for a,b in [(ref,r),(panel,z),(ok,v)])
    w = np.vstack([w,new])
    d06,_ = demand.generate(P,w,np.r_[unit,capacity],*j.config("D06"))
    np.testing.assert_allclose(d06[:len(stamps)],f["demand"],rtol=0,atol=1.e-10)
    dates = full[-64:]
    votes=[]
    for dt0 in dates:
        days=[str(date.fromisoformat(dt0)-timedelta(days=m)) for m in range(63,-1,-1)]
        price=np.array([[a[t] for a in px] for t in days])
        check(price.min()>0,"币种覆盖缺口")
        ret=np.diff(np.log(price),axis=0)
        diag=np.mean(np.minimum(ret,0.)**2,axis=0)
        eff=np.stack([ret[-n:].sum(0)/np.maximum(1.e-14,abs(ret[-n:]).sum(0)) for n in (5,20,60)],axis=1)
        signs,_=model.factors(eff)
        votes.append(float(signs.mean(1).mean()))
        if dt0 in f["observed"]:
            idx=list(f["observed"]).index(dt0)
            np.testing.assert_allclose(eff,f["eff"][idx],atol=1e-12,rtol=0)
            np.testing.assert_allclose(diag,f["diag"][idx],atol=1e-12,rtol=0)
    check(P[2][-64:].all() and len(dates)==64, "三币准入不齐")
    weight=w[-64:-1,1:].sum(1)
    centre=sum(weight*np.asarray(votes[:-1]))/max(sum(weight),1e-12)
    ds,pairs=marks(day)
    ratio,energy=signals(pairs)
    return dict(branch=ID,registration=digest(reg.REC),day=day,price_source=digest(daily/"prices.json"),
                upstream=digest(rv.clock.HOME/(day+".json")),mark_days=ds,marks=pairs,
                direction=[list(row) for row in zip(dates,votes,w[-64:,1:].sum(1).tolist())],
                centre=float(centre),base=w[-1].tolist(),demand=d06[-1].tolist(),vote=votes[-1],
                prior_fast=list(np.sign([px0[dates[-2]]-px0[str(date.fromisoformat(dates[-2])-timedelta(days=5))] for px0 in px])),
                diag=diag.tolist(),panel=P[1][-1].tolist(),ok=P[2][-1].tolist(),eff=eff.tolist(),
                ratio=ratio.tolist(),energy=energy.tolist(),prefix=len(stamps),orders_enabled=False)


if __name__ == "__main__":
    with reserve(maximum=1,startup_mib=900,per_process_mib=600):
        rv.selected()
        day = day_now()
        path=rv.HOME/"market"/("signals-"+day+".json")
        path.parent.mkdir(exist_ok=True,parents=True)
        x=compute(day)
        write_frozen(path,x)
        print({k:x[k] for k in ("day","centre","base","demand","vote","prefix","ratio")})
