"""Causal cycle clocks and low-complexity, purged historical experiments."""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as windows
from pandas import Series

from tools.market.position_trend_surface.analysis import (
    block_draws, distribution, holm, labels, nonoverlapping, padded, paired,
)


def growth_band(close, dates, lag):
    log = np.log(close)
    age = (dates - np.datetime64("2009-01-03")).astype(int)
    x = np.log(age)
    x_prev = windows(x, lag+1)[:, :-1]
    y_prev = windows(log, lag+1)[:, :-1]
    x_bar, y_bar = x_prev.mean(axis=1), y_prev.mean(axis=1)
    x_centered = x_prev-x_bar[:,None]
    beta = np.sum(x_centered*(y_prev-y_bar[:,None]),axis=1) / np.sum(x_centered**2,axis=1)
    projected = y_bar + beta*(x[lag:]-x_bar)
    resids = y_prev-(y_bar[:,None]+beta[:,None]*x_centered)
    lo, hi = np.quantile(resids,[.1,.9],axis=1)+projected
    score = np.divide(log[lag:]-lo,hi-lo,out=np.full_like(lo,np.nan),where=(hi-lo)>1e-12)
    return {key:padded(len(dates),lag,values) for key,values in (
        ("growth_risk",np.clip(score,0,1)),("growth_center_log",projected),
        ("growth_lo_log",lo),("growth_hi_log",hi),("growth_annual_log_slope",365*beta/age[lag:]))}


def market_events(drawdown, level, cooldown):
    event = np.zeros(len(drawdown),dtype=int)
    current, last_active = 0, -cooldown-1
    for t in np.flatnonzero(drawdown>=level):
        if t-last_active > cooldown:
            current += 1
        event[t], last_active = current, t
    return event


def factors_for(close, dates, ma_risk, trend, p, halvings):
    daily = Series(np.diff(np.log(close),prepend=np.nan))
    vol = daily.rolling(30).std(ddof=1).to_numpy()
    down = np.sqrt(np.minimum(daily,0).pow(2).rolling(30).mean().to_numpy())
    seed = daily.pow(2).rolling(30).mean().to_numpy()
    ewma = np.full(len(close),np.nan)
    drawdown = np.full(len(close),np.nan)
    underwater = drawdown.copy()
    peak = 0.0
    peak_ix = -1
    var = np.nan
    for i,value in enumerate(close):
        if not np.isfinite(value):
            # A missing candle breaks rolling inputs but does not erase known prior highs.
            var = np.nan
            continue
        if value >= peak:
            peak, peak_ix = value, i
        drawdown[i] = 1-value/peak
        underwater[i] = i-peak_ix
        r = daily.iat[i]
        var = .94*var+.06*r*r if np.isfinite(var) and np.isfinite(r) else seed[i]
        ewma[i] = np.sqrt(var)
    lag = p["peak_days"]
    local = windows(close,lag)
    peak_age = np.where(np.isfinite(local).all(axis=1),np.argmax(local[:,::-1],axis=1),np.nan)
    halving_dates = np.array(halvings,dtype="datetime64[D]")
    which = np.searchsorted(halving_dates+1,dates,side="right")-1
    age = np.where(which>=0,(dates-halving_dates[np.maximum(which,0)]).astype(int),np.nan)

    def phase(days):
        return np.maximum(0,1-np.abs(2*age/days-1))

    result = dict(drawdown=drawdown, underwater_days=underwater, underwater=np.minimum(underwater/365,1),
                  local_peak_age=padded(len(close),lag-1,peak_age), halving_age=age,
                  time_risk=phase(p["phase_days"]), ma_risk=ma_risk, trend=trend,
                  vol30=vol,down30=down,ewma=ewma)
    result.update(growth_band(close,dates,p["growth_days"]))
    result["joint_risk"] = ((1-drawdown)+result["time_risk"])/2
    result["time_interaction"] = (drawdown-.5)*(result["time_risk"]-.5)
    for k in p["phase_neighbors"]:
        result[f"time_{k}"] = phase(k)
    for k in p["growth_neighbors"]:
        result[f"growth_{k}"] = growth_band(close,dates,k)["growth_risk"]
    return result


def make_folds(dates,h,p):
    starts = p["validation"]["fold_starts"]
    for start,end in zip(starts,[*starts[1:],str(dates[-1]+1)],strict=True):
        left,right = (int(dates.searchsorted(np.datetime64(d))) for d in (start,end))
        yield start,np.arange(max(0,left-2*h-1)),np.arange(left,max(left,right-h-1))


def matrix_fit(x, y, train, test, positive):
    if x.shape[1]:
        a = x[train]
        center = a.mean(axis=0)
        sd = np.maximum(a.std(axis=0,ddof=1),1e-9)
        a = (a-center)/sd
        b = (x[test]-center)/sd
        beta = np.linalg.solve(a.T@a/len(a)+.10*np.eye(a.shape[1]),a.T@y[train]/len(a))
        fitted = y[train].mean()+b@beta
    else:
        fitted = np.full(len(test),y[train].mean())
    return np.clip(fitted,0,1) if positive else fitted


