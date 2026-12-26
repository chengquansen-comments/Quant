"""Fixed annual cross-asset estimates, with no access to execution-day features."""
import math
import numpy as np


def arrays(tape):
    fields = ["px", "mark", "funding", "low", "high", "peak"]
    x = {
        key: np.array([[row["x"][key] for row in t["assets"]] for t in tape])
        for key in tape[0]["assets"][0]["x"]
    }
    bars = {key: np.array([[row[key] for row in t["assets"]] for t in tape]) for key in fields}
    return x, bars


def target(b, h):
    # h open-to-open intervals, only completed signed funding flows.
    funding = np.vstack([np.zeros(b["px"].shape[1]), b["funding"].cumsum(axis=0)])
    return (b["px"][h:] - b["px"][:-h] - (funding[h:-1] - funding[: -1 - h])) / b["mark"][:-h]


def design(x, annual):
    sd = x["rv20"] / math.sqrt(annual)
    if (sd <= 0).any():
        raise ValueError("zero volatility")
    strength = x["r20"] - x["r20"].mean(axis=1, keepdims=True)
    return np.stack(
        [
            x["r5"] / sd,
            x["r20"] / sd,
            x["r60"] / sd,
            strength / sd,
            x["eff20"],
            (x["down20"] - x["up20"]) / x["rv20"],
            x["shock20"],
            np.log(x["vol_ratio20"]),
            (x["from_low"] - x["from_high"]) / sd,
        ],
        axis=2,
    )


def utility(paths):
    value = np.log1p(np.maximum(paths, -0.999999)).mean(axis=1)
    return np.where((paths <= -1).any(axis=1), -1e6, value)


def estimate(tape, protocol):
    par = protocol["parameters"]
    annual = 365.25 if protocol["market"] == "crypto" else 252
    h = par["h"]
    x, b = arrays(tape)
    y = target(b, h)
    z = design(x, annual)
    scale = x["rv20"] * math.sqrt(h / annual)
    standardized = y / scale[:-h]
    n, k, d = z.shape
    years = np.array([int(t["day"][:4]) for t in tape])
    start = int(np.searchsorted(years, 2022))
    forecast = []
    fits = []
    sessions = [
        dict(day=t["day"], quotes=[{a: row[a] for a in b} for row in t["assets"]], scores=[])
        for t in tape
    ]
    for year in range(2022, 2026):
        # Reserve one prior signal for the delayed execution scenario.
        left = int(np.searchsorted(years, year)) - (year == 2022)
        right = int(np.searchsorted(years, year + 1))
        stop = left - 2 * h
        split = int(par["fit_fraction"] * stop)
        fit = np.arange(split - 2 * h)
        cal = np.arange(split, stop, h)
        if len(cal) < 12 or fit[-1] + 2 * h >= cal[0] or cal[-1] + 2 * h >= left:
            raise ValueError("bad purging")
        train = z[fit].reshape(-1, d)
        avg = train.mean(axis=0)
        sd = train.std(axis=0, ddof=1)
        a = (train - avg) / sd
        yy = standardized[fit].ravel()
        coef = np.linalg.solve(a.T @ a + par["ridge"] * len(train) * np.eye(d), a.T @ (yy - yy.mean()))
        pred = lambda t: yy.mean() + ((z[t] - avg) / sd) @ coef
        resid = standardized[cal] - pred(cal)
        ix = np.arange(left, right)
        samples = (pred(ix)[:, None, :] + resid[None, :, :]) * scale[ix, None, :]
        base = standardized[cal][None, :, :] * scale[ix, None, :]
        prob = (samples > 0).mean(axis=1)
        down = (samples < 0).mean(axis=1)
        pos = np.maximum(samples, 0).mean(axis=1)
        neg = np.maximum(-samples, 0).mean(axis=1)
        scores = utility(samples), utility(-samples), utility(base), utility(-base)
        fits.append(
            dict(
                year=year,
                fit_n=len(yy),
                fit_end=tape[fit[-1] + h]["day"],
                calibration_first=tape[cal[0]]["day"],
                calibration_end=tape[cal[-1] + h]["day"],
                calibration_n=len(cal),
                first_signal=tape[left]["origin"],
                means=avg.tolist(),
                std=sd.tolist(),
                weights=coef.tolist(),
                intercept=yy.mean(),
                residuals=resid.tolist(),
            )
        )
        for offset, i in enumerate(ix):
            history = slice(i - 1 - par["lagged_risk_history"], i - 1)
            low = 1 - b["low"][history] / b["mark"][history]
            high = b["high"][history] / b["mark"][history] - 1
            risk = np.quantile(np.stack([low, high]), par["shock_quantile"], axis=1)
            for j, symbol in enumerate(protocol["symbols"]):
                f = dict(
                    trend=x["r20"][i, j],
                    long=scores[0][offset, j],
                    short=scores[1][offset, j],
                    priorLong=scores[2][offset, j],
                    priorShort=scores[3][offset, j],
                    lossLong=risk[0, j],
                    lossShort=risk[1, j],
                )
                sessions[i]["scores"].append(f)
                if i < start:
                    continue
                p, q = prob[offset, j], down[offset, j]
                g = pos[offset, j] / p if p else None
                l = neg[offset, j] / q if q else None
                forecast.append(
                    dict(
                        origin=tape[i]["origin"],
                        execution=tape[i]["day"],
                        symbol=symbol,
                        p_up=p,
                        p_down=q,
                        p_flat=float((samples[offset, :, j] == 0).mean()),
                        gain=g,
                        loss=l,
                        payoff=g / l if g and l else None,
                        mean=pos[offset, j] - neg[offset, j],
                        base_p_up=float((base[offset, :, j] > 0).mean()),
                        base_p_down=float((base[offset, :, j] < 0).mean()),
                        actual=y[i, j] if i < len(y) else None,
                        phase=(int(i) - start) % h,
                        **f
                    )
                )
    return start, sessions, fits, forecast


def hindsight(tape, market, hs):
    # Deliberately impossible path selector. Not provided to any learner or simulator.
    _, b = arrays(tape)
    year = np.array([int(t["day"][:4]) for t in tape])
    out = []
    for h in hs:
        net = target(b, h)
        for yr in range(2022, 2026):
            begin = np.searchsorted(year, yr)
            end = np.searchsorted(year, yr + 1) - 1
            for phase in range(h):
                origins = np.arange(begin + phase, end - h + 1, h)
                p = net[origins]
                for side in ["long", "short", "both"] if market == "crypto" else ["long"]:
                    best = np.maximum(
                        0, (p if side == "long" else -p if side == "short" else abs(p)).max(axis=1)
                    )
                    for cap in [1, 2, 3] if market == "crypto" else [1]:
                        out.append(
                            dict(
                                year=yr,
                                period=h,
                                phase=phase,
                                n=len(origins),
                                cap=cap,
                                side=side,
                                multiple=float(np.prod(1 + cap * best)),
                            )
                        )
    return out
