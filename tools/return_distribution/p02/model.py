"""Frozen low-dimensional candidates and joint historical scenario scoring."""
import math
import numpy as np
from .engine import (
    FEATURES,
    PLAN,
    RULES,
    GATES,
    benchmark,
    distribution,
    scores,
    outcomes,
    evaluate_inner,
    partitions,
    sha,
    encoded,
)


def columns(panel, index, key):
    chosen = []
    standardized = []
    for k in FEATURES[key]:
        x = panel.x[k][index]
        sd = x.std(ddof=1)
        if sd == 0:
            continue
        z = (x - x.mean()) / sd
        if any(
            abs(z @ q) / (len(x) - 1) > PLAN["candidate_rule"]["training_abs_correlation_limit"]
            for q in standardized
        ):
            continue
        chosen.append(k)
        standardized.append(z)
    return chosen


def fit(panel, y, index, cal, key):
    if len(cal) < RULES["min_residual_paths"]:
        raise ValueError("insufficient calibration")
    names = columns(panel, index, key)
    x = np.column_stack([panel.x[k] for k in names])
    loc = x[index].mean(axis=0)
    scale = x[index].std(axis=0, ddof=1)
    z = (x - loc) / scale
    a = z[index]
    mean = y[index].mean(axis=0)
    penalty = PLAN["candidate_rule"]["ridge_mean_loss_penalty"]
    coef = np.linalg.solve(a.T @ a + np.eye(len(names)) * len(index) * penalty, a.T @ (y[index] - mean))
    estimate = mean + z @ coef
    # Flat trajectories keep their original path, including any interim excursion.
    residual = y[cal] - estimate[cal]
    flat = y[cal, -1] == 0
    if flat.all():
        raise ValueError("only ties")
    residual[flat] = y[cal][flat]

    def paths(i):
        sampled = residual.copy()
        sampled[~flat] += estimate[i]
        zero = (~flat) & (sampled[:, -1] == 0)
        if zero.any():
            good = np.flatnonzero((~flat) & (~zero))
            if not len(good):
                raise ValueError("collapsed distribution")
            sampled[zero] = sampled[np.resize(good, int(zero.sum()))]
        return sampled

    state = dict(
        names=names,
        mean=loc.tolist(),
        sd=scale.tolist(),
        intercept=mean.tolist(),
        weights=coef.tolist(),
        paths=residual.tolist(),
        flat=flat.tolist(),
        calibration_days=[panel.days[i] for i in cal],
    )
    return paths, state


def candidates(pre, first, done, keys):
    out = {}
    for name, cell in first.items():
        p, h = pre[cell["asset"]], cell["h"]
        s = partitions(p.n, h)
        y = p.paths(h)
        result = out[name] = {}
        for key in keys:
            cols = columns(p, s["fit"], key)
            if len(s["residual"]) < RULES["min_residual_paths"]:
                result[key] = dict(status="insufficient_residuals", n=len(s["residual"]), columns=cols)
                continue
            previous = next(
                (
                    k
                    for k, m in {**done[name], **result}.items()
                    if m.get("columns") == cols and m["status"] == "ok"
                ),
                None,
            )
            if previous:
                result[key] = dict({**done[name], **result}[previous], duplicate_of=previous)
                continue
            forecast, _ = fit(p, y, s["fit"], s["residual"], key)
            vals = evaluate_inner(p, y, h, s["select"], forecast)
            result[key] = dict(vals, columns=cols)
    return out


def choose(cell, candidates):
    benchmark_loss = np.array([cell["models"][b]["scores"][j] for j, b in enumerate(cell["winners"])])
    if (benchmark_loss <= 0).any():
        return dict(status="zero_denominator")
    ranking = []
    for k, m in candidates.items():
        if m["status"] == "ok":
            ratios = np.array(m["scores"]) / benchmark_loss
            ranking.append(
                dict(key=k, columns=len(m["columns"]), ratios=ratios.tolist(), worst=float(ratios.max()))
            )
    if not ranking:
        return dict(status="insufficient_residuals")
    ranking.sort(key=lambda rec: (rec["worst"], rec["columns"], rec["key"]))
    return dict(status="selected", key=ranking[0]["key"], ranking=ranking)