def predict(factors,y,models,folds,positive,minimum,common):
    frame = {m:np.stack([factors[k] for k in keys],axis=1) if keys else np.empty((len(y),0))
             for m,keys in models.items()}
    masks = {m:np.isfinite(x).all(axis=1)&np.isfinite(y) for m,x in frame.items()}
    shared = np.logical_and.reduce(list(masks.values()))
    predictions, records = {}, {}
    for m,x in frame.items():
        output=np.full(len(y),np.nan)
        valid=shared if common else masks[m]
        records[m]=[]
        for start,train,test in folds:
            a,b=train[valid[train]],test[valid[test]]
            ran=len(a)>=minimum and len(b)>0
            records[m].append(dict(fold=start,train_n=len(a),test_n=len(b),ran=bool(ran),
                                   train_last_origin=int(a[-1]) if len(a) else None,
                                   test_first_origin=int(b[0]) if len(b) else None))
            if ran:
                output[b]=matrix_fit(x,y,a,b,positive)
        predictions[m]=output
    return predictions,records


def aggregate(ix, differential, groups, dates):
    if not len(ix):
        return None
    ids, inverse = np.unique(groups[ix],return_inverse=True)
    totals = np.bincount(inverse,weights=differential)
    winner = int(np.argmax(np.abs(totals)))
    left = inverse!=winner
    return dict(id=int(ids[winner]),removed_n=int((~left).sum()),
                first=str(dates[ix[~left][0]]),last=str(dates[ix[~left][-1]]),
                absolute_share=float(abs(totals[winner])/np.abs(totals).sum()) if np.abs(totals).sum() else None,
                remaining_effect=float(differential[left].mean()) if left.any() else None)


def comparison(rows, y, predicted, combinations, folds, dates, h, cycle, events, p, draws):
    valid_folds=p["validation"]["complete_test_folds"]
    config=p["validation"]["stats"]
    parts=[test for _,_,test in folds]
    union=np.concatenate(parts)
    losses={key:(values-y)**2 for key,values in predicted.items()}
    for model,base in combinations:
        diff=losses[base]-losses[model]
        ix=union[np.isfinite(diff[union])]
        info=paired(ix,diff[ix],parts,dates,h,cycle,config,draws,0)
        split=[]
        for start,_,test in folds:
            t=test[np.isfinite(diff[test])]
            split.append(dict(start=start,complete=start in valid_folds,n=len(t),
                              separated=len(nonoverlapping(t,h+1)),
                              model_loss=float(losses[model][t].mean()) if len(t) else None,
                              base_loss=float(losses[base][t].mean()) if len(t) else None,
                              effect=float(diff[t].mean()) if len(t) else None))
        event_rows=[]
        for event in np.unique(events[ix]):
            if not event:
                continue
            e=ix[events[ix]==event]
            event_rows.append(dict(id=int(event),start=str(dates[e[0]]),end=str(dates[e[-1]]),n=len(e),
                                   spans=len(nonoverlapping(e,h+1)),loss_sum=float(diff[e].sum())))
        info.update(
            baseline_loss=float(losses[base][ix].mean()) if len(ix) else None,
            model_loss=float(losses[model][ix].mean()) if len(ix) else None,
            skill=float(diff[ix].sum()/losses[base][ix].sum()) if len(ix) and losses[base][ix].sum()>0 else None,
            largest_cycle_removed=aggregate(ix,diff[ix],cycle,dates),
            drawdown_events=event_rows,
        )
        rows.append(dict(id=f"{h}/{model}-{base}",h=h,model=model,baseline=base,holdout=info,folds=split))


def gate(row, task, p):
    e = row["holdout"]
    folds = [f for f in row["folds"] if f["separated"]>=2]
    cycles = [f for f in folds if f["complete"] and f["effect"]>0]
    removed = e["largest_cycle_removed"] or {}
    checks = {
        "skill":e["skill"] is not None and e["skill"]>=task["minimum_skill"],
        "holm":e["adjusted_p"] is not None and e["adjusted_p"]<=p["validation"]["stats"]["alpha"],
        "bootstrap":bool(e["block_ci"]) and e["block_ci"][0]>0,
        "separated":e["nonoverlapping_n"]>=task["minimum_spans"],
        "cycles":len(cycles)>=task["minimum_complete_cycles"],
        "folds":bool(folds) and sum(f["effect"]>0 for f in folds)/len(folds)>=p["validation"]["minimum_fold_fraction"],
        "event_ablation":(e.get("without_largest") or 0)>0,
        "cycle_ablation":(removed.get("remaining_effect") or 0)>0,
    }
    return dict(passed=all(checks.values()),checks=checks)


def availability(values,dates):
    ix=np.flatnonzero(np.isfinite(values))
    return dict(n=len(ix),first=str(dates[ix[0]]) if len(ix) else None,
                last=str(dates[ix[-1]]) if len(ix) else None)


