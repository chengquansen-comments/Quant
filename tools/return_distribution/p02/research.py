"""L2-L6 research. Selection sees only inner losses, one chosen pipeline per outer fold."""
import math
import numpy as np
from .engine import HERE, PLAN, RULES, GATES, sha, load_market, read, write
from .model import candidates, choose, external

STAGES = {"L2": ["C1", "C2", "C3"], "L3U": ["C4"], "L3D": ["C5"], "L4": ["C6"]}


def development(root, market, year, baseline, checkpoint):
    first = baseline(root, market, year)
    previous = load_market(market, f"{year-1}-12-31")
    ledger = {k: {} for k in first}
    for stage, keys in STAGES.items():

        def compute():
            result = candidates(previous, first, ledger, keys)
            for name, models in result.items():
                if stage == "L4":
                    models["selection"] = choose(first[name], {**ledger[name], **models})
            return result

        batch = checkpoint(root, stage, year, compute)
        for name, models in batch.items():
            ledger[name].update(models)
    return first, {name: r["selection"] for name, r in ledger.items()}


def cohort(record, phase=0):
    return [r for r in record["rows"] if r["phase"] == phase]


def grouped(rows):
    losses = np.array([r["loss"] for r in rows])
    base = np.array([r["control"] for r in rows])
    diff = losses - base
    groups = [diff[i : i + 4] for i in range(0, len(rows), 4)]
    return losses, base, diff, groups


def bootstrap(deltas):
    rule = RULES["bootstrap"]
    rng = np.random.default_rng(rule["seed"])
    m = rule["replications"]
    b = rule["block"]
    total = np.zeros((m, len(GATES)))
    for x in deltas:
        n = len(x)
        starts = rng.integers(0, n, (m, math.ceil(n / b)))
        index = ((starts[:, :, None] + np.arange(b)) % n).reshape(m, -1)[:, :n]
        for j in range(len(GATES)):
            total[:, j] += x[:, j][index].sum(axis=1)
    cutoff = PLAN["familywise_alpha"] / PLAN["primary_comparisons"] / 2
    return np.quantile(total / sum(map(len, deltas)), [cutoff, 1 - cutoff], axis=0)


def event_summary(groups, j):
    gains = np.array([-v[:, j].sum() for v in groups])
    best = int(gains.argmax())
    positive = np.sort(gains[gains > 0])[::-1]
    removed = np.concatenate([v[:, j] for k, v in enumerate(groups) if k != best])
    return dict(
        best_group=best,
        without_best=float(removed.mean()),
        top1=float(positive[0] / positive.sum()) if len(positive) else None,
        top3=float(positive[:3].sum() / positive.sum()) if len(positive) else None,
        effective_positive=float(positive.sum() ** 2 / (positive @ positive)) if len(positive) else 0,
        negative_contribution=float(gains[gains < 0].sum()),
        groups=len(groups),
    )


def verdict(records):
    rows = [cohort(r) for r in records]
    if not all(rows):
        return {key: dict(status="insufficient") for key in GATES}
    stats = [grouped(v) for v in rows]
    x = np.concatenate([s[0] for s in stats])
    b = np.concatenate([s[1] for s in stats])
    deltas = [s[2] for s in stats]
    groups = [g for s in stats for g in s[3]]
    enough = all(
        len(v) // 4 >= RULES["bootstrap"]["min_complete_blocks_per_year"]
        and min(r["truth"][0] for r in v) < 0 < max(r["truth"][0] for r in v)
        for v in rows
    )
    bounds = bootstrap(deltas)
    result = {}
    for j, key in enumerate(GATES):
        event = event_summary(groups, j)
        annual = [float(d[:, j].mean()) for d in deltas]
        lo, hi = bounds[:, j]
        status = "insufficient"
        if enough:
            if lo > 0:
                status = "fail"
            elif hi < 0:
                status = "pass" if max(annual) < 0 and event["without_best"] < 0 else "fail"
        result[key] = dict(
            status=status,
            annual=annual,
            n=[len(v) for v in rows],
            annual_base=[float(s[1][:, j].mean()) for s in stats],
            annual_candidate=[float(s[0][:, j].mean()) for s in stats],
            candidate=float(x[:, j].mean()),
            base=float(b[:, j].mean()),
            delta=float((x - b)[:, j].mean()),
            relative=float(x[:, j].mean() / b[:, j].mean() - 1),
            interval=[float(lo), float(hi)],
            **event,
        )
    return result


