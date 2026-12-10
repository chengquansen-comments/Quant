from dataclasses import dataclass
import math

import numpy as np
from pandas import Series


def as_values(values):
    return np.asarray(values, dtype=float)


def gain(close):
    close = as_values(close)
    valid = np.isfinite(close) & (close > 0)
    out = np.full(len(close), np.nan)
    out[valid] = close[valid]
    return out


def equal_weight_basket(prices):
    legs = np.stack([gain(p) for p in prices])
    valid = np.all(np.isfinite(legs), axis=0)
    out = np.full(len(valid), np.nan)
    for i in np.flatnonzero(valid):
        out[i] = 1.0 if i == 0 or not valid[i-1] else out[i-1] * np.mean(legs[:, i] / legs[:, i-1])
    return out


def forward_labels(prices, baseline, horizon, annual):
    p = gain(prices)
    size = len(p)
    labels = dict.fromkeys(("return", "excess_return", "up_probability", "volatility", "drawdown",
                            "upside", "tail_loss", "trend_continuation", "trend_reversal"))
    labels = {name: np.full(size, np.nan) for name in labels}
    if size <= horizon:
        return labels
    windows = np.lib.stride_tricks.sliding_window_view(p, horizon+1)
    valid = np.all(np.isfinite(windows), axis=1)
    where = np.flatnonzero(valid)
    window = windows[valid]
    if not len(window):
        return labels
    period = np.diff(np.log(window), axis=1)
    ret = np.log(window[:, -1]/window[:, 0])
    labels["return"][where] = ret
    labels["up_probability"][where] = ret > 0
    labels["drawdown"][where] = np.max(1 - window/np.maximum.accumulate(window, axis=1), axis=1)
    labels["upside"][where] = np.max(window/window[:, :1] - 1, axis=1)
    tail_count = math.ceil(.2*horizon)
    labels["tail_loss"][where] = -np.mean(np.partition(period, tail_count-1, axis=1)[:, :tail_count], axis=1)
    if horizon >= 2:
        labels["volatility"][where] = np.std(period, axis=1, ddof=1)*math.sqrt(annual)
    if baseline is not None:
        base = np.lib.stride_tricks.sliding_window_view(gain(baseline), horizon+1)[valid]
        labels["excess_return"][where] = np.where(np.all(np.isfinite(base),axis=1), ret-np.log(base[:,-1]/base[:,0]),np.nan)
    if size > 5:
        history = np.lib.stride_tricks.sliding_window_view(p, 6)
        trailing = np.full(size, np.nan)
        trailing[5:] = np.where(np.all(np.isfinite(history),axis=1), np.log(history[:,-1]/history[:,0]), np.nan)
        direction = trailing[where]
        clear = np.isfinite(direction) & (direction != 0)
        labels["trend_continuation"][where[clear]] = direction[clear]*ret[clear] > 0
        labels["trend_reversal"][where[clear]] = direction[clear]*ret[clear] < 0
    return labels


@dataclass(frozen=True)
class Window:
    start: str
    end: str
    origins: np.ndarray


@dataclass(frozen=True)
class Fold:
    train: Window
    test: Window


def window(dates, first, last, horizon, end_before=0):
    start = int(np.searchsorted(dates, np.datetime64(first)))
    end = int(np.searchsorted(dates, np.datetime64(last), side="right")) - end_before
    actual_start = str(dates[start]) if start < end else first
    actual_end = str(dates[end-1]) if start < end else last
    return Window(actual_start, actual_end, np.arange(start, max(start,end-horizon)))


def folds(dates, protocol, freq, horizon):
    score_start = protocol["score_start"]
    test_starts = [*protocol["walk_forward_starts"],protocol["holdout_start"]]
    test_ends = [str(np.datetime64(d)-1) for d in test_starts[1:]]+[protocol["end"]]
    embargo = protocol["embargo"][freq]
    return [Fold(window(dates,score_start,str(np.datetime64(start)-1),horizon,end_before=embargo),
                 window(dates,start,end,horizon)) for start,end in zip(test_starts,test_ends)]


def nonoverlapping(origins, horizon):
    if horizon < 1:
        raise ValueError("horizon must be positive")
    keep = []
    earliest = -1
    for k, origin in enumerate(origins):
        if origin >= earliest:
            keep.append(k)
            earliest = origin+horizon
    return np.asarray(keep, dtype=int)