def cells(choices,target,parts,draws,dates,h,cycle,p,events):
    config=p["validation"]["stats"]
    frozen=p["validation"]["price_time_cells"]
    edges=[frozen["drawdown_edges"],frozen["age_edges"]]
    ix=np.concatenate(parts)
    ix=ix[np.isfinite(target["return"][ix]) & np.isfinite(choices[0][ix]) & np.isfinite(choices[1][ix])]
    a,b=[np.searchsorted(edge,array[ix],side="right") for edge,array in zip(edges,choices,strict=True)]
    out=[]
    for i in range(4):
        for j in range(4):
            take=ix[(a==i)&(b==j)]
            row=distribution(take,target,dates,h,cycle,config,parts,draws)
            row.update(x=i,y=j,drawdown_events=len(set(events[take])-{0}))
            row["supported"]=(row["n"]>=frozen["min_n"] and row["separated"]>=frozen["min_spans"]
                              and sum(n>=frozen["min_cycle_spans"] for n in row["by_cycle"].values())>=frozen["min_cycles"])
            out.append(row)
    return out


def analyze(prices, features, dates, task_name, protocol):
    task=protocol[task_name]
    v=protocol["validation"]
    config=v["stats"]
    par=protocol["parameters"]
    positive=task_name=="C"
    cycle=np.searchsorted(np.array(protocol["halvings"],dtype="datetime64[D]"),dates,side="right")
    events=market_events(features["drawdown"],par["event_drawdown"],par["event_cooldown_days"])
    common_rows, longest_rows, details = [],[],[]
    surface, profiles, sensitivity, calibration = [],[],[],[]
    for h in task["horizons"]:
        targets=labels(prices,h)
        y=targets["mae" if positive else "return"]
        folds=list(make_folds(dates,h,protocol))
        parts=[test for _,_,test in folds]
        assert all(not len(train) or not len(test) or train[-1]+2*h+1<test[0]
                   for _,train,test in folds)
        draws=block_draws(parts,h,config)
        for is_common,rows in [(True,common_rows),(False,longest_rows)]:
            pred,records=predict(features,y,task["models"],folds,positive,config["minimum_n"],is_common)
            comparison(rows,y,pred,task["comparisons"],folds,dates,h,cycle,events,protocol,draws)
            details.append(dict(h=h,scope="common" if is_common else "longest",models=records,
                                scored={m:availability(values,dates) for m,values in pred.items()},
                                model_mse={m:float(np.mean((values-y)[np.isfinite(values)]**2))
                                           if np.isfinite(values).any() else None for m,values in pred.items()}))
            if positive and is_common and h==30:
                for model,values in pred.items():
                    valid=np.flatnonzero(np.isfinite(values))
                    for low,high in zip([0,.05,.10,.20,.30],[.05,.10,.20,.30,1.01],strict=True):
                        ix=valid[(values[valid]>=low)&(values[valid]<high)]
                        calibration.append(dict(model=model,low=low,high=high,n=len(ix),
                                                spans=len(nonoverlapping(ix,h+1)),
                                                predicted=float(np.mean(values[ix])) if len(ix) else None,
                                                actual=float(np.mean(y[ix])) if len(ix) else None))
        if task_name!="A":
            continue
        axes=(features["drawdown"],features["halving_age"])
        surface.append(dict(h=h,cells=cells(axes,targets,parts,draws,dates,h,cycle,protocol,events)))
        for feature in ("ma_risk","growth_risk","time_risk","joint_risk","underwater"):
            x=features[feature]
            scope=np.concatenate(parts)
            good=scope[np.isfinite(x[scope])&np.isfinite(y[scope])]
            member=np.searchsorted([.25,.50,.75],x[good],side="right")
            profiles.append(dict(h=h,factor=feature,levels=[
                distribution(good[member==i],targets,dates,h,cycle,config,parts,draws) for i in range(4)]))
        if h==365:
            families=[
                ({"DD":["drawdown"],"R2":["drawdown","time_risk"],**{
                    f"R2-{n}":["drawdown",f"time_{n}"] for n in par["phase_neighbors"]}},"DD"),
                ({"MA365":["ma_risk"],"R0":["growth_risk"],**{
                    f"R0-{n}":[f"growth_{n}"] for n in par["growth_neighbors"]}},"MA365")]
            for variants,base in families:
                pred,_=predict(features,y,variants,folds,False,config["minimum_n"],True)
                comparison(sensitivity,y,pred,[(m,base) for m in variants if m!=base],folds,
                           dates,h,cycle,events,protocol,draws)
    holm(common_rows)
    holm(sensitivity)
    for row in common_rows:
        row["gate"] = gate(row,task,protocol)
    return dict(common=common_rows,longest=longest_rows,fit_windows=details,price_time=surface,
                profiles=profiles,sensitivity=sensitivity,calibration=calibration,
                drawdown_event_counts={str(level):int(market_events(features["drawdown"],level,
                                    par["event_cooldown_days"]).max()) for level in
                                    [par["event_drawdown"],*par["event_neighbor_drawdowns"]]})
