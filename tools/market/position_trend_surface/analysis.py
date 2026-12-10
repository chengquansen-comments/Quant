"""Causal factors, condition summaries, and walk-forward comparisons."""
import math

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as windows
from pandas import Series

from tools.factorresearch.analysis import equal_weight_basket, hac, holm, nonoverlapping, rank_effect


def padded(size, offset, values):
    result = np.full(size, np.nan)
    result[offset:offset+len(values)] = values
    return result


def ratio(numerator, denominator):
    return np.divide(numerator, denominator, out=np.full_like(numerator, np.nan),
                     where=denominator > 0)


def features(close, protocol):
    p_a, p_z, p_b, p_c, p_range, p_dd = protocol["positions"]
    t_a, t_b, t_c = protocol["trends"]
    out = {}
    log = np.log(close)
    size = len(log)

    def mapped(spec, raw, position):
        out[spec["id"] + "/raw"] = raw
        transform = np.tanh(raw / spec["scale"]) if "scale" in spec else raw
        out[spec["id"]] = (1 + transform) / 2 if position and "scale" in spec else transform

    lag = p_a["lag"]
    if lag != p_b["lag"]:
        raise ValueError("P-A and P-B must share the registered prior fit")
    x = np.arange(lag) - (lag - 1) / 2
    history = windows(log, lag + 1)[:, :-1]
    center = history.mean(axis=1)
    slope = np.sum(history * x, axis=1) / np.dot(x, x)
    fit = center + slope * (x[-1] + 1)
    residuals = history - center[:, None] - slope[:, None] * x
    support = fit + np.quantile(residuals, p_b["quantile"], axis=1)
    out["forecast_log_close"] = padded(size, lag, fit)
    out["forecast_log_slope"] = padded(size, lag, slope)
    out["support_log_close"] = padded(size, lag, support)
    raw = out["forecast_log_close"] - log
    mapped(p_a, raw, True)
    mapped(p_b, out["support_log_close"] - log, True)

    roll = Series(raw).shift(1).rolling(p_z["lag"])
    mean, deviation = roll.mean().to_numpy(), roll.std(ddof=1).to_numpy()
    out["prior_residual_mean"], out["prior_residual_sd"] = mean, deviation
    mapped(p_z, ratio(raw - mean, deviation), True)
    rolling_price = Series(close)
    average = rolling_price.rolling(p_c["lag"]).mean().to_numpy()
    mapped(p_c, np.log(average) - log, True)
    bounds = Series(log).rolling(p_range["lag"])
    high, low = bounds.max().to_numpy(), bounds.min().to_numpy()
    mapped(p_range, ratio(high - log, high - low), True)
    dd = Series(log).rolling(p_dd["lag"]).max().to_numpy() - log
    mapped(p_dd, -np.expm1(-dd), True)
    out[p_dd["id"] + "/log_high_to_close"] = dd

    daily = Series(np.diff(log, prepend=np.nan))
    for k in set(t_a["lags"] + [t_b["vol_lag"], t_c["lag"]]):
        out[f"vol_{k}"] = daily.rolling(k).std(ddof=1).to_numpy() * math.sqrt(k)
    momentum = []
    for k in t_a["lags"]:
        raw_k = ratio(padded(size, k, log[k:] - log[:-k]), out[f"vol_{k}"])
        out[f"signed_momentum_{k}"] = raw_k
        momentum.append(raw_k)
    mapped(t_a, np.mean(momentum, axis=0), False)
    fast, slow = (rolling_price.rolling(k).mean().to_numpy() for k in t_b["lags"])
    mapped(t_b, ratio(np.log(fast) - np.log(slow), out[f"vol_{t_b['vol_lag']}"]), False)
    k = t_c["lag"]
    x = np.arange(k) - (k - 1) / 2
    local_slope = padded(size, k-1, np.sum(windows(log, k) * x, axis=1) / np.dot(x,x))
    mapped(t_c, ratio(local_slope * k, out[f"vol_{k}"]), False)
    return out


def labels(close, h):
    # Include the signal mark in the completeness check; returns start one close later.
    path = windows(close, h + 2)
    ix = np.flatnonzero(np.isfinite(path).all(axis=1))
    path = path[ix, 1:]
    terminal = np.log(path[:, -1] / path[:, 0])
    observed = {
        "return": terminal,
        "up_probability": (terminal > 0).astype(float),
        "mae": 1 - np.min(path, axis=1) / path[:, 0],
        "path_drawdown": np.max(1 - path / np.maximum.accumulate(path, axis=1), axis=1),
    }
    result = {}
    for key, values in observed.items():
        out = np.full(len(close), np.nan)
        out[ix] = values
        result[key] = out
    return result


