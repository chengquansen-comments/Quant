"""Compute an isolated round from the frozen protocol and a frozen price capture."""
import argparse
import csv
from io import StringIO
import json
from pathlib import Path
import sys
import traceback

import numpy as np

from tools.data_center.storage import atomic_write, canonical
from .analysis import (block_draws, compare, distribution, equal_weight_basket, features,
                       folds_for, hac, holm, labels, nonoverlapping, rank_effect, support)
from .inputs import capture, sha


PROTOCOL = Path(__file__).with_name("protocol.json")


def series(dates, source):
    return np.asarray([source.get(str(d),np.nan) for d in dates],dtype=float)


def best_streak(mask, dates):
    ix = np.flatnonzero(mask)
    if not len(ix):
        return {}
    runs = np.split(ix,np.flatnonzero(np.diff(ix) != 1) + 1)
    longest = max(runs,key=len)
    return dict(first=str(dates[ix[0]]),last=str(dates[ix[-1]]),n=len(ix),
                internal_gaps=int(ix[-1]-ix[0]+1-len(ix)),
                longest=[str(dates[longest[0]]),str(dates[longest[-1]]),len(longest)])


def audit_features(close, dates, factor, h_max, protocol):
    checks = []
    asset_factors = [spec["id"] for key in ("positions","trends") for spec in protocol[key]]
    for date in ("2014-12-31","2019-12-31","2023-12-31","2025-12-31"):
        n = int(dates.searchsorted(np.datetime64(date),side="right"))
        test = features(close[:n],protocol)
        assert all(np.allclose(column[:n],test[key],equal_nan=True,rtol=0,atol=1e-12)
                   for key,column in factor.items())
        check_target = labels(close[:n],h_max)
        full_target = labels(close,h_max)
        mature = n-h_max-1
        assert all(np.allclose(values[:mature],full_target[key][:mature],equal_nan=True,rtol=0,atol=1e-12)
                   and np.isnan(values[mature:]).all() for key,values in check_target.items())
        checks.append(date)

    scaled = features(close*13.0,protocol)
    assert all(np.allclose(factor[key],scaled[key],equal_nan=True,atol=3e-10,rtol=0) for key in asset_factors)
    gap_idx = int(dates.searchsorted(np.datetime64("2020-06-01")))
    missing = close.copy()
    missing[gap_idx] = np.nan
    with_gap = features(missing,protocol)
    assert all(np.isnan(with_gap[key][gap_idx]) for key in asset_factors)
    assert np.isnan(labels(missing,h_max)["return"][gap_idx-h_max-1:gap_idx+1]).all()
    fit = int(dates.searchsorted(np.datetime64("2022-07-01")))
    lag = protocol["positions"][0]["lag"]
    prior = np.log(close[fit-lag:fit])
    x = np.arange(lag)
    slope, constant = np.polyfit(x,prior,1)
    estimate = constant + slope*lag
    floor = estimate + np.quantile(prior-(constant+slope*x),protocol["positions"][2]["quantile"])
    assert np.isclose(estimate,factor["forecast_log_close"][fit],atol=1e-12,rtol=0)
    assert np.isclose(floor,factor["support_log_close"][fit],atol=1e-12,rtol=0)
    zlag = protocol["positions"][1]["lag"]
    prior_residual = factor["P-A@2.0/raw"][fit-zlag:fit]
    z = (factor["P-A@2.0/raw"][fit]-prior_residual.mean()) / prior_residual.std(ddof=1)
    assert np.isclose(z,factor["P-AZ@2.0/raw"][fit],atol=1e-12,rtol=0)
    return dict(prefix_cutoffs=checks, price_scale_multiplier=13, tested_gap=str(dates[gap_idx]),
                recomputed_fit_day=str(dates[fit]), factor_n={key:int(np.isfinite(factor[key]).sum())
                                                            for key in asset_factors})


