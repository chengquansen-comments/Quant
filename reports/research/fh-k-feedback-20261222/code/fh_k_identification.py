"""Post hoc audit. Freeze a shared total metal order constraint before evaluating the pair."""
from collections import Counter
from pathlib import Path
import json
import math

import numpy as np

from tools.soxs_template import fh_k_marginal as base
from tools.soxs_template import z6_control_policy_r1 as controller

RUN = base.RUN.with_name("fh-k-identification_20261222")
METAL = base.metal
SEMI = base.semi


def record():
    parent = base.verify(base.RUN)
    protocol = dict(
        strategy_id="FH-K-IDENTIFICATION",strategy_version="1.0.0",
        baseline=["Z7.18-off-K0@0.1.0",SEMI.dynamic],
        variants=[base.SPREAD,"FH-K-EQUAL-TOTAL-OFF@1.0.0","FH-K-EQUAL-TOTAL-ON@1.0.0"],
        windows=["2021-10-06","2026-12-10"],costs=base.COSTS,
        capital={"metals":100000,"semi":1},
        data_visibility=dict(parent=parent,inputs={p.name:base.verify(p) for p in base.SOURCES},
                             scope="post hoc mechanism audit on consumed historical ledgers"),
        parameters=dict(
            execution="K2 versus exact K0. Preserve relative composition of each approved close plan. Use maximum common close total no larger than either frozen plan, additionally enforce each path's own 2.5/5pp staged increase and room. Recompute opening fills, costs, inventory and compounding on each side. Report realized funding mismatch.",
            identification="Reconstruct the SOXS local mapping for frozen opening-fill ledger from held position, settled close P&L, pending quantity and state. Check tiny two-sided perturbations +/-1e-5, finite +/-1, and width of the no-order interval on nonzero P&L holds.",
            events=METAL.first.spans, selection="no optimization, no new strategy selection",
            tests="original diagonal reconstruction, equal intended daily budgets, lag-free exact P&L, cash and execution gates. One comparison per existing cost. Stop."),
        code_sha256=base.sha(Path(__file__)),orders_enabled=False)
    base.write_frozen(RUN/"protocol.json",protocol)


def check_short(cost):
    days, prices, _, _, signals, _, _ = SEMI.pack(cost,"test","S")
    records = [r for r in SEMI.read(SEMI.root/(cost+"_ledger.csv")) if r["key"]==SEMI.dynamic]
    widths, gradients, errors = [], [], []
    counters = Counter()
    for i, r in enumerate(records):
        assert r["signal"] == days[i]
        capital = float(records[i-1]["nav"]) if i else 1.
        factor = 3*prices[i]/capital
        quantity = float(r["gross"])/factor
        profit, k, pending = (float(r[j]) for j in ("pnl","K","old_queue"))
        def target(x):
            units, _, _ = controller.plan(SEMI.cfg[SEMI.dynamic],{"pending":pending}, signals[i],
                                          quantity,profit*capital,prices[i],capital,x,False)
            return units*factor
        actual = float(r["decision"])
        errors.append(abs(target(k)-actual))
        step = 1e-5
        grad = (target(k+step)-target(k-step))/(2*step)
        predicted = -profit if r["reason"]=="k" else 0.
        gradients.append(abs(grad-predicted))
        if abs(grad)>1e-9:
            counters["locally_responsive"] += 1
        if abs(target(k+1)-actual)>1e-9 or abs(target(k-1)-actual)>1e-9:
            counters["one_unit_changes_order"] += 1
        if r["reason"]=="hold" and abs(profit)>1e-12 and quantity*prices[i]>capital*1e-12:
            left,right = sorted([4+(pending*factor+edge)/profit for edge in (-.05,.05)])
            assert left-1e-8<=k<=right+1e-8
            assert abs(target((left+right)/2)-actual)<1e-9
            widths.append(right-left)
    assert max(errors)<1e-10
    assert max(gradients)<1e-7
    return dict(cost=cost,sessions=len(records),**counters,hold_windows=len(widths),
                same_order_width_q25_q50_q75=np.quantile(widths,[.25,.5,.75]).tolist(),
                max_decision_error=max(errors),max_gradient_error=max(gradients))


def step_cap(weights, ratio, step, upper):
    # Sum_j max(T*r_j-w_j,0)<=step is equivalent to these three bounds in two assets.
    return min(upper,weights.sum()+step,
               *[(weights[j]+step)/ratio[j] for j in range(2) if ratio[j]>0])