def folds_for(dates, h, protocol):
    starts = [*protocol["walk_forward_starts"], protocol["historical_holdout_start"]]
    stops = [*starts[1:], str(np.datetime64(protocol["last_session"]) + 1)]
    for start, stop in zip(starts, stops, strict=True):
        a, b, c = [int(dates.searchsorted(np.datetime64(d))) for d in (protocol["score_start"],start,stop)]
        # The training label end must precede a full h-session embargo.
        yield str(start), np.arange(a, max(a, b - 2*h - 1)), np.arange(b, max(b, c - h - 1))


def block_draws(splits, h, config):
    rng = np.random.default_rng(config["bootstrap_seed"] + h)
    draws = {}
    block = max(config["block_min_days"], h)
    for split in splits:
        if not len(split):
            continue
        first, length = int(split[0]), int(split[-1]-split[0]+1)
        if first in draws:
            continue
        starts = rng.integers(length, size=(config["bootstrap_replicates"], math.ceil(length/block)))
        weights = np.empty((len(starts), length), dtype=np.int16)
        for i, sample in enumerate(starts):
            take = ((sample[:, None] + np.arange(block)) % length).ravel()[:length]
            weights[i] = np.bincount(take, minlength=length)
        draws[first] = weights
    return draws


def block_ci(ix, x, splits, draws):
    sums = counts = 0
    for split in splits:
        if not len(split):
            continue
        a, b = ix.searchsorted([split[0], split[-1]+1])
        if a == b:
            continue
        weights = draws[int(split[0])][:, ix[a:b]-split[0]].astype(float)
        sums = sums + np.einsum("ij,j->i", weights, x[a:b])
        counts = counts + weights.sum(axis=1)
    if np.isscalar(counts) or np.count_nonzero(counts) < .9 * len(counts):
        return None
    good = counts > 0
    return np.quantile(sums[good] / counts[good], [.025,.975]).tolist()


def intersections(ix, h, cycle):
    complete = cycle[ix] == cycle[ix+h+1]
    return {int(c):ix[complete & (cycle[ix] == c)] for c in np.unique(cycle[ix])}


def support(ix, h, cycle, config):
    separated = len(nonoverlapping(ix,h+1))
    by_cycle = {str(c):len(nonoverlapping(subset,h+1)) for c,subset in intersections(ix,h,cycle).items()}
    return dict(n=len(ix), separated=separated, by_cycle=by_cycle,
                supported=len(ix) >= config["minimum_n"] and separated >= config["minimum_nonoverlapping_n"])


def distribution(ix, targets, dates, h, cycle, config, splits, draws, direction=None):
    ret = targets["return"][ix]
    summary = support(ix,h,cycle,config)
    if not len(ix):
        return summary
    p = config["tail_probability"]
    downside = np.sqrt(np.mean(np.minimum(ret,0)**2))
    count = math.ceil(len(ret)*p)
    es = -np.mean(np.partition(ret,count-1)[:count])
    mu = ret.mean()
    summary.update(
        first=str(dates[ix[0]]), last=str(dates[ix[-1]]), mean=float(mu),
        q10_q50_q90=np.quantile(ret,[p,.5,1-p]).tolist(),
        up=float(np.mean(ret > 0)),
        mae=float(np.mean(targets["mae"][ix])),
        path_drawdown=float(np.mean(targets["path_drawdown"][ix])),
        semideviation=float(downside), es=float(es), tail_entries=count,
        efficiency=float(mu/downside) if downside > 0 else None,
        tail_efficiency=float(mu/es) if es > 0 else None,
    )
    if direction is not None:
        product = direction[ix] * ret
        active = direction[ix] != 0
        summary.update(continuation=float(np.mean(product[active] > 0)) if active.any() else None,
                       reversal=float(np.mean(product[active] < 0)) if active.any() else None,
                       directional_n=int(active.sum()))
    if summary["supported"]:
        low,high,_ = hac(mu,ret,ix,config["minimum_n"],config["minimum_nonoverlapping_n"],h+1,
                         max(config["hac_minimum_lag"], h))
        summary.update(hac_ci=None if low is None else [low,high],
                       block_ci=block_ci(ix,ret,splits,draws))
    return summary