def rank_summary(x,y,origins,h,config):
    ix = origins[np.isfinite(x[origins]) & np.isfinite(y[origins])]
    separated = nonoverlapping(ix,h+1)
    effect, residual = rank_effect(x[ix],y[ix])
    low,high,p = hac(effect,residual,ix,config["minimum_n"],config["minimum_nonoverlapping_n"],
                     h+1,max(config["hac_minimum_lag"],h))
    nonoverlap_effect,_ = rank_effect(x[ix[separated]],y[ix[separated]])
    return dict(n=len(ix),nonoverlapping_n=len(separated),effect=effect,
                hac_ci=None if low is None else [max(low,-1),min(high,1)],p_value=p,
                adjusted_p=None,nonoverlap_effect=nonoverlap_effect)


def subset_cuts(x, origins, h, cycle, candidates, offset, config):
    out = []
    for threshold in candidates:
        for change in (-offset,0,offset):
            value = threshold + change
            near = origins[np.abs(x[origins]-value) <= offset]
            out.append(dict(threshold=threshold, evaluated=value,
                            left=support(origins[x[origins] < value],h,cycle,config),
                            right=support(origins[x[origins] >= value],h,cycle,config),
                            near_left=support(near[x[near] < value],h,cycle,config),
                            near_right=support(near[x[near] >= value],h,cycle,config)))
    return out


def evidence_grade(row, config, adequate_surface):
    d, hold = row["holdout"], row["historical_holdout"]
    k = config["minimum_events_per_cycle"]
    tests = {
        "holm": d["adjusted_p"] is not None and d["adjusted_p"] <= config["alpha"] and d["effect"] > 0,
        "bootstrap": d["block_ci"] is not None and d["block_ci"][0] > 0,
        "separated": d["nonoverlapping_n"] >= config["promotion_nonoverlap"],
        "folds": bool(row["eligible_fold_n"]) and
                 row["positive_fold_n"]/row["eligible_fold_n"] >= config["promotion_fold_positive_fraction"],
        "cycles": sum(c["effect"] > 0 and c["separated"] >= k for c in d["by_cycle"]) >= config["promotion_min_cycles"],
        "historical_holdout": hold["effect"] is not None and hold["effect"] > 0 and
                              hold["nonoverlapping_n"] >= config["minimum_nonoverlapping_n"],
        "leave_largest": d.get("without_largest") is not None and d["without_largest"] > 0,
        "surface": adequate_surface or row["model"] != "M4",
    }
    return dict(passed=all(tests.values()), criteria=tests)