def paired_replay(ctx, targets, match):
    n = len(ctx.ds)
    units = np.zeros((2,2))
    nav = np.empty((n,2))
    nav[0] = ctx.nav[0]
    last = np.zeros(2)
    costs = np.zeros(2)
    intended_gap = []
    filled_gap = []
    order_loss = []
    for i in range(n-1):
        cl,opening,end = np.array(ctx.close[i]),np.array(ctx.op[i+1]),np.array(ctx.close[i+1])
        eq = nav[i]
        weights = units*cl/eq[:,None]
        wanted = targets[i].sum(axis=1)
        ratio = np.divide(targets[i],wanted[:,None],out=np.zeros((2,2)),where=wanted[:,None]>0)
        steps = np.where(last<=1e-10,.025,.05)
        if match:
            cap = min(ctx.room[i],.5,*wanted)
            total = min(step_cap(weights[j],ratio[j],steps[j],cap) for j in (0,1))
            target = ratio*total
        else:
            target = targets[i]
        last = target.sum(axis=1)
        assert np.all(last<=np.minimum(ctx.room[i],.5)+1e-10)
        assert np.all(np.maximum(target-weights,0).sum(axis=1)<=steps+1e-10)
        intended_gap.append(abs(last[0]-last[1]))
        order_loss.append(wanted-last)
        desired = target*eq[:,None]/cl
        retained = np.minimum(desired,units)
        sold = ((units-retained)*opening).sum(axis=1)
        buy = ((desired-retained)*opening).sum(axis=1)
        left = np.maximum(0, (desired*cl-retained*opening).sum(axis=1)-sold*ctx.fee)
        fraction = np.minimum(1,left/np.maximum(buy*(1+ctx.fee),1e-15))
        after = retained+(desired-retained)*fraction[:,None]
        spent = (sold+buy*fraction)*ctx.fee
        costs += spent/eq
        gross_at_open = (after*opening).sum(axis=1)/eq
        filled_gap.append(abs(gross_at_open[1]-gross_at_open[0]))
        core_pnl = eq*(ctx.nav[i+1]/ctx.nav[i]-1.)
        cash = eq-(units*cl+(after-units)*opening).sum(axis=1)+core_pnl-spent
        assert np.min(cash)>-1e-6
        nav[i+1] = eq + core_pnl + (units*(opening-cl)+after*(end-opening)).sum(axis=1)-spent
        np.testing.assert_allclose(cash+(after*end).sum(axis=1),nav[i+1],rtol=1e-12)
        units = after
    relative = np.log(nav[:,1]/nav[:,0])
    events = [float(relative[j]-relative[i]) for i,j in METAL.first.spans]
    return nav,dict(net_log=float(relative[-1]),fee_difference=float(costs[1]-costs[0]),
                    max_intended_gap=float(max(intended_gap)),mean_abs_filled_gap=float(np.mean(filled_gap)),
                    lower_budget_days=int(np.sum(np.max(order_loss,axis=1)>1e-10)),
                    events=events,best_removed=float(relative[-1]-max(events)),
                    profiles=[base.path_metrics(nav[:,j],ctx.ds) for j in (0,1)])


def metals(cost):
    ctx = METAL.first.ctx[cost]
    plan, cap = METAL.plans(cost,base.SPREAD,"sip")
    zero = [(s,w,g,0.) for s,w,g,_ in plan]
    pair = [METAL.direct.blend(ctx,q,cap,trace=True) for q in (zero,plan)]
    targets = np.stack([np.array([[r["gold_goal"],r["silver_goal"]] for r in path["trace"]])
                        *np.array(ctx.close[:-1])/path["nav"][:-1,None] for path in pair],axis=1)
    nav, free = paired_replay(ctx,targets,False)
    errors = [float(np.max(abs(nav[:,j]/pair[j]["nav"]-1))) for j in (0,1)]
    assert max(errors)<1e-10
    _, matched = paired_replay(ctx,targets,True)
    assert matched["max_intended_gap"]<1e-12
    return dict(cost=cost,parent_error=errors,original=free,matched=matched)


def run():
    METAL.prepare()
    RUN.mkdir(exist_ok=True)
    with base.catalog.catalog_lock(RUN):
        record()
        if not (RUN/"results.json").exists():
            results = dict(soxs=[check_short(c) for c in base.COSTS],
                           metals=[metals(c) for c in base.COSTS])
            SEMI.finish(RUN,results,code=base.sha(Path(__file__)))
        print(base.verify(RUN))


if __name__=="__main__":
    run()