def percentiles(v):
    ordered = np.sort(v)
    at = np.array([0.05, 0.5, 0.95]) * (len(v) - 1)
    i = at.astype(int)
    return (ordered[i] + (ordered[np.minimum(i + 1, len(v) - 1)] - ordered[i]) * (at - i)).tolist()


def forecast_summary(paths, scale):
    r, u, d = distribution(paths)
    positive = r[r > 0]
    negative = -r[r < 0]
    gain = float(positive.mean()) if len(positive) else None
    loss = float(negative.mean()) if len(negative) else None
    n = len(r)
    record = dict(
        n=n,
        n_up=len(positive),
        n_down=len(negative),
        p_up=len(positive) / n,
        p_down=len(negative) / n,
        p_flat=(n - len(positive) - len(negative)) / n,
        gain_if_up=gain,
        loss_if_down=loss,
        gross_payoff=gain / loss if gain and loss else None,
        expected_positive_part=float(positive.sum() / n),
        expected_negative_part=float(negative.sum() / n),
        mean_return=float(r.mean()),
        mean_se=float(r.std(ddof=1) / math.sqrt(n)),
        dispersion=float(r.std(ddof=1)),
        terminal_q05_q50_q95=percentiles(r),
        max_up_q05_q50_q95=percentiles(u),
        max_down_q05_q50_q95=percentiles(d),
        upper_tail=float(np.sort(r)[-math.ceil(n * 0.05) :].mean()),
        lower_tail_loss=float(-np.sort(r)[: math.ceil(n * 0.05)].mean()),
        flat_supported=bool((r == 0).any()),
        abstain_reason=None if gain and loss else "one_sided_ratio",
    )
    for k in PLAN["support"]["diagnostic_multipliers"]:
        up = u > math.expm1(k * scale)
        down = d > -math.expm1(-k * scale)
        record[str(k)] = dict(
            p_hit_up=float(up.mean()),
            p_hit_down=float(down.mean()),
            p_hit_both=float((up & down).mean()),
            p_finish_up_after_hit_down=float(((r > 0) & down).mean()),
            p_finish_down_after_hit_up=float(((r < 0) & up).mean()),
        )
    return record, (r, u, d)


def external(p, cell, selection, locked=False):
    h = cell["h"]
    year = cell["year"]
    boundary = next(i for i, d in enumerate(p.days) if d.startswith(str(year)))
    if p.days[boundary - 1] != cell["seed_end"]:
        raise ValueError("history changed")
    s = partitions(boundary, h)
    y = p.paths(h)
    common = dict(asset=p.asset, h=h, year=year, baselines=cell["winners"], eligible=p.n - boundary - h)
    if selection["status"] != "selected" or len(s["calibrate"]) < RULES["min_residual_paths"]:
        return dict(common, status="insufficient_residuals", rows=[])
    key = selection["key"]
    predict, fit_state = fit(p, y, s["refit"], s["calibrate"], key)
    median = float(np.median(p.x["rv20"][s["refit"]]))
    rows = []
    for i in range(boundary, p.n - h):
        scale = p.x["rv20"][i] * math.sqrt(h / p.annual)
        fc, sample = forecast_summary(predict(i), scale)
        # All predictors see at most the current origin and eligible history.
        base = {
            b: distribution(benchmark(p, y, i, h, b, boundary if locked else None))
            for b in sorted(set(cell["winners"]))
        }
        realized = np.expm1(y[i])
        truth = outcomes(realized)
        losses = scores(*sample, truth)
        by_model = {b: scores(*values, truth) for b, values in base.items()}
        control = [by_model[b][j] for j, b in enumerate(cell["winners"])]
        trend = "up" if p.x["r20"][i] > 0 else "down" if p.x["r20"][i] < 0 else "flat"
        vol = "high" if p.x["rv20"][i] > median else "low"
        rows.append(
            dict(
                day=p.days[i],
                cutoff=int(p.cut[i]),
                end_day=p.days[i + h],
                maturity=int(p.cut[i + h]),
                phase=(i - boundary) % h,
                state=trend + "_" + vol,
                scale=scale,
                forecast=fc,
                path=realized.tolist(),
                truth=truth.tolist(),
                loss=losses.tolist(),
                control=control,
            )
        )
    return dict(common, status="scored", key=key, fit=fit_state, rv20_cutoff=median, rows=rows)