def evaluate(prices, dates, protocol):
    config = protocol["stats"]
    close = prices["BTC-REF"]
    factor = features(close,protocol)
    audit = audit_features(close,dates,factor,max(protocol["horizons"]),protocol)
    cycle = np.searchsorted(np.array(protocol["cycle_boundaries"],dtype="datetime64[D]"),dates,side="right")
    keys = [spec["id"] for key in ("positions","trends") for spec in protocol[key]]
    p,t = [factor[key] for key in protocol["primary_pair"]]
    memberships = [np.searchsorted(protocol["two_dimensional_cuts"][key],x,side="right")
                   for key,x in zip(("P","T"),(p,t),strict=True)]
    compare_prices = dict(prices)
    compare_prices["等权 ETH+SOL"] = equal_weight_basket([prices["ETHUSDT"],prices["SOLUSDT"]])
    compare_prices["等权 BTC+ETH+SOL"] = equal_weight_basket([prices[s] for s in ("BTCUSDT","ETHUSDT","SOLUSDT")])
    compare_prices["等权四腿"] = equal_weight_basket([prices[s] for s in
                                                      ("BTCUSDT","ETHUSDT","SOLUSDT",protocol["hype_leg"])])
    availability = {key:best_streak(np.isfinite(x),dates) for key,x in compare_prices.items()}
    screen, curves, surface, models, transfer = [],[],[],[],[]
    for h in protocol["horizons"]:
        targets = labels(close,h)
        plan = list(folds_for(dates,h,protocol))
        validation = [test for _,_,test in plan]
        scopes = {"development":[plan[0][1]],"walk_forward":validation[:-1],
                  "historical_holdout":validation[-1:]}
        draws = block_draws([plan[0][1],*validation],h,config)
        scope_ix = {scope:np.concatenate(parts) for scope,parts in scopes.items()}
        for key in keys:
            x = factor[key]
            train = scope_ix["development"]
            observed = train[np.isfinite(x[train]) & np.isfinite(targets["return"][train])]
            cuts = np.quantile(x[observed],protocol["one_dimensional_bins"]) if len(observed) >= config["minimum_n"] else []
            curve = dict(id=key,h=h,cuts=list(cuts),scopes={})
            for scope, parts in scopes.items():
                ix = scope_ix[scope]
                ix = ix[np.isfinite(x[ix]) & np.isfinite(targets["return"][ix])]
                membership = np.searchsorted(cuts,x[ix],side="right")
                curve["scopes"][scope] = [
                    distribution(ix[membership==j],targets,dates,h,cycle,config,parts,draws,
                                 direction=x if key.startswith("T-") else None)
                    for j in range(len(cuts)+1)]
            curves.append(curve)
            for endpoint in config["endpoints"]:
                y = targets[endpoint]
                screen.append(dict(id=f"{key}/{h}/{endpoint}",factor=key,h=h,endpoint=endpoint,
                                   holdout=rank_summary(x,y,scope_ix["walk_forward"],h,config),
                                   historical_holdout=rank_summary(x,y,scope_ix["historical_holdout"],h,config),
                                   by_fold=[rank_summary(x,y,test,h,config) for test in validation]))
        for scope,parts in scopes.items():
            ix = scope_ix[scope]
            ix = ix[np.isfinite(targets["return"][ix]) & np.isfinite(p[ix]) & np.isfinite(t[ix])]
            cells = [
                dict(p_bin=j,t_bin=k,**distribution(ix[(memberships[0][ix]==j) & (memberships[1][ix]==k)],
                                                    targets,dates,h,cycle,config,parts,draws))
                for k in range(4) for j in range(4)]
            count = sum(cell["supported"] and
                        sum(n >= config["minimum_events_per_cycle"] for n in cell["by_cycle"].values())
                        >= config["promotion_min_cycles"] for cell in cells)
            surface.append(dict(h=h,scope=scope,total=support(ix,h,cycle,config),cells=cells,
                                supported_multi_cycle_cells=count,
                                threshold_audit={tag:subset_cuts(x,ix,h,cycle,protocol["two_dimensional_cuts"][tag],
                                                                protocol["neighbor_cut_offsets"][tag],config)
                                                 for tag,x in zip(("P","T"),(p,t),strict=True)}))
        models.extend(compare((p,t),targets,plan,dates,h,cycle,protocol,draws))
        for target, marks in compare_prices.items():
            if target == "BTC-REF":
                continue
            outcomes = labels(marks,h)
            for scope in ("walk_forward","historical_holdout"):
                ix = scope_ix[scope]
                ix = ix[np.isfinite(p[ix]) & np.isfinite(t[ix]) & np.isfinite(outcomes["return"][ix])]
                transfer.append(dict(h=h,target=target,scope=scope,
                                     **support(ix,h,cycle,config),
                                     p=rank_summary(p,outcomes["return"],ix,h,config),
                                     t=rank_summary(t,outcomes["return"],ix,h,config),
                                     p_mae=rank_summary(p,outcomes["mae"],ix,h,config),
                                     t_mae=rank_summary(t,outcomes["mae"],ix,h,config)))
    holm(screen)
    model_rows = [r for m in models for r in m["comparisons"]]
    holm(model_rows)
    adequate = {r["h"]:r["supported_multi_cycle_cells"] >= config["supported_cells_required"]
                for r in surface if r["scope"]=="walk_forward"}
    for model in models:
        for row in model["comparisons"]:
            row["gate"] = evidence_grade(row,config,adequate[model["h"]])
    assert len(screen)==162 and len(model_rows)==90
    assert any(row["total"]["n"] > 100 for row in surface if row["scope"]=="walk_forward")
    latest = np.flatnonzero(np.isfinite(p) & np.isfinite(t))[-1]
    return (dict(audit=audit,coverage=availability,
                 cycle_labels=["2012-11-28 前",*protocol["cycle_boundaries"]],
                 latest=dict(date=str(dates[latest]),price=float(close[latest]),P=float(p[latest]),T=float(t[latest]),
                             p_bin=int(memberships[0][latest]),t_bin=int(memberships[1][latest])),
                 screen=screen,curves=curves,surface=surface,models=models,transfer=transfer),factor)