def decide(reviews):
    out = {}
    for asset, h in PLAN["primary"]:
        key = f"{asset}-{h}"
        if key not in reviews[0]:
            continue
        result = verdict([r[key] for r in reviews])
        ok = [k for k in GATES if result[k]["status"] == "pass"]
        out[key] = dict(
            metrics=result,
            passed=ok,
            up=all(GATES[i] in ok for i in [2, 4]),
            down=all(GATES[i] in ok for i in [3, 5]),
            joint=len(ok) == 6,
        )
    if len(out) != 1:
        raise ValueError("expected one primary per market")
    return out


def review_year(root, market, year, baseline, checkpoint):
    first, selected = development(root, market, year, baseline, checkpoint)

    def review():
        through = f"{year}-12-31"
        if through > RULES["sample_end"]:
            raise ValueError("sealed year")
        panels = load_market(market, through)
        return {k: external(panels[cell["asset"]], cell, selected[k]) for k, cell in first.items()}

    return checkpoint(root, "L5", year, review)


def holdout(root, market, passed):
    # The holdout is available only for a primary with at least one passing metric.
    if not passed:
        raise ValueError("holdout remains sealed")
    pre = load_market(market, RULES["sample_end"])
    from .engine import first_round

    trained = {}
    for key in passed:
        asset, h = key.split("-")
        _, cell = first_round(pre[asset], int(h), 2026)
        roster = {key: {}}
        for keys in STAGES.values():
            roster[key].update(candidates(pre, {key: cell}, roster, keys)[key])
        trained[key] = (cell, choose(cell, roster[key]))
    write(root / "pre_holdout.json", trained)
    if not all(choice["status"] == "selected" for _, choice in trained.values()):
        return {"status": "insufficient_training", "opened": False}
    with (root / "holdout.lock").open("x") as lock:
        lock.write(sha(root / "pre_holdout.json"))
    panels = load_market(market, PLAN["calendar"]["historical_holdout"][1])
    out = {}
    for key, (cell, selection) in trained.items():
        review = external(panels[cell["asset"]], cell, selection, locked=True)
        v = cohort(review)
        metrics = {}
        if len(v) >= 8:
            _, _, d, groups = grouped(v)
            for gate in passed[key]:
                j = GATES.index(gate)
                event = event_summary(groups, j)
                metrics[gate] = dict(
                    delta=float(d[:, j].mean()),
                    status="pass" if d[:, j].mean() < 0 and event["without_best"] < 0 else "fail",
                    **event,
                )
        out[key] = dict(metrics=metrics, review=review)
    return dict(opened=True, tests=out)


def iterate(root, market, baseline, checkpoint):
    binding = {k: sha(HERE / k) for k in ["research.py", "model.py", "rules.json"]}
    file = root / "selection_freeze.json"
    if file.exists() and read(file) != binding:
        raise ValueError("selection source changed")
    if not file.exists():
        write(file, binding)
    reviews = [
        review_year(root, market, year, baseline, checkpoint) for year in PLAN["calendar"]["review_years"]
    ]
    decision = checkpoint(root, "decision", 2025, lambda: decide(reviews))
    passed = {k: d["passed"] for k, d in decision.items() if d["passed"]}
    if not passed:
        write(
            root / "stop.json",
            dict(
                stage="L5",
                reason="no_passing_primary_metric",
                holdout_opened=False,
                forward=False,
                orders=False,
            ),
        )
        return
    last = checkpoint(root, "L6", 2026, lambda: holdout(root, market, passed))
    forward = any(
        x["status"] == "pass" for t in last.get("tests", {}).values() for x in t["metrics"].values()
    )
    write(
        root / "stop.json",
        dict(
            stage="L6",
            reason="strict_input_required" if forward else "holdout_not_passed",
            holdout_opened=last["opened"],
            forward=False,
            orders=False,
        ),
    )