def rank_effect(a, b):
    if len(a)<3 or np.ptp(a)==0 or np.ptp(b)==0:
        return None, None
    x = as_values(Series(a).rank(method="average"))
    y = as_values(Series(b).rank(method="average"))
    x = (x-x.mean())/x.std()
    y = (y-y.mean())/y.std()
    rho = float(np.clip(np.mean(x*y),-1,1))
    # First-order change in standardized rank covariance.
    return rho, x*y-rho*(x*x+y*y)/2


def hac(effect, residual, origins, n_min, minimum_nonoverlap, h, lag):
    n = len(origins)
    if effect is None or n<n_min or len(nonoverlapping(origins,h))<minimum_nonoverlap:
        return None,None,None
    series = np.zeros(origins[-1]-origins[0]+1)
    series[origins-origins[0]] = residual - residual.mean()
    lag = min(lag,len(series)-1)
    var_sum = np.dot(series,series)
    for j in range(1,lag+1):
        var_sum += 2*(1-j/(lag+1))*np.dot(series[j:],series[:-j])
    se = math.sqrt(max(0,float(var_sum)/(n*(n-1))))
    if se == 0:
        return None,None,None
    return effect-1.95996398454*se,effect+1.95996398454*se,math.erfc(abs(effect/se)/math.sqrt(2))


def metric(x, y, w, horizon, stage, kind="rank_ic", mask=None, *, test=True):
    ix = w.origins
    good = np.isfinite(y[ix])
    if x is not None:
        good &= np.isfinite(x[ix])
    if mask is not None:
        good &= mask[ix]
    ix = ix[good]
    results = y[ix]
    independent = nonoverlapping(ix,horizon)
    if kind=="rank_ic":
        effect, residual = rank_effect(x[ix],results)
        separate, _ = rank_effect(x[ix[independent]],results[independent])
    elif kind == "mean":
        effect = float(results.mean()) if len(results) else None
        separate = float(results[independent].mean()) if len(independent) else None
        residual = results
    else:
        raise ValueError(f"unknown metric {kind}")
    lag = max(horizon,stage["hac_minimum_lag"])
    low,high,p = hac(effect,residual,ix,stage["minimum_n"],stage["minimum_nonoverlapping_n"],horizon,lag)
    if not test:
        p = None
    if kind=="rank_ic" and low is not None:
        low,high=max(-1,low), min(1,high)
    result = {"start":w.start,"end":w.end,"n":len(ix),"nonoverlapping_n":len(independent),"effect":effect,
              "nonoverlap_effect":separate,"ci_low":low,"ci_high":high,"p_value":p,"adjusted_p":None}
    if len(ix):
        result.update(first_origin_index=int(ix[0]),last_origin_index=int(ix[-1]),last_label_end_index=int(ix[-1]+horizon))
    return result


def holm(rows):
    order = sorted(rows, key=lambda row:(1.0 if row["holdout"]["p_value"] is None else row["holdout"]["p_value"],row["id"]))
    running = 0.
    for i,row in enumerate(order):
        p = row["holdout"]["p_value"]
        if p is not None:
            running = max(running, min(1.,(len(rows)-i)*p))
            row["holdout"]["adjusted_p"] = running
    return len(rows)


def classification(row, minimum, alpha, *, increment=False):
    test, train = row["holdout"],row["train"]
    if row.get("blocked_reason") or not test["n"] or not train["n"]:
        return "blocked"
    effect = test["effect"]
    if test["p_value"] is None or test["nonoverlapping_n"]<minimum or effect is None or train["effect"] is None:
        return "descriptive_only"
    if increment:
        return "supported_exploratory" if (test["adjusted_p"]<=alpha and effect>0) else "no_incremental_evidence"
    if effect * train["effect"] < 0:
        return "sign_changed"
    return "supported_exploratory" if test["adjusted_p"]<=alpha else "no_reliable_effect"


def scope_cuts(x, y, w, quantiles):
    ix = w.origins
    valid = np.isfinite(x[ix]) & np.isfinite(y[ix])
    return np.quantile(x[ix[valid]], quantiles) if np.count_nonzero(valid) >= 30 else None


def response(x,y,fold,horizon,stage,quantiles):
    cut = scope_cuts(x,y,fold.train,quantiles)
    if cut is None:
        return []
    membership = np.searchsorted(cut,x,side="left")
    edges = [None,*cut.tolist(),None]
    result = []
    for j,(left,right) in enumerate(zip(edges[:-1],edges[1:])):
        valid = np.isfinite(x)&(membership==j)
        in_sample = metric(None,y,fold.train,horizon,stage,"mean",valid,test=False)
        holdout = metric(None,y,fold.test,horizon,stage,"mean",valid,test=False)
        test_ix = fold.test.origins
        test_values = x[test_ix[valid[test_ix]&np.isfinite(y[test_ix])]]
        result.append({"quantile":j+1,"lower":left,"upper":right,"center":float(np.mean(test_values)) if len(test_values) else None,
                       "train":in_sample,"holdout":holdout})
    return result