def write_series(path,dates,price,factor):
    out = StringIO()
    writer = csv.writer(out,lineterminator="\n")
    writer.writerow(["utc_session","btc_usd",*factor])
    for i,day in enumerate(dates):
        values = [price[i],*(column[i] for column in factor.values())]
        writer.writerow([str(day),*(format(x,".17g") if np.isfinite(x) else "" for x in values)])
    atomic_write(path,out.getvalue().encode())


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("run",type=Path)
    cli.add_argument("--frozen-inputs",type=Path)
    cli.add_argument("--capture-only",action="store_true")
    args = cli.parse_args()
    run = args.run
    if args.frozen_inputs and (run/"inputs.json").is_file():
        raise FileExistsError("select a new directory for frozen-input replay")
    if (run/"results.json").exists():
        raise FileExistsError("select a new directory for a completed round")
    protocol_bytes = PROTOCOL.read_bytes()
    if not (run/"protocol.json").exists():
        run.mkdir(parents=True,exist_ok=False)
        atomic_write(run/"protocol.json",protocol_bytes)
    elif (run/"protocol.json").read_bytes()!=protocol_bytes:
        raise ValueError("run protocol differs from the preregistered protocol")
    protocol = json.loads(protocol_bytes)
    try:
        if not (run/"inputs.json").exists():
            input_bytes = args.frozen_inputs.read_bytes() if args.frozen_inputs else canonical(capture(protocol,run))
            atomic_write(run/"inputs.json",input_bytes)
        if args.capture_only:
            return
        input_bytes = (run/"inputs.json").read_bytes()
        inputs = json.loads(input_bytes)
        protocol["hype_leg"] = inputs["hype_leg"]
        dates = np.arange(np.datetime64(protocol["first_session"]),np.datetime64(protocol["last_session"])+1)
        prices = {key:series(dates,v) for key,v in inputs["prices"].items()}
        result,factor = evaluate(prices,dates,protocol)
        result.update(id=protocol["id"],protocol_sha256=sha(protocol_bytes),inputs_sha256=sha(input_bytes),
                      code_sha256={p.name:sha(p.read_bytes()) for p in sorted(PROTOCOL.parent.glob("*.py"))},
                      source_audit={k:v for k,v in inputs.items() if k!="prices"})
        write_series(run/"daily_factors.csv",dates,prices["BTC-REF"],factor)
        result["daily_factors_sha256"] = sha((run/"daily_factors.csv").read_bytes())
        atomic_write(run/"results.json",canonical(result))
        print(f"{protocol['id']}  {run}  {len(result['models'])} endpoint × horizon comparisons")
    except Exception:
        path = run/f"failed_run_{len(list(run.glob('failed_run_*.json')))+1:02}.json"
        atomic_write(path,canonical(dict(protocol_id=protocol["id"],trace=traceback.format_exc())))
        raise


if __name__=="__main__":
    sys.exit(main())
