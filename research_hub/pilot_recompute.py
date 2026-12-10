"""Independent OOS squared-loss calculation from pinned daily factor tables."""
import csv
import io
import math

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view


def spans(origins, h):
    count, next_origin = 0, -1
    for origin in origins:
        if origin >= next_origin:
            count += 1
            next_origin = origin + h + 1
    return count


def replay(raw, protocol, family, h, names):
    table = list(csv.DictReader(io.StringIO(raw.decode())))
    dates = np.array([row["utc_session"] for row in table], dtype="datetime64[D]")
    models = protocol[family]["models"]
    keys = sorted({"close"} | {key for cols in models.values() for key in cols})
    values = {key: np.array([float(row[key]) if row[key] else np.nan for row in table]) for key in keys}
    close = values["close"]
    target = np.full(dates.size, np.nan)
    paths = sliding_window_view(close, h + 2)
    eligible = np.flatnonzero(np.isfinite(paths).all(axis=1))
    after_signal = paths[eligible, 1:]
    target[eligible] = (np.log(after_signal[:, -1] / after_signal[:, 0]) if family == "A"
                        else 1 - np.min(after_signal, axis=1) / after_signal[:, 0])
    shared = np.isfinite(target) & np.logical_and.reduce([np.isfinite(arr) for arr in values.values()])
    starts = protocol["validation"]["fold_starts"]
    stats = protocol["validation"]["stats"]
    predictions = {name: np.full(len(dates), np.nan) for name in names}
    groups = []
    for start, end in zip(starts, [*starts[1:], str(dates[-1] + 1)], strict=True):
        left, right = dates.searchsorted(np.array([start, end], dtype="datetime64[D]"))
        train = np.flatnonzero(shared[:max(0, left - 2 * h - 1)])
        test = left + np.flatnonzero(shared[left:max(left, right - h - 1)])
        if len(train) < stats["minimum_n"] or not len(test):
            continue
        groups.append((start, train, test))
        for name in names:
            columns = np.column_stack([values[key] for key in models[name]])
            center = columns[train].mean(axis=0)
            scale = np.maximum(columns[train].std(axis=0, ddof=1), 1e-9)
            x = (columns[train] - center) / scale
            y = target[train]
            # Augmented least squares implements the frozen ridge objective independently.
            penalty = np.sqrt(0.1 * len(train)) * np.eye(x.shape[1])
            beta, *_ = np.linalg.lstsq(np.vstack((x, penalty)),
                                      np.r_[y - y.mean(), np.zeros(x.shape[1])], rcond=None)
            forecast = y.mean() + ((columns[test] - center) / scale) @ beta
            predictions[name][test] = forecast if family == "A" else np.clip(forecast, 0, 1)
    return groups, {name: (values - target) ** 2 for name, values in predictions.items()}


def compare(raw, protocol, original, family, h, pairs):
    names = {name for pair in pairs for name in pair}
    folds, losses = replay(raw, protocol, family, h, names)
    merged = np.concatenate([test for _, _, test in folds])
    summaries, groups = [], []
    for candidate, baseline in pairs:
        name = f"{h}/{candidate}-{baseline}"
        ref = next(row for row in original[family]["common"] if row["id"] == name)
        base, model = losses[baseline], losses[candidate]
        for start, train, test in folds:
            row = next(item for item in ref["folds"] if item["start"] == start)
            expected = (row["n"], row["separated"], row["base_loss"], row["model_loss"])
            actual = (len(test), spans(test, h), float(base[test].mean()), float(model[test].mean()))
            if expected[:2] != actual[:2] or not all(
                math.isclose(x, y, rel_tol=1e-10, abs_tol=1e-13) for x, y in zip(expected[2:], actual[2:])
            ):
                raise ValueError(f"independent fold mismatch: {name}, {start}")
            groups.append((name, start, len(train), *actual))
        n, separated = len(merged), spans(merged, h)
        base_loss, model_loss = float(base[merged].mean()), float(model[merged].mean())
        improvement = 1 - model_loss / base_loss
        published = ref["holdout"]
        if (n != published["n"] or separated != published["nonoverlapping_n"] or
                not math.isclose(improvement, published["skill"], rel_tol=1e-10, abs_tol=1e-13)):
            raise ValueError(f"independent aggregate mismatch: {name}")
        summaries.append((name, base_loss, model_loss, improvement, n, separated, ref["gate"]["passed"]))
    return summaries, groups