def shapes(bins):
    if len(bins)!=5 or any(b["holdout"]["effect"] is None or b["train"]["effect"] is None for b in bins):
        return []
    def characterize(a, b, c, d, e):
        scale = max(a,b,c,d,e)-min(a,b,c,d,e)
        if scale<1e-12:
            return set()
        signs = np.sign(np.diff([a,b,c,d,e]))
        tags = set()
        if np.all(signs>=0) or np.all(signs<=0):
            tags.add("monotone")
        if min(a,e)>max(b,d) and c<min(b,d):
            tags.add("u_shape")
        if max(a,e)<min(b,d) and c>max(b,d):
            tags.add("inverted_u")
        if min(abs(a-b),abs(d-e))<.15*scale and max(abs(a-c),abs(e-c))>.6*scale:
            tags.add("saturation")
        if abs(abs(a-c)-abs(e-c))>.35*scale:
            tags.add("asymmetric_tails")
        if max(abs(a-b),abs(e-d))>.5*scale:
            tags.add("extreme_bin_step")
        return tags
    return sorted(characterize(*(b["train"]["effect"] for b in bins)) &
                  characterize(*(b["holdout"]["effect"] for b in bins)))


def liquidity(volume):
    # Both medians end at or before the completed decision session.
    source = Series(gain(volume))
    recent = source.rolling(20,min_periods=20).median()
    return as_values(np.log(recent/recent.shift(20)))


def condition(axis, values, fold):
    if axis in ("market_direction", "turnover_liquidity"):
        cutoff = 0.
        cutoffs = cutoff
    else:
        sample = values[fold.train.origins]
        known = sample[np.isfinite(sample)]
        if len(known)<30:
            return None,{},None
        cutoff = float(np.median(known))
        cutoffs = np.full(len(values), cutoff)
        # Test receives one frozen threshold. Each earlier train state has its own visible prefix.
        prior = Series(sample).expanding(min_periods=30).median().shift()
        cutoffs[fold.train.origins] = as_values(prior)
    names = {
        "market_direction":("bull","bear"),
        "trend_efficiency":("trend","range"),
        "volatility":("high_vol","low_vol"),
        "drawdown":("high_drawdown","low_drawdown"),
        "turnover_liquidity":("liquidity_expansion","liquidity_contraction"),
    }
    high,low = names[axis]
    valid = np.isfinite(values) & np.isfinite(cutoffs)
    return cutoff,{high:valid & (values>cutoffs),low:valid & (values<=cutoffs)}, names[axis]


def interaction_metrics(x,z,y,fold,horizon,stage):
    available = np.isfinite(x)&np.isfinite(z)&np.isfinite(y)
    ix = fold.train.origins[available[fold.train.origins]]
    blank = np.full(len(x),np.nan)
    windows = fold.train,fold.test
    scales = np.array([np.std(x[ix]),np.std(z[ix])]) if len(ix) else np.zeros(2)
    if len(ix)<stage["minimum_n"] or np.any(scales==0):
        return [metric(None,blank,window,horizon,stage,"mean") for window in windows]
    v = np.column_stack((x,z))
    v = (v-v[ix].mean(axis=0))/scales
    design = np.column_stack((np.ones(len(v)),v,v[:,0]*v[:,1]))
    losses = []
    for k in (2,3,4):
        train = design[ix,:k]
        if np.linalg.matrix_rank(train)<k:
            return [metric(None,blank,window,horizon,stage,"mean") for window in windows]
        weights = np.linalg.lstsq(train,y[ix],rcond=None)[0]
        losses.append((design[:,:k]@weights-y)**2)
    delta = losses[1]-losses[2]
    rows=[]
    for window in windows:
        row = metric(None,delta,window,horizon,stage,"mean",available)
        take = window.origins[available[window.origins]]
        baseline = float(np.mean(losses[1][take])) if len(take) else None
        row["rmse_first"] = float(np.sqrt(np.mean(losses[0][take]))) if len(take) else None
        row["rmse_additive"] = math.sqrt(baseline) if baseline is not None else None
        row["rmse_interaction"] = float(np.sqrt(np.mean(losses[2][take]))) if len(take) else None
        row["relative_mse_gain"] = row["effect"]/baseline if baseline is not None and baseline>0 else None
        rows.append(row)
    return rows