def paired(ix, delta, parts, dates, h, cycle, config, draws, anchor):
    n = len(ix)
    effect = float(delta.mean()) if n else None
    low, high, p = hac(effect,delta,ix,config["minimum_n"],config["minimum_nonoverlapping_n"],h+1,
                      max(config["hac_minimum_lag"],h))
    out = dict(n=n, nonoverlapping_n=len(nonoverlapping(ix,h+1)), effect=effect,
               hac_ci=None if low is None else [low,high], p_value=p, adjusted_p=None,
               block_ci=None if p is None else block_ci(ix,delta,parts,draws))
    out["by_cycle"] = []
    for c, subset in intersections(ix,h,cycle).items():
        if len(subset):
            out["by_cycle"].append(dict(group=c, n=len(subset), separated=len(nonoverlapping(subset,h+1)),
                                        effect=float(np.mean(delta[ix.searchsorted(subset)]))))
    if not n:
        return out
    block = max(config["block_min_days"],h)
    blocks = (ix - anchor) // block
    ids, groups = np.unique(blocks,return_inverse=True)
    totals = np.bincount(groups,weights=delta)
    largest = int(np.argmax(np.abs(totals)))
    keep = groups != largest
    out.update(
        concentration_blocks=len(ids),
        largest_block_first=str(dates[int(ix[groups == largest][0])]),
        largest_block_last=str(dates[int(ix[groups == largest][-1])]),
        largest_block_share=float(abs(totals[largest])/np.abs(totals).sum()) if np.abs(totals).sum() else None,
        without_largest=float(delta[keep].mean()) if keep.any() else None)
    return out


def compare(pair, targets, plan, dates, h, cycle, protocol, draws):
    p, t = pair
    p = 2*p-1
    x = np.stack([np.ones(len(p)),p,p*p,t,t*t,p*t],axis=1)
    models = dict(M0=[0],M1=[0,1,2],M2=[0,3,4],M3=[0,1,2,3,4],M4=[0,1,2,3,4,5])
    finite = np.isfinite(x).all(axis=1)
    config = protocol["stats"]
    anchor = int(dates.searchsorted(np.datetime64(protocol["score_start"])))
    parts = [test for _,_,test in plan]
    result = []
    for endpoint in config["endpoints"]:
        target = targets[endpoint]
        available = finite & np.isfinite(target)
        losses = {key:np.full(len(dates),np.nan) for key in models}
        fold_rows = []
        for name, train, test in plan:
            a, b = train[available[train]], test[available[test]]
            fold = dict(start=name, train_n=len(a), test_n=len(b),
                        train_last_label=str(dates[a[-1]+h+1]) if len(a) else None,
                        test_first=str(dates[b[0]]) if len(b) else None,
                        test_last_label=str(dates[b[-1]+h+1]) if len(b) else None,
                        separated=len(nonoverlapping(b,h+1)), losses={})
            fold_rows.append(fold)
            if len(a) < config["minimum_n"] or not len(b):
                continue
            assert dates[a[-1]+h+1] + h < dates[b[0]]
            for key, cols in models.items():
                a_x, b_x = x[np.ix_(a,cols)], x[np.ix_(b,cols)]
                penalty = np.eye(len(cols)) * protocol["models"]["ridge"]
                penalty[0,0] = 0
                beta = np.linalg.solve(a_x.T @ a_x / len(a) + penalty, a_x.T @ target[a] / len(a))
                forecast = b_x @ beta
                if endpoint in ("up_probability","mae"):
                    forecast = np.clip(forecast,0,1)
                losses[key][b] = (forecast - target[b])**2
                fold["losses"][key] = float(losses[key][b].mean())
        validation = []
        for model, base in protocol["models"]["comparisons"]:
            diff = losses[base] - losses[model]
            evidence = []
            for group in (parts[:-1], parts[-1:]):
                ix = np.concatenate(group)
                ix = ix[np.isfinite(diff[ix])]
                summary = paired(ix,diff[ix],group,dates,h,cycle,config,draws,anchor)
                if len(ix):
                    summary.update(baseline_loss=float(losses[base][ix].mean()),
                                   model_loss=float(losses[model][ix].mean()))
                evidence.append(summary)
            positives = [f["losses"][base] > f["losses"][model] for f in fold_rows[:-1]
                         if f["losses"] and f["separated"] >= config["minimum_events_per_cycle"]]
            validation.append(dict(
                id=f"{h}/{endpoint}/{model}-{base}",model=model,base=base,
                holdout=evidence[0],historical_holdout=evidence[1],
                eligible_fold_n=len(positives),positive_fold_n=sum(positives)))
        result.append(dict(h=h,endpoint=endpoint,folds=fold_rows,comparisons=validation))
    return result
